import numpy as np
import pytest
from conftest import make_table, small_config

from bordercare.demand import generate_patients
from bordercare.entities import State
from bordercare.metrics import compute_metrics
from bordercare.policies import GreedyPolicy
from bordercare.resources import CapacityError, Facility
from bordercare.scenarios import custom_config
from bordercare.simulation import simulate

P0 = lambda: GreedyPolicy("P0", False)  # noqa: E731
P1 = lambda: GreedyPolicy("P1", True)  # noqa: E731


def run(cfg, table, policy, **kw):
    return simulate(cfg, table, policy, record_decisions=True, **kw)


def test_conservation_and_invariants_baseline(baseline_short):
    tb = generate_patients(baseline_short, 1, 0)
    for pol in (P0(), P1()):
        r = run(baseline_short, tb, pol)  # invariants checked at every epoch
        counts = np.bincount(r.state, minlength=len(State))
        assert counts.sum() == len(tb)
        assert counts[State.NOT_ARRIVED] == 0
        pids = [p for (_, kind, p, _) in r.decision_log if kind == "admit"]
        assert len(pids) == len(set(pids)), "patient admitted twice"


def test_p0_never_crosses_border(baseline_short):
    tb = generate_patients(baseline_short, 2, 0)
    r = run(baseline_short, tb, P0())
    fac_region = np.array([baseline_short.facility(n).region for n in r.facility_names])
    home = np.array(["NL", "DE"])[tb.region]
    adm = r.hosp >= 0
    assert np.all(fac_region[r.hosp[adm]] == home[adm])
    plc = r.ac >= 0
    assert np.all(fac_region[r.ac[plc]] == home[plc])


def test_p1_respects_eligibility_and_uses_collaboration(baseline_short):
    tb = generate_patients(baseline_short, 3, 0)
    r = run(baseline_short, tb, P1())
    fac_region = np.array([baseline_short.facility(n).region for n in r.facility_names])
    home = np.array(["NL", "DE"])[tb.region]
    adm = r.hosp >= 0
    cross = np.zeros(len(tb), bool)
    cross[adm] = fac_region[r.hosp[adm]] != home[adm]
    assert np.all(tb.elig_h[cross]) and not np.any(tb.urgent[cross])
    plc = r.ac >= 0
    cross_ac = np.zeros(len(tb), bool)
    cross_ac[plc] = fac_region[r.ac[plc]] != home[plc]
    assert np.all(tb.elig_ac[cross_ac])


def test_timing_identities(baseline_short):
    """LOS, transfer delays and aftercare stays are applied exactly."""
    tb = generate_patients(baseline_short, 4, 0)
    cfg = baseline_short
    r = run(cfg, tb, P1())
    inb = ~np.isnan(r.t_bed)
    np.testing.assert_allclose(r.t_bed[inb] - r.t_assign[inb], r.hosp_delay_h[inb], atol=1e-9)
    rd = ~np.isnan(r.t_ready)
    np.testing.assert_allclose(r.t_ready[rd] - r.t_bed[rd], tb.los_h[rd], atol=1e-9)
    home_dis = rd & ~tb.needs_ac
    np.testing.assert_allclose(r.t_leave_hosp[home_dis], r.t_ready[home_dis], atol=1e-9)
    ac_arr = ~np.isnan(r.t_ac_arr)
    np.testing.assert_allclose(
        r.t_ac_arr[ac_arr] - r.t_leave_hosp[ac_arr], r.ac_delay_h[ac_arr], atol=1e-9
    )
    fin = ac_arr & ~np.isnan(r.t_final)
    np.testing.assert_allclose(r.t_final[fin] - r.t_ac_arr[fin], tb.los_ac[fin], atol=1e-9)
    # home admissions have zero delay; non-home = nominal*V + admin
    fr = np.array([cfg.facility(n).region for n in r.facility_names])
    home = np.array(["NL", "DE"])[tb.region]
    adm = r.hosp >= 0
    nh = np.zeros(len(tb), bool)
    nh[adm] = fr[r.hosp[adm]] != home[adm]
    assert np.all(r.hosp_delay_h[adm & ~nh] == 0)
    np.testing.assert_allclose(
        r.hosp_delay_h[nh], cfg.hosp_cross_min / 60 * tb.v_hosp_cross[nh] + tb.admin_h[nh]
    )
    # decisions only at epochs
    t_dec = r.t_assign[adm]
    np.testing.assert_allclose(t_dec / cfg.epoch_h, np.round(t_dec / cfg.epoch_h), atol=1e-9)


