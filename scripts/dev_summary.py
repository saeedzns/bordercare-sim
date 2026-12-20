"""Milestone 3: summarise the development grid (development seeds only).

Outputs to results/development_summary/:
  warmup_mser.csv, warmup_trajectories.png  - MSER-5 truncation per scenario/policy/series
  replication_adequacy.csv                  - SD of paired differences, CI half-widths, N needed
  runtime.csv                               - run times and solver statistics
  dev_outcome_overview.csv                  - mean Y per scenario/policy (development only)
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from bordercare import analysis as an  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "results" / "dev" / "dev_full"
OUT = ROOT / "results" / "development_summary"
WARMUP_D = 90


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df, bad = an.load_raw(DEV / "raw_results.csv")
    scen = sorted(df.scenario.unique())

    # ---- warm-up: MSER-5 on the replication-averaged daily trajectories
    rows = []
    traj = {}
    for s in scen:
        files = sorted((DEV / "daily").glob(f"dev_full_{s}_r*.npz"))
        z = [np.load(f) for f in files]
        for p in ("P0", "P1", "P2", "P3"):
            series = {
                "hospital_occupied": [x[f"{p}__occ_H_NL"] + x[f"{p}__occ_H_DE"] for x in z],
                "waiting": [x[f"{p}__wait_NL"] + x[f"{p}__wait_DE"] for x in z],
                "blocking": [x[f"{p}__block_H_NL"] + x[f"{p}__block_H_DE"] for x in z],
                "aftercare_occupied": [x[f"{p}__occ_AC_NL"] + x[f"{p}__occ_AC_DE"] for x in z],
            }
            for name, arrs in series.items():
                m = np.mean(np.vstack(arrs), axis=0)
                traj[(s, p, name)] = m
                # MSER-5 on the warm-up + observation part only (follow-up excluded)
                cut = an.mser(m[: WARMUP_D + 90])
                rows.append(dict(scenario=s, policy=p, series=name, mser5_truncation_days=cut,
                                 warmup_days=WARMUP_D, adequate=cut <= WARMUP_D))  # fmt: skip
    w = pd.DataFrame(rows)
    w.to_csv(OUT / "warmup_mser.csv", index=False, lineterminator="\n")

    fig, axes = plt.subplots(2, 2, figsize=(11, 6.5), dpi=130, sharex=True)
    for ax, name in zip(axes.flat, ["hospital_occupied", "aftercare_occupied", "blocking",
                                    "waiting"], strict=True):  # fmt: skip
        for s, col in (("S01", "#257de0"), ("S03", "#f47230"), ("S07", "#00b894"),
                       ("S02", "#f2a600")):  # fmt: skip
            if (s, "P0", name) in traj:
                ax.plot(traj[(s, "P0", name)], color=col, linewidth=1.3, label=s)
        ax.axvline(WARMUP_D, color="#555555", linestyle="--", linewidth=0.8)
        ax.axvline(WARMUP_D + 90, color="#555555", linestyle=":", linewidth=0.8)
        ax.set_title(f"{name} (P0, mean of 30 development replications)", fontsize=8.5)
        ax.grid(color="#e5e5e5")
        ax.spines[["top", "right"]].set_visible(False)
    axes[1, 0].set_xlabel("day")
    axes[1, 1].set_xlabel("day")
    axes[0, 0].legend(frameon=False, fontsize=8)
    fig.suptitle("Development: daily trajectories (dashed = end of warm-up, dotted = end of "
                 "cohort window)", fontsize=9)  # fmt: skip
    fig.tight_layout()
    fig.savefig(OUT / "warmup_trajectories.png")
    plt.close(fig)

    # ---- replication adequacy (paired differences)
    rows = []
    for new, ref in an.CONFIRMATORY:
        for s in scen:
            d = an.paired(df, s, "Y", new, ref)
            sd = d.std(ddof=1)
            rows.append(dict(scenario=s, comparison=f"{new}-{ref}", n_dev=len(d),
                             sd_paired=sd, halfwidth95_dev=1.96 * sd / np.sqrt(len(d)),
                             halfwidth95_at_100=1.96 * sd / 10.0,
                             halfwidth_bonf_at_100=3.14 * sd / 10.0,
                             n_needed_hw_1pp=an.replications_needed(sd, 0.01)))  # fmt: skip
    pd.DataFrame(rows).to_csv(OUT / "replication_adequacy.csv", index=False,
                              lineterminator="\n", float_format="%.6g")  # fmt: skip

    # ---- runtime and solver statistics
    cols = ["wall_time_s", "solver_solved", "solver_solver_calls", "solver_fallbacks",
            "solver_timeouts", "solver_failures", "solver_runtime_mean_s",
            "solver_runtime_max_s", "solver_max_vars"]  # fmt: skip
    rt = df.groupby(["scenario", "policy"])[[c for c in cols if c in df]].agg(["mean", "max"])
    rt.columns = [f"{a}_{b}" for a, b in rt.columns]
    rt.reset_index().to_csv(OUT / "runtime.csv", index=False, lineterminator="\n",
                            float_format="%.6g")  # fmt: skip
    tot = df.groupby("policy")["wall_time_s"].sum()
    print("total single-core run time by policy (s):", tot.round(0).to_dict())

    ov = df.groupby(["scenario", "policy"])["Y"].agg(["mean", "std"]).reset_index()
    ov.to_csv(OUT / "dev_outcome_overview.csv", index=False, lineterminator="\n",
              float_format="%.6g")  # fmt: skip
    print(w[~w.adequate].to_string() if (~w.adequate).any() else "MSER-5: all <= warm-up")
    print(pd.read_csv(OUT / "replication_adequacy.csv").to_string())
    print("failed/excluded:", len(bad))


if __name__ == "__main__":
    main()
