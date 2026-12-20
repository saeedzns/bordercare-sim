"""Analytical benchmark: two independent M/M/c queues (docs/verification_and_validation.md)."""

import numpy as np
import pytest

from bordercare.benchmark import analytic_targets, erlang_c, mmc_config, mmc_priority_wq, mmc_wq
from bordercare.demand import generate_patients
from bordercare.policies import GreedyPolicy
from bordercare.simulation import simulate


def test_erlang_c_known_values():
    assert erlang_c(1, 0.5) == pytest.approx(0.5)  # M/M/1: P(wait) = rho
    assert mmc_wq(0.5, 1.0, 1) == pytest.approx(1.0)  # M/M/1: Wq = rho/(mu-lam)
    w1, w2 = mmc_priority_wq((0.25, 0.25), 1.0, 1)
    # M/M/1 non-preemptive priority, exp(1) service: W1 = rho*E[S]/(1-s1)
    assert w1 == pytest.approx(0.5 / 0.75) and w2 == pytest.approx(0.5 / (0.75 * 0.5))


def _simulate_waits(cfg, reps):
    waits, util, urg, std = [], [], [], []
    a, b = cfg.cohort_window
    for rep in range(reps):
        tb = generate_patients(cfg, 2024, rep)
        r = simulate(cfg, tb, GreedyPolicy("P0", False), check_invariants=False)
        for reg, h in ((0, "H_NL"), (1, "H_DE")):
            m = (tb.t_arr >= a) & (tb.t_arr < b) & (tb.region == reg)
            w = r.t_bed[m] - tb.t_arr[m]
            waits.append(np.mean(w))
            util.append(r.occupied_integral[h] / r.capacity_integral[h])
            urg.append(np.mean(w[tb.urgent[m]]) if tb.urgent[m].any() else np.nan)
            std.append(np.mean(w[~tb.urgent[m]]))
    return map(np.asarray, (waits, util, urg, std))


def _within(sim: np.ndarray, target: float, rel_slack: float = 0.02) -> bool:
    half = 2.6 * sim.std(ddof=1) / np.sqrt(sim.size)  # ~99% normal interval
    return abs(sim.mean() - target) <= half + rel_slack * target


@pytest.mark.slow
def test_mmc_fcfs_matches_erlang_c():
    cfg = mmc_config(c=10, rho=0.8, observation_days=500)
    an = analytic_targets(cfg)
    waits, util, _, _ = _simulate_waits(cfg, reps=4)
    assert _within(waits, an["wq_h"]), (waits.mean(), an["wq_h"])
    assert _within(util, an["utilisation"], 0.005)


@pytest.mark.slow
def test_mmc_priority_matches_cobham():
    cfg = mmc_config(c=10, rho=0.8, p_urgent=0.3, observation_days=500)
    an = analytic_targets(cfg)
    _, _, urg, std = _simulate_waits(cfg, reps=4)
    assert _within(urg, an["wq_urgent_h"]), (urg.mean(), an["wq_urgent_h"])
    assert _within(std, an["wq_standard_h"]), (std.mean(), an["wq_standard_h"])
