"""Analyse a raw_results.csv: tables, figures and an auto-generated statistics report.

python scripts/analyse_results.py --in results/frozen --figures figures
python scripts/analyse_results.py --in results/dev/dev_full --figures results/dev/dev_full/figures

Everything printed or plotted is computed from the raw replication rows.
"""

from __future__ import annotations

import argparse
import json
import zlib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from bordercare import analysis as an  # noqa: E402

POL_COLORS = {"P0": "#257de0", "P1": "#f47230", "P2": "#00b894", "P3": "#f2a600"}
TEXT, GRID = "#191919", "#e5e5e5"
EXPL_METRICS = [
    "Y", "NL_Y", "DE_Y", "urgent_Y", "standard_Y", "localonly_Y", "Y_theta2", "Y_theta8",
    "wait_mean_cens", "wait_p90_cens", "unadmitted_at_end", "blocking_hours_per_1000",
    "non_home_admission_share", "non_home_aftercare", "transfer_burden_minutes",
    "cost_illustrative", "access_gap_NL_minus_DE",
]  # fmt: skip
SCEN_CONTRASTS = [  # RQ4/RQ5 exploratory contrasts of the P1-P0 effect
    ("S03", "S04"), ("S05", "S04"), ("S06", "S04"), ("S10", "S04"),
    ("S08", "S01"), ("S09", "S01"), ("S07", "S01"), ("S03", "S01"),
]  # fmt: skip