def test_capacity_never_exceeded_reconstructed(baseline_short):
    """Rebuild commitments (reserved + occupied) per facility from patient
    intervals and check they never exceed staffed capacity at commitment times."""
    cfg = baseline_short
    tb = generate_patients(cfg, 5, 0)
    r = run(cfg, tb, P1())
    for i, name in enumerate(r.facility_names):
        if name.startswith("H_"):
            start, end = r.t_assign, r.t_leave_hosp
            m = r.hosp == i
        else:
            start, end = r.t_ac_assign, r.t_final
            m = r.ac == i
        s = start[m]
        e = np.where(np.isnan(end[m]), np.inf, end[m])
        for t in np.unique(s):
            committed = np.sum((s <= t) & (e > t))
            assert committed <= cfg.capacity_at(name, t), (name, t)


def test_bed_blocking_with_zero_aftercare():
    """All patients need aftercare, no aftercare exists: exactly `capacity`
    patients are ever admitted per hospital and they never leave."""
    cfg = small_config(
        network={
            "aftercare": {
                "AC_NL": {"region": "NL", "capacity": 0},
                "AC_DE": {"region": "DE", "capacity": 0},
            }
        }
    )
    rows = [dict(t_arr=0.5 + i, region=0, needs_ac=True, los_h=5.0) for i in range(6)]
    r = run(cfg, make_table(rows), P1())
    assert np.sum(r.hosp >= 0) == 2
    assert np.sum(r.state == State.BLOCKING) == 2
    assert np.sum(r.state == State.WAITING) == 4
    assert np.all(r.ac < 0)
    # blocking hours: from readiness to end of run
    m = compute_metrics(r, make_table(rows))
    assert m["blocking_censored"] == 2


def test_aftercare_release_frees_bed_same_epoch():
    """A blocking patient placed in aftercare releases its bed, which the
    same epoch reuses for a waiting patient."""
    cfg = small_config(
        network={
            "hospitals": {
                "H_NL": {"region": "NL", "capacity": 1},
                "H_DE": {"region": "DE", "capacity": 0},
            }
        }
    )
    rows = [dict(t_arr=0.2, needs_ac=True, los_h=2.0, los_ac=100.0), dict(t_arr=1.5)]
    r = run(cfg, make_table(rows), P0())
    # patient 0: admitted t=1, ready t=3 -> placed t=3; patient 1 admitted t=3
    assert r.t_ready[0] == pytest.approx(3.0)
    assert r.t_leave_hosp[0] == pytest.approx(3.0)
    assert r.t_assign[1] == pytest.approx(3.0)
    assert r.t_ac_arr[0] == pytest.approx(3.5)  # 30 min same-country travel


def test_release_at_epoch_instant_is_visible():
    """A discharge that happens exactly at an epoch time is processed before
    the decision (event ordering rule)."""
    cfg = small_config(
        network={
            "hospitals": {
                "H_NL": {"region": "NL", "capacity": 1},
                "H_DE": {"region": "DE", "capacity": 0},
            }
        }
    )
    rows = [dict(t_arr=0.5, los_h=2.0), dict(t_arr=0.7)]
    r = run(cfg, make_table(rows), P0())
    assert r.t_leave_hosp[0] == pytest.approx(3.0)
    assert r.t_assign[1] == pytest.approx(3.0)  # not 4.0


def test_urgent_priority_and_fifo():
    cfg = small_config(
        network={
            "hospitals": {
                "H_NL": {"region": "NL", "capacity": 1},
                "H_DE": {"region": "DE", "capacity": 0},
            }
        }
    )
    rows = [
        dict(t_arr=0.1, los_h=0.5),
        dict(t_arr=0.2),
        dict(t_arr=0.3, urgent=True),
        dict(t_arr=0.4),
    ]
    r = run(cfg, make_table(rows), P0())
    order = [p for (_, k, p, _) in r.decision_log if k == "admit"]
    assert order[:3] == [2, 0, 1]  # all waiting at t=1: urgent first, then FIFO


