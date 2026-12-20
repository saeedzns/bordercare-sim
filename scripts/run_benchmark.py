"""Analytical benchmark (verification): BorderCare-Sim reduced to two independent
M/M/c queues, compared with Erlang-C and the non-preemptive priority formula.

Writes results/development_summary/benchmark_mmc.csv. Uses test seed 2024.
20 replications x 2 regions per case; 500-day observation, 60-day follow-up (so that
every cohort patient is admitted before the run ends).
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from bordercare.benchmark import analytic_targets, mmc_config
from bordercare.demand import generate_patients
from bordercare.policies import GreedyPolicy
from bordercare.simulation import simulate

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ("FCFS c=10 rho=0.8", dict(c=10, rho=0.8)),
    ("FCFS c=10 rho=0.9", dict(c=10, rho=0.9)),
    ("FCFS c=30 rho=0.85", dict(c=30, rho=0.85)),
    ("Priority c=10 rho=0.8 p_urgent=0.3", dict(c=10, rho=0.8, p_urgent=0.3)),
]
REPS = 20


def one_rep(args):
    kw, rep = args
    cfg = mmc_config(observation_days=500, followup_days=60, **kw)
    a, b = cfg.cohort_window
    tb = generate_patients(cfg, 2024, rep)
    r = simulate(cfg, tb, GreedyPolicy("P0", False), check_invariants=False)
    out = {"wq_h": [], "utilisation": [], "wq_urgent_h": [], "wq_standard_h": []}
    for reg, h in ((0, "H_NL"), (1, "H_DE")):
        m = (tb.t_arr >= a) & (tb.t_arr < b) & (tb.region == reg)
        w = r.t_bed[m] - tb.t_arr[m]
        out["wq_h"].append(w.mean())
        out["utilisation"].append(r.occupied_integral[h] / r.capacity_integral[h])
        out["wq_urgent_h"].append(w[tb.urgent[m]].mean() if tb.urgent[m].any() else np.nan)
        out["wq_standard_h"].append(w[~tb.urgent[m]].mean())
    return out


def main() -> None:
    from multiprocessing import Pool

    rows = []
    for name, kw in CASES:
        cfg = mmc_config(observation_days=500, followup_days=60, **kw)
        an = analytic_targets(cfg)
        res = {"wq_h": [], "utilisation": [], "wq_urgent_h": [], "wq_standard_h": []}
        with Pool(4) as pool:
            for out in pool.map(one_rep, [(kw, rep) for rep in range(REPS)]):
                for k, v in out.items():
                    res[k].extend(v)
        for k, target in an.items():
            if k not in res or not res[k]:
                continue
            x = np.asarray(res[k])
            hw = 1.96 * x.std(ddof=1) / np.sqrt(len(x))
            rows.append(dict(case=name, quantity=k, analytic=target, simulated_mean=x.mean(),
                             ci95_halfwidth=hw, n=len(x),
                             within_ci=abs(x.mean() - target) <= hw,
                             rel_error=(x.mean() - target) / target))  # fmt: skip
            print(f"{name:38s} {k:14s} analytic {target:8.4f}  sim {x.mean():8.4f} ± {hw:.4f}")
    out = ROOT / "results" / "development_summary" / "benchmark_mmc.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
