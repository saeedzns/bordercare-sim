"""Milestone 3, step 1: calibration check under P0 in S01 (development seeds only).

Rule (docs/preliminary_experimental_design.md §4, declared before calibration):
mean hospital occupancy in [0.80, 0.92], mean aftercare occupancy in [0.85, 0.97]
per region, and no sustained upward trend in queue length. Only P0 is run.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from bordercare.experiments import Task, run_grid
from bordercare.seeds import DEV_MASTER_SEED, N_DEV_REPS, check_seed

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--overrides", default="{}", help="JSON config overrides to test")
    ap.add_argument("--tag", default="calib0")
    a = ap.parse_args()
    out = ROOT / "results" / "dev" / a.tag
    check_seed(DEV_MASTER_SEED, "development", out)
    ov = json.loads(a.overrides)
    tasks = [
        Task("S01", r, DEV_MASTER_SEED, ["P0"], extra_overrides=ov, keep_daily=True, label=a.tag)
        for r in range(N_DEV_REPS)
    ]
    rows = run_grid(tasks, out / "p0_s01.csv", a.workers, daily_dir=out / "daily", progress=False)
    import pandas as pd

    df = pd.DataFrame(rows)
    occ = {c: (df[c].mean(), df[c].min(), df[c].max()) for c in df if c.startswith("occupancy_")}
    print("overrides:", ov)
    for c, (m, lo, hi) in occ.items():
        print(f"{c}: mean {m:.3f} (range {lo:.3f}-{hi:.3f})")
    # queue trend: slope of daily waiting count (all regions) over the observation window
    from bordercare.scenarios import scenario_config

    cfg = scenario_config("S01", extra_overrides=ov)
    d0, d1 = int(cfg.warmup_h // 24), int((cfg.warmup_h + cfg.observation_h) // 24)
    slopes = []
    for f in sorted((out / "daily").glob("*.npz")):
        z = np.load(f)
        w = z["P0__wait_NL"] + z["P0__wait_DE"]
        days = np.arange(len(w))
        sel = (days >= d0) & (days < d1)
        slopes.append(np.polyfit(days[sel], w[sel], 1)[0])
    s = np.asarray(slopes)
    print(
        f"queue slope (patients/day) mean {s.mean():.4f}, 95% CI half-width "
        f"{1.96 * s.std(ddof=1) / np.sqrt(len(s)):.4f}"
    )
    print(f"Y(P0) mean {df['Y'].mean():.3f}; mean wait {df['wait_mean_cens'].mean():.2f} h")


if __name__ == "__main__":
    main()
