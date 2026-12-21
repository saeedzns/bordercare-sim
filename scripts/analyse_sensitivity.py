"""Exploratory sensitivity analyses (protocol §9): descriptive paired comparisons.

For each variant in results/sensitivity/<variant>/raw_results.csv, computes paired
differences on Y (and a few secondary metrics) with unadjusted 95% percentile bootstrap
intervals. It sets them beside the frozen-evaluation estimates for the same scenario and
comparison. The frozen estimates use different seeds (evaluation 90000001, 300 replications;
sensitivity 31000001, 30 replications).

Also reports the threshold sensitivity (theta = 2 h, 8 h) from the frozen evaluation's
secondary metrics Y_theta2 / Y_theta8.

Writes results/sensitivity/sensitivity_summary.csv and sensitivity_report.md.
All results are EXPLORATORY.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from bordercare import analysis as an
from bordercare.scenarios import load_yaml

ROOT = Path(__file__).resolve().parents[1]
SENS = ROOT / "results" / "sensitivity"
FROZEN = ROOT / "results" / "frozen"


def frozen_analysis_dir() -> Path:
    c = FROZEN / "CORRECTIONS.json"
    recs = json.loads(c.read_text()) if c.exists() else []
    return FROZEN / (recs[-1]["analysis_dir"] if recs else "analysis")


METRICS = ["Y", "NL_Y", "DE_Y", "non_home_admission_share", "wait_mean_cens"]


def main() -> None:
    variants = load_yaml(ROOT / "configs" / "sensitivity.yaml")
    frozen, _ = an.load_raw(FROZEN / "raw_results.csv")
    fexp = pd.read_csv(frozen_analysis_dir() / "exploratory_comparisons.csv")
    rows = []
    for v, spec in variants.items():
        f = SENS / v / "raw_results.csv"
        if not f.exists():
            print("missing variant:", v)
            continue
        df, bad = an.load_raw(f)
        scen = sorted(df.scenario.unique())
        ex = an.exploratory(df, scen, METRICS)
        (SENS / v / "analysis").mkdir(exist_ok=True)
        ex.to_csv(SENS / v / "analysis" / "exploratory_comparisons.csv", index=False,
                  float_format="%.15g", lineterminator="\n")  # fmt: skip
        summ = an.summary_table(df, METRICS)
        summ.to_csv(SENS / v / "analysis" / "summary_by_scenario_policy.csv", index=False,
                    float_format="%.15g", lineterminator="\n")  # fmt: skip
        for _, r in ex.iterrows():
            ref = fexp[(fexp.scenario == r.scenario) & (fexp.new == r.new) & (fexp.ref == r.ref)
                       & (fexp.metric == r.metric)]  # fmt: skip
            rows.append(dict(
                variant=v, description=spec.get("description", ""), scenario=r.scenario,
                comparison=f"{r.new}-{r.ref}", metric=r.metric, n=r.n, mean=r["mean"],
                ci95_lo=r.ci95_pct_lo, ci95_hi=r.ci95_pct_hi, excluded_reps=len(bad),
                frozen_mean=ref["mean"].iloc[0] if len(ref) else float("nan"),
                frozen_ci95_lo=ref.ci95_pct_lo.iloc[0] if len(ref) else float("nan"),
                frozen_ci95_hi=ref.ci95_pct_hi.iloc[0] if len(ref) else float("nan"),
            ))  # fmt: skip
    # threshold sensitivity from the frozen evaluation (secondary metrics)
    scen = sorted(frozen.scenario.unique())
    th = an.exploratory(frozen, scen, ["Y_theta2", "Y", "Y_theta8"])
    th = th[th.new.isin(["P1", "P2", "P3"]) & th.ref.isin(["P0", "P1", "P2"])]
    for _, r in th.iterrows():
        rows.append(dict(variant=f"theta ({r.metric})", description="threshold sensitivity "
                         "(frozen evaluation, secondary metric)", scenario=r.scenario,
                         comparison=f"{r.new}-{r.ref}", metric=r.metric, n=r.n, mean=r["mean"],
                         ci95_lo=r.ci95_pct_lo, ci95_hi=r.ci95_pct_hi, excluded_reps=0,
                         frozen_mean=float("nan"), frozen_ci95_lo=float("nan"),
                         frozen_ci95_hi=float("nan")))  # fmt: skip
    out = pd.DataFrame(rows)
    out.to_csv(SENS / "sensitivity_summary.csv", index=False, float_format="%.15g",
               lineterminator="\n")  # fmt: skip

    L = ["# Sensitivity analyses (exploratory)", "",
         "Unadjusted 95% percentile bootstrap intervals of paired differences in Y (pp). "
         "Sensitivity variants: master seed 31000001, 30 replications. 'Frozen' = the "
         "evaluation estimate for the same scenario and comparison (seed 90000001, 300 "
         "replications). All results are exploratory.", ""]  # fmt: skip
    for v in out.variant.unique():
        sub = out[(out.variant == v) & (out.metric.isin(["Y", "Y_theta2", "Y_theta8"]))]
        if sub.empty:
            continue
        L += [f"## {v}", "", f"{sub.description.iloc[0]}", "",
              "| Scenario | Comparison | variant Δ (pp) | 95% CI | frozen Δ (pp) | frozen 95% CI |",
              "|---|---|---|---|---|---|"]  # fmt: skip
        for _, r in sub.iterrows():
            fz = "–" if pd.isna(r.frozen_mean) else f"{r.frozen_mean * 100:.2f}"
            fci = ("–" if pd.isna(r.frozen_mean) else
                   f"[{r.frozen_ci95_lo * 100:.2f}, {r.frozen_ci95_hi * 100:.2f}]")  # fmt: skip
            vci = f"[{r.ci95_lo * 100:.2f}, {r.ci95_hi * 100:.2f}]"
            row = [r.scenario, r.comparison, f"{r['mean'] * 100:.2f}", vci, fz, fci]
            L.append("| " + " | ".join(row) + " |")
        L.append("")
    (SENS / "sensitivity_report.md").write_text("\n".join(L) + "\n")
    print(f"{len(out)} rows written")


if __name__ == "__main__":
    main()
