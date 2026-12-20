"""Verification of P2/P3 (docs/verification_and_validation.md, section 'Optimisation')."""

from __future__ import annotations

import dataclasses
import itertools
import math

import numpy as np
import pytest

import bordercare.optimization as opt
from bordercare.demand import generate_patients
from bordercare.entities import (
    BlockingPatient,
    Decision,
    FacilityState,
    History,
    Snapshot,
    WaitingPatient,
)
from bordercare.forecasting import ProtectionForecaster, arrival_forecast
from bordercare.policies import GreedyPolicy, greedy_decision, load_policies, make_policy
from bordercare.simulation import simulate

REG = {"H_NL": "NL", "H_DE": "DE", "AC_NL": "NL", "AC_DE": "DE"}
MIN = {
    ("NL", "H_NL"): 0.0,
    ("DE", "H_DE"): 0.0,
    ("NL", "H_DE"): 90.0,
    ("DE", "H_NL"): 90.0,
    ("H_NL", "AC_NL"): 30.0,
    ("H_DE", "AC_DE"): 30.0,
    ("H_NL", "AC_DE"): 90.0,
    ("H_DE", "AC_NL"): 90.0,
}


def make_snapshot(rng: np.random.Generator, n_wait: int, n_block: int, t: float = 50.0):
    fac = {}
    for name in ("H_NL", "H_DE", "AC_NL", "AC_DE"):
        kind = "hospital" if name.startswith("H") else "aftercare"
        cap = int(rng.integers(0, 4))
        occ = int(rng.integers(max(cap - 2, 0), cap + 2))  # may exceed cap -> overflow
        fac[name] = FacilityState(name, kind, REG[name], cap, occ, 0)
    waiting = tuple(
        WaitingPatient(
            pid=i,
            region=str(rng.choice(["NL", "DE"])),
            urgent=bool(rng.random() < 0.3),
            elig_cross=bool(rng.random() < 0.6),
            t_arr=float(t - rng.integers(0, 12) - rng.random()),
        )
        for i in range(n_wait)
    )
    blocking = []
    for j in range(n_block):
        h = str(rng.choice(["H_NL", "H_DE"]))
        blocking.append(
            BlockingPatient(
                pid=100 + j,
                region=REG[h] if rng.random() < 0.8 else ("DE" if REG[h] == "NL" else "NL"),
                hospital=h,
                elig_cross=bool(rng.random() < 0.6),
                t_ready=float(t - rng.integers(0, 30)),
            )
        )
    return Snapshot(t, fac, waiting, tuple(blocking), MIN, 1.0)


def enumerate_best(p: opt.Problem):
    """Exhaustive lexicographic optimum over all feasible assignments."""
    w_opts = [
        [None] + [e for e, (i, _) in enumerate(p.x_edges) if i == k] for k in range(len(p.waiting))
    ]
    b_opts = [
        [None] + [e for e, (j, _) in enumerate(p.y_edges) if j == k] for k in range(len(p.blocking))
    ]
    best = None
    for xs in itertools.product(*w_opts):
        X = {e for e in xs if e is not None}
        for ys in itertools.product(*b_opts):
            Y = {e for e in ys if e is not None}
            if not p.feasible(X, Y):
                continue
            L = p.levels(X, Y)
            key = (L[0], L[1], L[2], -L[3], -L[4])
            if best is None or key > best:
                best = key
    return (best[0], best[1], best[2], -best[3], -best[4])


def decision_levels(snap: Snapshot, dec: Decision, base: int = 1000):
    w = {p.pid: p for p in snap.waiting}
    b = {p.pid: p for p in snap.blocking}
    L1 = len(dec.admissions)
    L2 = sum(base * int(w[i].urgent) + min(math.floor(snap.t - w[i].t_arr), base - 1)
             for i, _ in dec.admissions)  # fmt: skip
    L3 = len(dec.placements)
    L4 = sum(REG[h] != w[i].region for i, h in dec.admissions) + sum(
        REG[a] != b[j].region for j, a in dec.placements
    )
    L5 = sum(MIN[(w[i].region, h)] for i, h in dec.admissions) + sum(
        MIN[(b[j].hospital, a)] for j, a in dec.placements
    )
    return (L1, L2, L3, L4, int(round(L5)))


