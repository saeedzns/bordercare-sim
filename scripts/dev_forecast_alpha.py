"""Milestone 3, step 3: choose the P3 smoothing constant on development seeds.

Selection rule (declared here before running): choose alpha from the grid that
minimises the mean absolute error of the H_f = 12 h local-only arrival forecast,
averaged over scenarios S01-S10, both regions, development replications 0-29 and
all forecast origins from day 7 to the end of the observation window. Only the
exogenous arrival streams are used: no policy outcome is involved.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np

from bordercare.demand import generate_patients
from bordercare.forecasting import arrival_forecast
from bordercare.scenarios import REGIONS, load_scenarios, scenario_config
from bordercare.seeds import DEV_MASTER_SEED, N_DEV_REPS

ROOT = Path(__file__).resolve().parents[1]
GRID = [0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9]
H, PROFILE_DAYS = 12, 28


def fast_forecasts(hourly: np.ndarray, alpha: float, origins: np.ndarray) -> np.ndarray:
    """Vectorised equivalent of arrival_forecast for many origins (checked below)."""
    n_days = len(hourly) // 24
    daily = hourly[: n_days * 24].reshape(n_days, 24)
    tot = daily.sum(1)
    level = np.empty(n_days)  # level after observing days 0..d
    level[0] = tot[0]
    for d in range(1, n_days):
        level[d] = alpha * tot[d] + (1 - alpha) * level[d - 1]
    csum = np.vstack([np.zeros(24), np.cumsum(daily, axis=0)])
    out = np.empty(len(origins))
    for n, k in enumerate(origins):
        nf = k // 24
        use = min(nf, PROFILE_DAYS)
        block = csum[nf] - csum[nf - use]
        prof = block / block.sum() if block.sum() > 0 else np.full(24, 1 / 24)
        hrs = np.arange(k, k + H) % 24
        out[n] = level[nf - 1] * prof[hrs].sum()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=N_DEV_REPS)
    a = ap.parse_args()
    rows = []
    for sid in load_scenarios():
        cfg = scenario_config(sid)
        end = int(cfg.warmup_h + cfg.observation_h)
        origins = np.arange(7 * 24, end - H)
        for rep in range(a.reps):
            tab = generate_patients(cfg, DEV_MASTER_SEED, rep)
            for r_id, r in enumerate(REGIONS):
                sel = (tab.region == r_id) & ~tab.elig_h
                hourly = np.bincount(
                    np.floor(tab.t_arr[sel]).astype(int), minlength=int(cfg.horizon_h)
                ).astype(float)
                actual = np.array([hourly[k : k + H].sum() for k in origins])
                if rep == 0 and r_id == 0:  # equivalence check with the policy code
                    for k in origins[:: max(1, len(origins) // 7)]:
                        i = int(k - origins[0])
                        assert np.isclose(
                            fast_forecasts(hourly, 0.3, origins)[i],
                            arrival_forecast(hourly, int(k), H, 0.3, PROFILE_DAYS),
                        )
                for alpha in GRID:
                    f = fast_forecasts(hourly, alpha, origins)
                    rows.append((sid, rep, r, alpha, float(np.mean(np.abs(f - actual)))))
    out = ROOT / "results" / "development_summary"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "forecast_alpha_mae.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["scenario", "rep", "region", "alpha", "mae"])
        w.writerows(rows)
    arr = np.array([(r[3], r[4]) for r in rows])
    means = {al: arr[arr[:, 0] == al, 1].mean() for al in GRID}
    s01 = {al: np.mean([r[4] for r in rows if r[0] == "S01" and r[3] == al]) for al in GRID}
    for al in GRID:
        print(f"alpha {al:.2f}: MAE all {means[al]:.4f}  S01 {s01[al]:.4f}")
    print("selected alpha:", min(means, key=means.get))


if __name__ == "__main__":
    main()