def style(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#999999")
    ax.tick_params(colors=TEXT, labelsize=8)


def scenario_effect(df, s_new, s_ref, policy, metric):
    a = df[(df.scenario == s_new) & (df.policy == policy)].set_index("rep")[metric]
    b = df[(df.scenario == s_ref) & (df.policy == policy)].set_index("rep")[metric]
    x = (a - b.loc[a.index]).to_numpy(float)
    # Correction C1 (analysis v1.1): the seed key was hash(tuple), which Python
    # randomises per process; crc32 is deterministic.
    key = zlib.crc32(f"{s_new}|{s_ref}|{policy}|{metric}".encode()) % 10_000
    bm = an.boot_means(x, an._rng(4, key))
    lo, hi = an.percentile_ci(bm, 0.95)
    return dict(contrast=f"{metric}({s_new}) - {metric}({s_ref}) under {policy}", metric=metric,
                mean=float(x.mean()), mcse=float(x.std(ddof=1) / np.sqrt(len(x))),
                ci95_lo=lo, ci95_hi=hi, analysis="exploratory")  # fmt: skip


def fig_means(summ, metric, ylabel, path, scenarios, policies, pct=True, title=None):
    fig, ax = plt.subplots(figsize=(10, 3.6), dpi=150)
    w = 0.8 / len(policies)
    for k, p in enumerate(policies):
        sub = summ[(summ.metric == metric) & (summ.policy == p)].set_index("scenario")
        sub = sub.reindex(scenarios)
        f = 100 if pct else 1
        x = np.arange(len(scenarios)) + (k - (len(policies) - 1) / 2) * w
        ax.bar(x, sub["mean"] * f, width=w * 0.92, color=POL_COLORS[p], label=p)
        ax.errorbar(x, sub["mean"] * f, yerr=[(sub["mean"] - sub["ci95_lo"]) * f,
                    (sub["ci95_hi"] - sub["mean"]) * f], fmt="none", ecolor="#444444",
                    elinewidth=0.8, capsize=1.5)  # fmt: skip
    ax.set_xticks(np.arange(len(scenarios)), scenarios)
    ax.set_ylabel(ylabel, color=TEXT, fontsize=9)
    style(ax)
    ax.legend(frameon=False, fontsize=8, ncol=len(policies), loc="upper left")
    if title:
        ax.set_title(title, fontsize=9, color=TEXT, loc="left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_forest(conf, path):
    pairs = list(dict.fromkeys(zip(conf.new, conf.ref, strict=True)))
    fig, axes = plt.subplots(1, len(pairs), figsize=(3.4 * len(pairs), 4.2), dpi=150,
                             sharey=True)  # fmt: skip
    axes = np.atleast_1d(axes)
    for ax, (new, ref) in zip(axes, pairs, strict=True):
        sub = conf[(conf.new == new) & (conf.ref == ref)].iloc[::-1]
        y = np.arange(len(sub))
        ax.axvspan(-2, 2, color="#f0f0f0", zorder=0)
        ax.axvline(0, color="#999999", linewidth=0.8)
        ax.hlines(y, sub.ci_adj_pct_lo * 100, sub.ci_adj_pct_hi * 100, color=POL_COLORS[new],
                  linewidth=2)  # fmt: skip
        ax.plot(sub["mean"] * 100, y, "o", color=POL_COLORS[new], markersize=4.5,
                markeredgecolor="white", markeredgewidth=1)  # fmt: skip
        ax.set_yticks(y, sub.scenario)
        ax.set_title(f"{new} − {ref}", fontsize=9, color=TEXT)
        ax.set_xlabel("Δ Y (percentage points)", fontsize=8, color=TEXT)
        style(ax)
        ax.grid(axis="x", color=GRID, linewidth=0.8)
    fig.suptitle("Confirmatory comparisons: mean paired difference with\nBonferroni-adjusted "
                 "bootstrap CI (shaded band = ±δ = ±2 pp)", fontsize=8.5, color=TEXT)  # fmt: skip
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_regional(expl, path, scenarios):
    sub = expl[(expl.new == "P1") & (expl.ref == "P0") & expl.metric.isin(["NL_Y", "DE_Y"])]
    fig, ax = plt.subplots(figsize=(10, 3.6), dpi=150)
    cols = {"NL_Y": "#257de0", "DE_Y": "#f47230"}
    for k, m in enumerate(["NL_Y", "DE_Y"]):
        s = sub[sub.metric == m].set_index("scenario").reindex(scenarios)
        x = np.arange(len(scenarios)) + (k - 0.5) * 0.3
        ax.errorbar(x, s["mean"] * 100, yerr=[(s["mean"] - s.ci95_pct_lo) * 100,
                    (s.ci95_pct_hi - s["mean"]) * 100], fmt="o", color=cols[m],
                    markersize=5, elinewidth=1.5, capsize=0,
                    label=m.replace("_Y", " patients"))  # fmt: skip
    ax.axhline(0, color="#999999", linewidth=0.8)
    ax.set_xticks(np.arange(len(scenarios)), scenarios)
    ax.set_ylabel("Δ Y, P1 − P0 (pp)", fontsize=9, color=TEXT)
    ax.set_title("Regional effects of P1 vs P0 (exploratory, unadjusted 95% CI)", fontsize=9,
                 loc="left", color=TEXT)  # fmt: skip
    style(ax)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_runtime(df, path, scenarios):
    sub = df[df.policy.isin(["P2", "P3"])]
    fig, ax = plt.subplots(figsize=(10, 3.4), dpi=150)
    for k, p in enumerate(["P2", "P3"]):
        g = sub[sub.policy == p]
        data = [g[g.scenario == s]["solver_runtime_mean_s"].to_numpy() * 1000 for s in scenarios]
        pos = np.arange(len(scenarios)) + (k - 0.5) * 0.35
        bp = ax.boxplot(data, positions=pos, widths=0.28, patch_artist=True, showfliers=False)
        for b in bp["boxes"]:
            b.set(facecolor=POL_COLORS[p], edgecolor="#444444", linewidth=0.6)
        for med in bp["medians"]:
            med.set(color="#191919")
        ax.plot([], [], "s", color=POL_COLORS[p], label=p)
    ax.set_xticks(np.arange(len(scenarios)), scenarios)
    ax.set_ylabel("mean solve time per\nnon-trivial epoch (ms)", fontsize=9, color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def md_table(t: pd.DataFrame) -> str:
    def f(v):
        return f"{v:.4g}" if isinstance(v, float) else str(v)

    rows = ["| " + " | ".join(t.columns) + " |", "|" + "---|" * len(t.columns)]
    rows += ["| " + " | ".join(f(v) for v in r) + " |" for r in t.itertuples(index=False)]
    return "\n".join(rows)


def fmt_ci(lo, hi, f=100, d=2):
    return f"[{lo * f:.{d}f}, {hi * f:.{d}f}]"


def report(out, conf, expl, summ, diag, crn, contr, conc, bad, meta, scenarios) -> str:
    L = ["# Statistical analysis report (auto-generated)", ""]
    L += [f"Source: `{meta.get('source')}`; stage: **{meta.get('stage')}**; master seed "
          f"{meta.get('master_seed')}; replications per scenario×policy: "
          f"{meta.get('n_reps')}; excluded (scenario, replication) pairs: "
          f"{len(bad)}.", ""]  # fmt: skip
    L += ["All numbers below are computed by `scripts/analyse_results.py` from the raw "
          "replication rows. They describe a **synthetic model**; they are not evidence about "
          "any real health system.", ""]  # fmt: skip
    L += ["## 1. Confirmatory family (primary outcome Y, 30 paired comparisons)", "",
          "Δ = Y(new) − Y(reference), in percentage points (pp); negative = fewer delayed "
          "admissions. CI: Bonferroni-adjusted percentile bootstrap (level 1 − 0.05/m), "
          "B = 10 000. p: paired t-test, Holm-adjusted. Classification per "
          "docs/research_questions.md with δ = 2 pp.", "",
          "| Comparison | Scenario | mean Δ (pp) | MCSE | adj. CI (pp) | adj. t-CI (pp) | "
          "p (Holm) | Classification |", "|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for _, r in conf.iterrows():
        L.append(f"| {r.new}−{r.ref} | {r.scenario} | {r['mean'] * 100:.2f} | "
                 f"{r.mcse * 100:.2f} | {fmt_ci(r.ci_adj_pct_lo, r.ci_adj_pct_hi)} | "
                 f"{fmt_ci(r.ci_adj_t_lo, r.ci_adj_t_hi)} | {r.p_holm:.2g} | "
                 f"{r.classification} |")  # fmt: skip
    n_mis = int((conf.classification != conf.classification_t).sum())
    L += ["", f"Bootstrap vs t-interval classification disagreements: {n_mis}.", ""]
    L += ["## 2. Primary outcome by scenario and policy (mean, 95% t-CI)", "",
          "| Scenario | " + " | ".join(sorted(set(summ.policy))) + " |",
          "|---|" + "---|" * len(set(summ.policy))]  # fmt: skip
    for s in scenarios:
        cells = []
        for p in sorted(set(summ.policy)):
            r = summ[(summ.scenario == s) & (summ.policy == p) & (summ.metric == "Y")]
            if len(r):
                r = r.iloc[0]
                cells.append(f"{r['mean'] * 100:.1f} {fmt_ci(r.ci95_lo, r.ci95_hi, d=1)}")
            else:
                cells.append("–")
        L.append(f"| {s} | " + " | ".join(cells) + " |")
    L += ["", "## 3. Exploratory subgroup and secondary comparisons (unadjusted 95% CI)", "",
          "Full table: `exploratory_comparisons.csv`. Selected rows (P1−P0):", "",
          "| Scenario | NL_Y Δ (pp) | DE_Y Δ (pp) | urgent_Y Δ | localonly_Y Δ | "
          "blocking h/1000 Δ |", "|---|---|---|---|---|---|"]  # fmt: skip
    for s in scenarios:
        e = expl[(expl.scenario == s) & (expl.new == "P1") & (expl.ref == "P0")].set_index("metric")

        def c(m, f=100, e=e):
            if m not in e.index:
                return "–"
            r = e.loc[m]
            return f"{r['mean'] * f:.2f} {fmt_ci(r.ci95_pct_lo, r.ci95_pct_hi, f)}"

        L.append(f"| {s} | {c('NL_Y')} | {c('DE_Y')} | {c('urgent_Y')} | {c('localonly_Y')} | "
                 f"{c('blocking_hours_per_1000', 1)} |")  # fmt: skip
    L += ["", "### RQ6 concealment indicator", ""]
    flagged = conc[conc.concealment]
    if len(flagged):
        L += ["| Comparison | Scenario | Subgroup | aggregate Δ (pp) | subgroup Δ (pp) "
              "| subgroup CI |",
              "|---|---|---|---|---|---|"]  # fmt: skip
        for _, r in flagged.iterrows():
            L.append(f"| {r.new}−{r.ref} | {r.scenario} | {r.subgroup} | "
                     f"{r.aggregate_mean * 100:.2f} | {r.subgroup_mean * 100:.2f} | "
                     f"{fmt_ci(r.subgroup_ci_lo, r.subgroup_ci_hi)} |")  # fmt: skip
    else:
        L.append("No comparison met the concealment criterion.")
    L += [
        "",
        "### Exploratory scenario contrasts",
        "",
        "| Contrast | mean | 95% CI |",
        "|---|---|---|",
    ]
    for _, r in contr.iterrows():
        f = 100 if r.metric.endswith("Y") else 1
        unit = " pp" if f == 100 else ""
        L.append(
            f"| {r.contrast} | {r['mean'] * f:.2f}{unit} | {fmt_ci(r.ci95_lo, r.ci95_hi, f)} |"
        )
    L += ["", "## 4. Common random numbers: variance of paired vs independent differences", "",
          "| Comparison | Scenario | var ratio |", "|---|---|---|"]  # fmt: skip
    for _, r in crn.iterrows():
        L.append(f"| {r.new}−{r.ref} | {r.scenario} | {r.variance_ratio:.3f} |")
    L += ["", "## 5. Solver diagnostics (P2, P3)", "", md_table(diag), ""]
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", default=None, help="tables directory (default: <in>/analysis)")
    ap.add_argument("--figures", required=True)
    a = ap.parse_args()
    inp = Path(a.inp)
    out = Path(a.out) if a.out else inp / "analysis"
    figs = Path(a.figures)
    out.mkdir(parents=True, exist_ok=True)
    figs.mkdir(parents=True, exist_ok=True)
    df, bad = an.load_raw(inp / "raw_results.csv")
    meta = (
        json.loads((inp / "run_metadata.json").read_text())
        if (inp / "run_metadata.json").exists()
        else {}
    )
    scenarios = sorted(df.scenario.unique())
    policies = sorted(df.policy.unique())
    meta.update(
        source=str(inp.as_posix()), n_reps=int(df.groupby(["scenario", "policy"]).size().min())
    )

    summ = an.summary_table(df, an.KEY_METRICS + ["Y_theta2", "Y_theta8"])
    conf = an.confirmatory(df, scenarios)
    expl = an.exploratory(df, scenarios, EXPL_METRICS)
    conc = an.concealment(expl)
    crn = an.crn_efficiency(df, scenarios)
    contr = pd.DataFrame(
        [an.contrast_of_effects(df, s1, s2, key=(3, i)) for i, (s1, s2) in enumerate(SCEN_CONTRASTS)
         if s1 in scenarios and s2 in scenarios]
        + [scenario_effect(df, "S07", "S01", p, m) for p in policies
           for m in ("blocking_hours_per_1000", "Y") if "S07" in scenarios]
    )  # fmt: skip
    dcols = ["solver_solved", "solver_fallbacks", "solver_timeouts", "solver_failures",
             "solver_runtime_mean_s", "solver_runtime_max_s", "solver_max_vars",
             "solver_protection_epochs", "solver_forecast_mae"]  # fmt: skip
    dsub = df[df.policy.isin(["P2", "P3"])]
    if len(dsub):
        diag = (dsub.groupby(["scenario", "policy"])[[c for c in dcols if c in dsub]]
                .agg(["mean", "max"]))  # fmt: skip
        diag.columns = [f"{c}_{s}" for c, s in diag.columns]
        keep = [
            c
            for c in diag.columns
            if c.endswith("_mean")
            or c in ("solver_fallbacks_max", "solver_timeouts_max", "solver_runtime_max_s_max")
        ]
        diag = diag[keep].reset_index()
        diag["fallbacks_total"] = (
            dsub.groupby(["scenario", "policy"])["solver_fallbacks"].sum().values
        )
    else:
        diag = pd.DataFrame()

    for name, t in [("summary_by_scenario_policy", summ), ("confirmatory_Y", conf),
                    ("exploratory_comparisons", expl), ("concealment_RQ6", conc),
                    ("crn_efficiency", crn), ("scenario_contrasts", contr),
                    ("solver_diagnostics", diag), ("excluded_replications", bad)]:  # fmt: skip
        t.to_csv(out / f"{name}.csv", index=False, float_format="%.15g", lineterminator="\n")

    fig_means(summ, "Y", "Y: share delayed > 4 h (%)", figs / "fig1_Y_by_scenario.png",
              scenarios, policies,
              title="Primary outcome Y by scenario and policy (mean, 95% CI)")  # fmt: skip
    fig_forest(conf, figs / "fig2_confirmatory_forest.png")
    fig_regional(expl, figs / "fig3_regional_effects_RQ6.png", scenarios)
    fig_means(summ, "blocking_hours_per_1000", "bed-blocking hours\nper 1000 cohort patients",
              figs / "fig4_bed_blocking_RQ3.png", scenarios, policies, pct=False,
              title="Bed-blocking (mean, 95% CI)")  # fmt: skip
    fig_means(summ, "non_home_admission_share", "non-home admissions (%)",
              figs / "fig5_non_home_admissions.png", scenarios, policies,
              title="Share of cohort admitted outside the home region (mean, 95% CI)")  # fmt: skip
    if {"P2", "P3"} & set(policies):
        fig_runtime(df, figs / "fig6_solver_runtime.png", scenarios)
    fig_means(summ, "wait_mean_cens", "mean admission delay (h)\n(censored at run end)",
              figs / "fig7_mean_wait.png", scenarios, policies, pct=False,
              title="Mean admission delay incl. travel/admin (mean, 95% CI)")  # fmt: skip
    (out / "statistical_report.md").write_text(
        report(out, conf, expl, summ, diag, crn, contr, conc, bad, meta, scenarios)
    )
    print(conf[["new", "ref", "scenario", "mean", "ci_adj_pct_lo", "ci_adj_pct_hi",
                "classification"]].to_string())  # fmt: skip


if __name__ == "__main__":
    main()