@pytest.mark.parametrize("seed", range(60))
def test_milp_matches_enumeration(seed):
    rng = np.random.default_rng(seed)
    snap = make_snapshot(rng, int(rng.integers(0, 5)), int(rng.integers(0, 4)))
    prot = None
    if seed % 3 == 0:  # P3 constraint C7
        prot = {"H_NL": int(rng.integers(0, 3)), "H_DE": int(rng.integers(0, 3))}
    p = opt.build_problem(snap, True, protection=prot, truncate=False)
    res = opt.solve_lexicographic(p)
    assert res.ok
    assert res.levels == enumerate_best(p)
    X = {e for e, v in enumerate(res.x) if v}
    Y = {e for e, v in enumerate(res.y) if v}
    assert p.feasible(X, Y)
    assert p.levels(X, Y) == res.levels
    # canonical decision keeps the levels
    assert decision_levels(snap, opt.to_decision(p, res.x, res.y)) == res.levels


@pytest.mark.parametrize("seed", range(40))
def test_truncation_is_exact(seed):
    rng = np.random.default_rng(1000 + seed)
    snap = make_snapshot(rng, int(rng.integers(5, 14)), int(rng.integers(2, 8)))
    prot = {"H_NL": 1, "H_DE": 0} if seed % 2 else None
    full = opt.solve_lexicographic(opt.build_problem(snap, True, protection=prot, truncate=False))
    trunc_p = opt.build_problem(snap, True, protection=prot, truncate=True)
    trunc = opt.solve_lexicographic(trunc_p)
    assert full.ok and trunc.ok
    assert trunc.levels == full.levels
    assert len(trunc_p.waiting) <= len(snap.waiting)


@pytest.mark.parametrize("seed", range(20))
def test_lexicographic_never_degrades_higher_levels(seed):
    """Each later solve keeps earlier optima: compare with single-level optima."""
    rng = np.random.default_rng(2000 + seed)
    snap = make_snapshot(rng, int(rng.integers(2, 8)), int(rng.integers(1, 5)))
    p = opt.build_problem(snap, True)
    res = opt.solve_lexicographic(p)
    best_l1 = opt.solve_weighted(
        p, {"admission": 1.0, "priority": 0.0, "aftercare": 0.0, "non_home": 0.0, "minutes": 0.0}
    )
    X = {e for e, v in enumerate(best_l1.x) if v}
    Y = {e for e, v in enumerate(best_l1.y) if v}
    assert res.levels[0] == p.levels(X, Y)[0]


def test_p0_edges_have_no_cross_border():
    rng = np.random.default_rng(7)
    snap = make_snapshot(rng, 8, 5)
    p = opt.build_problem(snap, cross_border=False)
    assert all(v == 0 for v in p.x_nonhome) and all(v == 0 for v in p.y_nonhome)


def worked_example_snapshot():
    fac = {
        "H_NL": FacilityState("H_NL", "hospital", "NL", 2, 2, 0),
        "H_DE": FacilityState("H_DE", "hospital", "DE", 2, 1, 0),
        "AC_NL": FacilityState("AC_NL", "aftercare", "NL", 1, 1, 0),
        "AC_DE": FacilityState("AC_DE", "aftercare", "DE", 1, 0, 0),
    }
    waiting = (
        WaitingPatient(1, "NL", False, True, 4.0),  # A, waited 6 h at t=10
        WaitingPatient(2, "NL", False, False, 8.0),  # B, waited 2 h
    )
    blocking = (BlockingPatient(3, "NL", "H_NL", True, 9.0),)  # R
    return Snapshot(10.0, fac, waiting, blocking, MIN, 1.0)


def test_worked_example_policies():
    snap = worked_example_snapshot()
    assert len(greedy_decision(snap, False).admissions) == 0  # P0
    assert len(greedy_decision(snap, True).admissions) == 1  # P1
    pol = make_policy("P2", load_policies()["P2"])
    dec = pol.decide(snap)
    assert sorted(dec.admissions) == [(1, "H_DE"), (2, "H_NL")]
    assert dec.placements == [(3, "AC_DE")]
    assert dec.info["levels"] == (2, 8, 1, 2, 180)


def test_protection_blocks_cross_border_only():
    snap = worked_example_snapshot()
    p = opt.build_problem(snap, True, protection={"H_DE": 1})
    res = opt.solve_lexicographic(p)
    dec = opt.to_decision(p, res.x, res.y)
    assert (1, "H_DE") not in dec.admissions  # protected bed kept for DE patients
    # the freed local bed goes to A (waited longer, L2); local admission unaffected by C7
    assert dec.admissions == [(1, "H_NL")]