def test_zero_arrivals():
    cfg = custom_config(
        {
            "demand": {"base_rate_per_day": {"NL": 0.0, "DE": 0.0}},
            "run": {"warmup_days": 1, "observation_days": 2, "followup_days": 1},
        }
    )
    tb = generate_patients(cfg, 1, 0)
    assert len(tb) == 0
    r = run(cfg, tb, P1())
    m = compute_metrics(r, tb)
    assert m["n_cohort"] == 0 and m["throughput_window"] == 0
    assert m["occupancy_H_NL"] == 0.0


def test_abundant_capacity_means_no_delay(baseline_short):
    cfg = custom_config(
        {
            "run": {"warmup_days": 5, "observation_days": 15, "followup_days": 5},
            "network": {
                "hospitals": {
                    "H_NL": {"region": "NL", "capacity": 10_000},
                    "H_DE": {"region": "DE", "capacity": 10_000},
                },
                "aftercare": {
                    "AC_NL": {"region": "NL", "capacity": 10_000},
                    "AC_DE": {"region": "DE", "capacity": 10_000},
                },
            },
        }
    )
    tb = generate_patients(cfg, 6, 0)
    for pol in (P0(), P1()):
        r = run(cfg, tb, pol)
        m = compute_metrics(r, tb)
        assert m["Y"] == 0.0
        assert m["wait_p95_cens"] <= cfg.epoch_h + 1e-9  # only wait for the next epoch
        assert m["non_home_admissions"] == 0
        assert m["blocking_hours_per_1000"] < cfg.epoch_h * 1000 + 1e-6


def test_extreme_demand_runs_and_congests(baseline_short):
    cfg = custom_config(
        {
            "run": {"warmup_days": 2, "observation_days": 6, "followup_days": 2},
            "demand": {"rate_multiplier": {"NL": 5.0, "DE": 5.0}},
        }
    )
    tb = generate_patients(cfg, 7, 0)
    m = compute_metrics(run(cfg, tb, P1()), tb)
    assert m["Y"] > 0.5 and m["occupancy_H_NL"] > 0.9


def test_reproducible_metrics(baseline_short):
    tb = generate_patients(baseline_short, 8, 0)
    m1 = compute_metrics(run(baseline_short, tb, P1()), tb)
    m2 = compute_metrics(run(baseline_short, generate_patients(baseline_short, 8, 0), P1()), tb)
    for k in m1:
        if k != "wall_time_s":
            assert m1[k] == m2[k] or (np.isnan(m1[k]) and np.isnan(m2[k])), k


def test_table_not_modified_by_simulation(baseline_short):
    tb = generate_patients(baseline_short, 9, 0)
    fp = tb.fingerprint()
    run(baseline_short, tb, P0())
    run(baseline_short, tb, P1())
    assert tb.fingerprint() == fp


def test_facility_accounting_errors():
    f = Facility("X", "hospital", "NL", lambda t: 1, (0, 10))
    f.reserve(0)
    with pytest.raises(CapacityError):
        f.reserve(0)
    f.occupy_reserved(0)
    f.release(1)
    with pytest.raises(CapacityError):
        f.release(2)
    with pytest.raises(CapacityError):
        f.occupy_reserved(2)


def test_capacity_reduction_blocks_new_admissions_without_eviction():
    cfg = small_config(
        network={
            "hospitals": {
                "H_NL": {"region": "NL", "capacity": 2},
                "H_DE": {"region": "DE", "capacity": 0},
            }
        },
        capacity_changes=[{"facility": "H_NL", "start_day": 0.25, "end_day": 2, "factor": 0.5}],
    )
    rows = [dict(t_arr=0.1, los_h=20.0), dict(t_arr=0.2, los_h=30.0), dict(t_arr=2.0, los_h=5)]
    r = run(cfg, make_table(rows), P0())
    # from t=6 capacity is 1 while 2 are in bed: patient 2 waits until occupancy < 1,
    # i.e. both have left (t=31), not when the first leaves (t=21)
    assert r.t_assign[2] == pytest.approx(31.0)
    assert np.all(r.state[:2] == State.DISCHARGED)