def test_forecaster_constant_history():
    k = 5 * 24
    hist = History({"NL": np.full(k, 2.0), "DE": np.zeros(k)},
                   {"H_NL": np.full(k, 1.0), "H_DE": np.zeros(k)})  # fmt: skip
    assert arrival_forecast(hist.local_only_arrivals["NL"], k, 12, 0.3, 28) == pytest.approx(24.0)
    snap = dataclasses.replace(worked_example_snapshot(), t=float(k), history=hist)
    pi = ProtectionForecaster(12, 0.3, 28, 7).protection(snap)
    assert pi == {"H_NL": 12, "H_DE": 0}


def test_forecast_uses_only_past():
    a = np.arange(200, dtype=float)
    b = a.copy()
    b[150:] = 999.0
    assert arrival_forecast(a, 150, 12, 0.3, 28) == arrival_forecast(b, 150, 12, 0.3, 28)


@pytest.fixture(scope="module")
def short_run():
    from bordercare.scenarios import custom_config

    cfg = custom_config({"run": {"warmup_days": 3, "observation_days": 8, "followup_days": 2}})
    return cfg, generate_patients(cfg, 4242, 0)


@pytest.mark.parametrize("name", ["P2", "P3"])
def test_shortcuts_are_exact(short_run, name):
    cfg, tab = short_run
    a = make_policy(name, load_policies()[name])
    b = make_policy(name, load_policies()[name])
    b.force_solver = True
    ra, rb = simulate(cfg, tab, a), simulate(cfg, tab, b)
    for f in ("t_bed", "hosp", "ac", "t_ac_arr"):
        np.testing.assert_array_equal(getattr(ra, f), getattr(rb, f))
    assert ra.policy_diag["shortcut_home"] > 0 and rb.policy_diag["shortcut_home"] == 0


def test_solver_failure_falls_back_to_p1(short_run, monkeypatch):
    cfg, tab = short_run

    class Fail:
        status, x, fun, message = 1, None, None, "forced time limit"

    monkeypatch.setattr(opt, "milp", lambda *a, **k: Fail())
    pol = make_policy("P2", load_policies()["P2"])
    r2 = simulate(cfg, tab, pol)
    r1 = simulate(cfg, tab, GreedyPolicy("P1", True))
    d = r2.policy_diag
    assert d["solved"] > 0 and d["fallbacks"] == d["solved"] == d["timeouts"]
    for f in ("t_bed", "hosp", "ac"):
        np.testing.assert_array_equal(getattr(r1, f), getattr(r2, f))


@pytest.mark.parametrize("name", ["P2", "P3"])
def test_no_future_information_leakage(name):
    """Changing one patient's hospital LOS cannot change decisions taken before
    that patient's stay ends (the policy never sees LOS)."""
    from bordercare.scenarios import custom_config

    cfg = custom_config({
        "run": {"warmup_days": 3, "observation_days": 8, "followup_days": 2},
        "network": {
            "hospitals": {"H_NL": {"region": "NL", "capacity": 25},
                          "H_DE": {"region": "DE", "capacity": 35}},
            "aftercare": {"AC_NL": {"region": "NL", "capacity": 10},
                          "AC_DE": {"region": "DE", "capacity": 14}},
        },
    })  # fmt: skip
    tab = generate_patients(cfg, 4243, 0)
    spec = load_policies()[name]
    base = simulate(cfg, tab, make_policy(name, spec), record_decisions=True)
    pid = int(np.flatnonzero(np.isfinite(base.t_bed) & (base.t_bed > 96.0))[0])
    los = tab.los_h.copy()
    los[pid] *= 2.0
    pert = simulate(cfg, dataclasses.replace(tab, los_h=los), make_policy(name, spec),
                    record_decisions=True)  # fmt: skip
    cut = base.t_bed[pid] + tab.los_h[pid]
    before = [d for d in base.decision_log if d[0] < cut]
    assert len(before) > 0
    assert before == [d for d in pert.decision_log if d[0] < cut]
    assert base.decision_log != pert.decision_log  # the change does matter later


@pytest.mark.parametrize("seed", range(40))
def test_merged_stages_equal_five_stage_procedure(seed):
    rng = np.random.default_rng(3000 + seed)
    snap = make_snapshot(rng, int(rng.integers(0, 15)), int(rng.integers(0, 8)))
    prot = {"H_NL": int(rng.integers(0, 3)), "H_DE": int(rng.integers(0, 3))} if seed % 2 else None
    p = opt.build_problem(snap, True, protection=prot)
    a = opt.solve_lexicographic(p, merged=True)
    b = opt.solve_lexicographic(p, merged=False)
    assert a.ok and b.ok and a.levels == b.levels
    assert a.n_solves <= 3
