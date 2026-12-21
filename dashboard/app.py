"""BorderCare-Sim research demonstrator (Streamlit).

Run:  streamlit run dashboard/app.py
Development preview: BORDERCARE_RESULTS=results/dev/dev_full streamlit run dashboard/app.py

All numbers come from archived model output (results/frozen/ by default) or, on the
laboratory page, from a live exploratory simulation. Synthetic data only.
"""

from __future__ import annotations

import sys
from pathlib import Path

import altair as alt
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))
sys.path.insert(0, str(ROOT / "src"))

import data as D  # noqa: E402

POL_COLORS = {"P0": "#257de0", "P1": "#f47230", "P2": "#00b894", "P3": "#f2a600"}
POL_DESC = {
    "P0": "Independent regional planning (greedy, home region only)",
    "P1": "Collaborative greedy heuristic (home first, then cross-border if eligible)",
    "P2": "Collaborative lexicographic MILP, myopic (one epoch at a time)",
    "P3": "P2 + forecast-based protection of local beds",
}
DISCLAIMER = (
    "**Synthetic research prototype.** All hospitals, regions, patients and parameters are "
    "fictional. Results describe a stochastic model, not any real health system, and are not "
    "evidence of real-world effectiveness. This is not a clinical decision-support system."
)

st.set_page_config(page_title="BorderCare-Sim", layout="wide")


@st.cache_data
def get_data(path: str):
    return D.load(Path(path))


@st.cache_data
def get_sensitivity():
    return D.load_sensitivity()


def color_scale(policies):
    return alt.Scale(domain=list(policies), range=[POL_COLORS[p] for p in policies])


def ci_chart(df: pd.DataFrame, ylab: str, scale: float = 1.0):
    df = df.copy()
    for c in ("mean", "lo", "hi"):
        df[c] = df[c] * scale
    pols = sorted(df.policy.unique())
    base = alt.Chart(df).encode(
        x=alt.X("scenario:N", title=None),
        xOffset=alt.XOffset("policy:N"),
        color=alt.Color("policy:N", scale=color_scale(pols), legend=alt.Legend(orient="top")),
        tooltip=["scenario", "policy", alt.Tooltip("mean:Q", format=".2f"),
                 alt.Tooltip("lo:Q", format=".2f", title="95% CI low"),
                 alt.Tooltip("hi:Q", format=".2f", title="95% CI high"), "n"],
    )  # fmt: skip
    bars = base.mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        y=alt.Y("mean:Q", title=ylab)
    )
    err = base.mark_rule(color="#444444").encode(y="lo:Q", y2="hi:Q")
    return (bars + err).properties(height=320)


# ----------------------------------------------------------------------------- sidebar
st.sidebar.title("BorderCare-Sim")
PAGES = [
    "1 Research overview",
    "2 Healthcare network",
    "3 Policy comparison",
    "4 Optimisation analysis",
    "5 Scenario sensitivity",
    "6 Regional accessibility",
    "7 Interactive laboratory",
]
page = st.sidebar.radio("Page", PAGES)
rdir = D.results_dir()
have_results = (rdir / "raw_results.csv").exists()
if have_results:
    data = get_data(str(rdir))
    raw = data["raw"][data["raw"]["status"] != "failed"]
    src_label = "FROZEN EVALUATION" if D.is_frozen(rdir) else f"NON-FROZEN ({rdir.name})"
    st.sidebar.markdown(f"**Source:** {src_label}  \n`{rdir.relative_to(ROOT)}`")
    adir = D.analysis_dir(rdir)
    st.sidebar.markdown(f"**Analysis tables:** `{adir.name}`")
    for c in D.corrections(rdir):
        st.sidebar.caption(
            f"Includes documented correction {c['id']} ({c['version']}); the simulation "
            f"results are unaffected. Details: docs/corrections.md."
        )
    probs = D.consistency_problems(data)
    st.sidebar.markdown(
        "Consistency check vs raw rows: "
        + ("✅ passed" if not probs else f"❌ {len(probs)} issues")
    )
else:
    data, raw = {}, pd.DataFrame()
    st.sidebar.warning("No results found in " + str(rdir))
st.sidebar.caption(DISCLAIMER)


def need_results():
    if not have_results:
        st.info("Archived results are not available yet.")
        st.stop()
    if not D.is_frozen(rdir):
        st.warning("These are NOT the frozen evaluation results (development/preview data).")


# ------------------------------------------------------------------------------ page 1
if page.startswith("1"):
    st.title("Cross-border healthcare capacity: a stochastic simulation study")
    st.markdown(DISCLAIMER)
    st.header("Research questions")
    st.markdown(
        "- **RQ1 (primary):** when does coordinated cross-border allocation improve timely "
        "access relative to independent local planning?\n"
        "- RQ2: value of mathematical optimisation (MILP) over a greedy heuristic\n"
        "- RQ3: role of aftercare bottlenecks (bed-blocking)\n"
        "- RQ4: demand surges, capacity shortages, correlated stress\n"
        "- RQ5: transfer delays, administrative and eligibility restrictions\n"
        "- RQ6: distributional (regional, priority-class) effects\n"
        "- RQ7: forecast-aware allocation\n\n"
        "Full wording and hypotheses: `docs/research_questions.md`."
    )
    st.header("Conceptual model")
    st.markdown(
        "Two fictional regions (NL, DE), each with one acute hospital and one aftercare "
        "facility. Patients arrive (time-varying, day-level noise), wait for a bed, are "
        "treated, and a share then needs aftercare. A patient ready for aftercare keeps the "
        "hospital bed (**bed-blocking**) until an aftercare place is assigned. Every hour, a "
        "policy assigns waiting patients to beds and blocking patients to aftercare places. "
        "Non-home allocations incur travel and administrative delay; eligibility is "
        "restricted (urgent patients are never moved across the border, assumption A4). "
        "Details: `docs/conceptual_model.md`."
    )
    st.header("Policies")
    st.table(pd.DataFrame({"Policy": list(POL_DESC), "Definition": list(POL_DESC.values())}))
    st.markdown(
        "**Primary outcome Y**: share of cohort patients whose admission delay (incl. travel "
        "and administrative delay) exceeds θ = 4 h (θ is not a clinical standard). Relevance "
        "threshold δ = 2 percentage points."
    )
    st.header("Key findings (generated from the confirmatory analysis table)")
    need_results()
    conf = data.get("confirmatory_Y", pd.DataFrame())
    if len(conf):
        for (new, ref), g in conf.groupby(["new", "ref"], sort=False):
            counts = g.classification.value_counts()
            parts = [f"{v} × {k}" for k, v in counts.items()]
            st.markdown(f"- **{new} vs {ref}** across {len(g)} scenarios: " + "; ".join(parts))
            worse = g[g.ci_adj_pct_lo > 0]
            if len(worse):
                st.markdown(
                    f"  - ⚠️ {new} is *detectably worse* than {ref} (adjusted CI wholly above 0) "
                    f"in: {', '.join(worse.scenario)} — whatever the relevance class."
                )
        tab = conf[["new", "ref", "scenario", "mean", "ci_adj_pct_lo", "ci_adj_pct_hi",
                    "p_holm", "classification"]].copy()  # fmt: skip
        for c in ("mean", "ci_adj_pct_lo", "ci_adj_pct_hi"):
            tab[c] = (tab[c] * 100).round(2)
        tab.columns = ["new", "ref", "scenario", "mean Δ Y (pp)", "adj. CI low (pp)",
                       "adj. CI high (pp)", "p (Holm)", "classification"]  # fmt: skip
        st.dataframe(tab, hide_index=True, use_container_width=True)
        st.caption("Δ = new − reference; negative = fewer delayed admissions. Bonferroni-"
                   "adjusted bootstrap intervals over the 30-comparison family.")  # fmt: skip
    st.header("Scientific limitations")
    st.markdown(
        "- Entirely synthetic parameters; no empirical calibration or validation.\n"
        "- No clinical outcomes or transfer safety; operational metrics are not proxies.\n"
        "- Simplified network (2 hospitals, 2 aftercare facilities, one bed type).\n"
        "- Policies have perfect knowledge of current state and no reneging/diversion.\n"
        "- Several stress scenarios are overloaded by design (absolute levels depend on run "
        "length).\n"
        "- The frozen protocol was not reviewed by the project owner before evaluation.\n\n"
        "See `docs/research_report.md` (Limitations)."
    )

# ------------------------------------------------------------------------------ page 2
elif page.startswith("2"):
    st.title("Fictional healthcare network")
    st.markdown(DISCLAIMER)
    from bordercare.scenarios import load_scenarios, scenario_config

    sid = st.selectbox("Scenario", list(load_scenarios()))
    cfg = scenario_config(sid)
    pol = st.selectbox("Policy (for mean flows)", ["P0", "P1", "P2", "P3"], index=1)
    fl = None
    if have_results:
        g = raw[(raw.scenario == sid) & (raw.policy == pol)]
        if len(g):
            fl = {k: g[k].mean() for k in ("NL_non_home_admissions", "DE_non_home_admissions",
                                           "non_home_aftercare", "aftercare_placements",
                                           "blocking_hours_per_1000", "NL_n_cohort",
                                           "DE_n_cohort")}  # fmt: skip
    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=110)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    ax.axvline(5, color="#999999", linestyle="--", linewidth=1)
    ax.text(2.5, 5.7, "Region NL (fictional)", ha="center", fontsize=10)
    ax.text(7.5, 5.7, "Region DE (fictional)", ha="center", fontsize=10)
    boxes = {"H_NL": (1.2, 3.4), "H_DE": (6.2, 3.4), "AC_NL": (1.2, 0.6), "AC_DE": (6.2, 0.6)}
    t_mid = cfg.warmup_h + 35 * 24
    for n, (x, y) in boxes.items():
        kind = "Hospital" if n.startswith("H") else "Aftercare"
        cap0 = cfg.facility(n).capacity
        capm = cfg.capacity_at(n, t_mid)
        ax.add_patch(plt.Rectangle((x, y), 2.6, 1.5, facecolor="#eef4fc" if kind == "Hospital"
                                   else "#eefaf6", edgecolor="#555555"))  # fmt: skip
        txt = f"{kind} {n}\nbase capacity {cap0}"
        if capm != cap0:
            txt += f"\n(day 35: {capm})"
        ax.text(x + 1.3, y + 0.75, txt, ha="center", va="center", fontsize=8.5)
    kw = dict(arrowstyle="->", color="#f47230", linewidth=1.6)
    ax.annotate("", xy=(6.2, 4.4), xytext=(3.8, 4.4), arrowprops=kw)
    ax.annotate("", xy=(3.8, 3.8), xytext=(6.2, 3.8), arrowprops=kw)
    ax.annotate("", xy=(2.5, 2.1), xytext=(2.5, 3.4), arrowprops=dict(arrowstyle="->"))
    ax.annotate("", xy=(7.5, 2.1), xytext=(7.5, 3.4), arrowprops=dict(arrowstyle="->"))
    ax.annotate("", xy=(6.2, 1.6), xytext=(3.8, 3.5), arrowprops=dict(arrowstyle="->",
                color="#00b894", linestyle=":"))  # fmt: skip
    ax.text(5, 4.6, f"cross-border admission\n{cfg.hosp_cross_min:.0f} min + admin "
            f"{cfg.admin_mean_h:g} h", ha="center", fontsize=7.5)  # fmt: skip
    if fl:
        ax.text(5, 4.15, f"NL→H_DE: {fl['NL_non_home_admissions']:.1f}", ha="center",
                fontsize=7.5, color="#b04a10")  # fmt: skip
        ax.text(5, 3.45, f"DE→H_NL: {fl['DE_non_home_admissions']:.1f}", ha="center",
                fontsize=7.5, color="#b04a10")  # fmt: skip
        ax.text(5, 2.3, f"non-home aftercare: {fl['non_home_aftercare']:.1f}", ha="center",
                fontsize=7.5, color="#007a62")  # fmt: skip
    ax.text(2.6, 2.6, "discharge-ready → aftercare\n(bed blocked while waiting)", fontsize=7)
    st.pyplot(fig)
    if fl:
        st.caption(f"Flows: mean counts per replication over the 90-day cohort under {pol} "
                   f"({'frozen' if D.is_frozen(rdir) else 'non-frozen'} results). Mean cohort "
                   f"size NL {fl['NL_n_cohort']:.0f}, DE {fl['DE_n_cohort']:.0f}; aftercare "
                   f"placements {fl['aftercare_placements']:.0f}; bed-blocking "
                   f"{fl['blocking_hours_per_1000']:.0f} h per 1000 patients.")  # fmt: skip
    st.markdown(
        f"**Capacity constraints:** a bed is free only if not occupied or reserved for a "
        f"patient in transit. **Bed-blocking:** {cfg.p_aftercare:.0%} of patients need "
        f"aftercare; a ready patient keeps the hospital bed until an aftercare place is "
        f"assigned. **Eligibility:** standard patients cross-border eligible with probability "
        f"{cfg.p_elig_hospital['standard']:.0%}, urgent patients never (A4); aftercare "
        f"eligibility {cfg.p_elig_aftercare:.0%}."
    )

# ------------------------------------------------------------------------------ page 3
elif page.startswith("3"):
    st.title("Policy comparison")
    need_results()
    metrics = {
        "Y — share delayed > 4 h (%)": ("Y", 100),
        "Mean admission delay (h, censored at run end)": ("wait_mean_cens", 1),
        "P90 admission delay (h)": ("wait_p90_cens", 1),
        "Throughput (discharges in window)": ("throughput_window", 1),
        "Hospital occupancy H_NL (%)": ("occupancy_H_NL", 100),
        "Hospital occupancy H_DE (%)": ("occupancy_H_DE", 100),
        "Aftercare occupancy AC_NL (%)": ("occupancy_AC_NL", 100),
        "Aftercare occupancy AC_DE (%)": ("occupancy_AC_DE", 100),
        "Cross-border (non-home) admissions (% of cohort)": ("non_home_admission_share", 100),
        "Non-home aftercare placements (count)": ("non_home_aftercare", 1),
    }
    lab = st.selectbox("Metric", list(metrics))
    m, f = metrics[lab]
    pols = st.multiselect("Policies", ["P0", "P1", "P2", "P3"], ["P0", "P1", "P2", "P3"])
    df = D.mean_ci(raw[raw.policy.isin(pols)], m)
    st.altair_chart(ci_chart(df, lab, f), use_container_width=True)
    st.caption("Bars: mean over replications; lines: 95% t-interval of the mean (Monte "
               "Carlo uncertainty only).")  # fmt: skip
    st.subheader("Paired differences vs P0 (exploratory, unadjusted 95% CI)")
    ex = data.get("exploratory_comparisons", pd.DataFrame())
    if len(ex):
        cols = ["scenario", "new", "ref", "mean", "ci95_pct_lo", "ci95_pct_hi", "n"]
        sub = ex[(ex.metric == m) & (ex.ref == "P0")][cols]
        sub = sub.assign(**{c: sub[c] * f for c in ("mean", "ci95_pct_lo", "ci95_pct_hi")})
        st.dataframe(sub.round(3), hide_index=True, use_container_width=True)

# ------------------------------------------------------------------------------ page 4
elif page.startswith("4"):
    st.title("Optimisation analysis")
    st.subheader("A transparent numerical allocation example (computed live)")
    from bordercare.entities import BlockingPatient, FacilityState, Snapshot, WaitingPatient
    from bordercare.optimization import build_problem, solve_lexicographic, to_decision
    from bordercare.policies import greedy_decision

    MIN = {("NL", "H_NL"): 0.0, ("DE", "H_DE"): 0.0, ("NL", "H_DE"): 90.0,
           ("DE", "H_NL"): 90.0, ("H_NL", "AC_NL"): 30.0, ("H_DE", "AC_DE"): 30.0,
           ("H_NL", "AC_DE"): 90.0, ("H_DE", "AC_NL"): 90.0}  # fmt: skip
    snap = Snapshot(
        10.0,
        {"H_NL": FacilityState("H_NL", "hospital", "NL", 2, 2, 0),
         "H_DE": FacilityState("H_DE", "hospital", "DE", 2, 1, 0),
         "AC_NL": FacilityState("AC_NL", "aftercare", "NL", 1, 1, 0),
         "AC_DE": FacilityState("AC_DE", "aftercare", "DE", 1, 0, 0)},
        (WaitingPatient(1, "NL", False, True, 4.0), WaitingPatient(2, "NL", False, False, 8.0)),
        (BlockingPatient(3, "NL", "H_NL", True, 9.0),), MIN, 1.0,
    )  # fmt: skip
    st.markdown(
        "State at t = 10 h: H_NL full (2/2), H_DE one free bed, AC_NL full, AC_DE one free "
        "place. Waiting: **A** (NL, waited 6 h, cross-border eligible), **B** (NL, waited "
        "2 h, not eligible). Blocking: **R** (NL patient in H_NL, ready for aftercare, "
        "eligible)."
    )
    name = {1: "A", 2: "B", 3: "R"}
    p = build_problem(snap, True)
    res = solve_lexicographic(p)
    rows = []
    for lab, dec in [("P0", greedy_decision(snap, False)), ("P1", greedy_decision(snap, True)),
                     ("P2 (MILP)", to_decision(p, res.x, res.y))]:  # fmt: skip
        rows.append({"policy": lab,
                     "admissions": ", ".join(f"{name[i]}→{h}" for i, h in dec.admissions) or "–",
                     "aftercare": ", ".join(f"{name[j]}→{a}" for j, a in dec.placements) or "–",
                     "patients admitted": len(dec.admissions)})  # fmt: skip
    st.table(pd.DataFrame(rows))
    st.markdown(
        f"MILP objective levels (L1 admissions, L2 priority score, L3 aftercare placements, "
        f"L4 non-home allocations, L5 nominal minutes): **{res.levels}**. Placing R in AC_DE "
        f"frees R's bed in H_NL for B (who can only use H_NL), while A uses the free bed in "
        f"H_DE. The greedy rule P1 admits only one patient because it sends A to H_DE before "
        f"considering B, and its aftercare pass places R but then gives the freed bed to A."
    )
    st.markdown(
        "**Resource constraints:** one assignment per patient (C1); aftercare capacity (C2); "
        "hospital capacity including beds freed in the same epoch (C3, with overflow handling "
        "after capacity reductions); eligibility edges (C4); P3 protection constraint (C7). "
        "See `docs/mathematical_formulation.md`."
    )
    need_results()
    st.subheader("Greedy (P1) versus MILP (P2): confirmatory comparison on Y")
    conf = data.get("confirmatory_Y", pd.DataFrame())
    if len(conf):
        g = conf[conf.new == "P2"][["scenario", "mean", "ci_adj_pct_lo", "ci_adj_pct_hi",
                                    "classification"]]  # fmt: skip
        g = g.assign(**{c: (g[c] * 100).round(2) for c in ("mean", "ci_adj_pct_lo",
                                                            "ci_adj_pct_hi")})  # fmt: skip
        st.dataframe(g.rename(columns={"mean": "mean Δ Y (pp)"}), hide_index=True)
    st.subheader("Solver diagnostics (per replication)")
    sd = raw[raw.policy.isin(["P2", "P3"])]
    if not len(sd):
        st.info("No MILP runs in these results.")
        st.stop()
    cols = {"solver_solved": "non-trivial epochs solved", "solver_shortcut_home": "home shortcut",
            "solver_shortcut_none": "nothing-possible shortcut", "solver_fallbacks": "fallbacks",
            "solver_timeouts": "timeouts", "solver_failures": "failures",
            "solver_runtime_mean_s": "mean solve time (s)", "solver_runtime_max_s": "max solve (s)",
            "solver_max_gap": "max MIP gap", "solver_max_vars": "max variables"}  # fmt: skip
    agg = sd.groupby(["scenario", "policy"])[[c for c in cols if c in sd]].mean().reset_index()
    st.dataframe(agg.rename(columns=cols).round(4), hide_index=True, use_container_width=True)
    st.caption(f"Total fallbacks across all P2/P3 runs: {int(sd['solver_fallbacks'].sum())}; "
               f"timeouts: {int(sd['solver_timeouts'].sum())}; failures: "
               f"{int(sd['solver_failures'].sum())}. All accepted solutions are proven optimal "
               "(relative gap 0); solve times are hardware-dependent.")  # fmt: skip
    st.subheader("Objective components (cohort totals, mean per replication)")
    oc = raw.groupby(["scenario", "policy"])[["non_home_admissions", "aftercare_placements",
                                              "non_home_aftercare",
                                              "transfer_burden_minutes"]].mean()  # fmt: skip
    st.dataframe(oc.round(2), use_container_width=True)

# ------------------------------------------------------------------------------ page 5
elif page.startswith("5"):
    st.title("Scenario sensitivity")
    need_results()
    from bordercare.scenarios import load_scenarios

    sc = load_scenarios()
    st.table(pd.DataFrame({"scenario": list(sc), "name": [v["name"] for v in sc.values()]}))
    st.subheader("Effect of collaboration (P1 − P0) and optimisation on Y by scenario")
    ex = data.get("exploratory_comparisons", pd.DataFrame())
    if len(ex):
        e = ex[(ex.metric == "Y") & (ex.ref == "P0")].copy()
        for c in ("mean", "ci95_pct_lo", "ci95_pct_hi"):
            e[c] = e[c] * 100
        pols = sorted(e.new.unique())
        ch = alt.Chart(e).encode(
            x=alt.X("scenario:N", title=None), xOffset="new:N",
            color=alt.Color("new:N", scale=color_scale(pols), title="policy vs P0"),
            tooltip=["scenario", "new", alt.Tooltip("mean:Q", format=".2f"),
                     alt.Tooltip("ci95_pct_lo:Q", format=".2f"),
                     alt.Tooltip("ci95_pct_hi:Q", format=".2f")])  # fmt: skip
        st.altair_chart((ch.mark_point(filled=True, size=60).encode(
            y=alt.Y("mean:Q", title="Δ Y vs P0 (pp)")) + ch.mark_rule().encode(
            y="ci95_pct_lo:Q", y2="ci95_pct_hi:Q")).properties(height=320),
            use_container_width=True)  # fmt: skip
        st.caption("Exploratory, unadjusted 95% bootstrap intervals. Negative = improvement.")
    st.subheader("Scenario contrasts (exploratory)")
    st.dataframe(data.get("scenario_contrasts", pd.DataFrame()).round(4), hide_index=True,
                 use_container_width=True)  # fmt: skip
    st.subheader("Sensitivity analyses (exploratory, separate seeds)")
    sens = get_sensitivity()
    if not sens:
        st.info("Sensitivity results not available.")
    for v, dd in sens.items():
        with st.expander(v):
            ce = dd.get("exploratory_comparisons", pd.DataFrame())
            if len(ce):
                t = ce[ce.metric == "Y"][["scenario", "new", "ref", "mean", "ci95_pct_lo",
                                          "ci95_pct_hi", "n"]]  # fmt: skip
                st.dataframe(t.assign(**{c: (t[c] * 100).round(2) for c in
                                         ("mean", "ci95_pct_lo", "ci95_pct_hi")}),
                             hide_index=True)  # fmt: skip

# ------------------------------------------------------------------------------ page 6
elif page.startswith("6"):
    st.title("Regional accessibility")
    need_results()
    st.markdown("Descriptive, exploratory analysis. No fairness or clinical claims are made.")
    pol = st.multiselect("Policies", ["P0", "P1", "P2", "P3"], ["P0", "P1"])
    for reg in ("NL", "DE"):
        df = D.mean_ci(raw[raw.policy.isin(pol)], f"{reg}_Y")
        st.markdown(f"**Y for {reg} patients (%)**")
        st.altair_chart(ci_chart(df, f"{reg}_Y (%)", 100), use_container_width=True)
    st.subheader("Distribution of waiting-time percentiles across replications")
    sid = st.selectbox("Scenario", sorted(raw.scenario.unique()))
    q = st.selectbox("Statistic", ["wait_median_cens", "wait_p90_cens", "wait_p95_cens",
                                   "wait_mean_cens"])  # fmt: skip
    long = []
    for reg in ("NL", "DE"):
        g = raw[(raw.scenario == sid) & raw.policy.isin(pol)][["policy", f"{reg}_{q}"]]
        long.append(g.rename(columns={f"{reg}_{q}": "hours"}).assign(region=reg))
    long = pd.concat(long)
    st.altair_chart(alt.Chart(long).mark_boxplot().encode(
        x=alt.X("policy:N"), y=alt.Y("hours:Q", title=f"{q} (h) per replication"),
        color=alt.Color("policy:N", scale=color_scale(sorted(long.policy.unique()))),
        column=alt.Column("region:N")).properties(width=280, height=260))  # fmt: skip
    st.subheader("Transfer burden")
    tb = raw.groupby(["scenario", "policy"])[["NL_non_home_admission_share",
                                              "DE_non_home_admission_share",
                                              "transfer_burden_minutes"]].mean()  # fmt: skip
    st.dataframe(tb.round(4), use_container_width=True)
    st.subheader("Does an aggregate improvement conceal a subgroup deterioration? (RQ6)")
    conc = data.get("concealment_RQ6", pd.DataFrame())
    if len(conc):
        flagged = conc[conc.concealment.astype(str) == "True"]
        st.markdown(f"Concealment criterion met in **{len(flagged)}** of {len(conc)} "
                    "(comparison, scenario, subgroup) combinations.")  # fmt: skip
        st.dataframe(flagged, hide_index=True, use_container_width=True)
        st.caption("Criterion (pre-declared): aggregate 95% CI below 0 while a subgroup's 95% "
                   "CI lies wholly above +1 pp. Exploratory; unadjusted.")  # fmt: skip

# ------------------------------------------------------------------------------ page 7
elif page.startswith("7"):
    st.title("Interactive research laboratory (exploratory)")
    st.warning(
        "Results on this page are **single exploratory replications** of a synthetic model. "
        "They are not frozen evaluation results, carry no confidence intervals, and are never "
        "saved to the scientific archive. The evaluation seed is refused."
    )
    from bordercare.demand import generate_patients
    from bordercare.metrics import compute_metrics
    from bordercare.policies import load_policies, make_policy
    from bordercare.scenarios import custom_config
    from bordercare.seeds import SeedPolicyError, check_seed
    from bordercare.simulation import simulate

    c1, c2, c3 = st.columns(3)
    with c1:
        nl = st.slider("Arrival rate NL (patients/day)", 5.0, 20.0, 10.2, 0.2)
        de = st.slider("Arrival rate DE (patients/day)", 5.0, 20.0, 13.6, 0.2)
        hnl = st.slider("Hospital capacity H_NL", 20, 120, 60)
        hde = st.slider("Hospital capacity H_DE", 20, 120, 80)
    with c2:
        anl = st.slider("Aftercare capacity AC_NL", 5, 80, 34)
        ade = st.slider("Aftercare capacity AC_DE", 5, 80, 45)
        trav = st.slider("Cross-border travel (min)", 30, 300, 90, 10)
        adm = st.slider("Administrative delay mean (h)", 0.0, 12.0, 1.0, 0.5)
    with c3:
        elig = st.slider("Standard-patient hospital eligibility", 0.0, 1.0, 0.7, 0.05)
        eac = st.slider("Aftercare eligibility", 0.0, 1.0, 0.6, 0.05)
        pols = st.multiselect("Policies", ["P0", "P1", "P2", "P3"], ["P0", "P1"])
        seed = st.number_input("Random seed (master)", min_value=0, value=12345, step=1)
    days = st.select_slider("Observation days (warm-up 30 d, follow-up 10 d)", [15, 30, 60], 30)
    if st.button("Run exploratory simulation"):
        try:
            check_seed(int(seed), "exploratory")
        except SeedPolicyError as e:
            st.error(str(e))
            st.stop()
        cfg = custom_config({
            "run": {"warmup_days": 30, "observation_days": days, "followup_days": 10},
            "network": {"hospitals": {"H_NL": {"region": "NL", "capacity": hnl},
                                      "H_DE": {"region": "DE", "capacity": hde}},
                        "aftercare": {"AC_NL": {"region": "NL", "capacity": anl},
                                      "AC_DE": {"region": "DE", "capacity": ade}}},
            "demand": {"base_rate_per_day": {"NL": nl, "DE": de}},
            "patients": {"p_elig_hospital": {"urgent": 0.0, "standard": elig},
                         "p_elig_aftercare": eac},
            "transfers": {"hospital_cross_border_minutes": trav,
                          "aftercare_cross_country_minutes": trav,
                          "admin_delay_mean_hours": adm},
        })  # fmt: skip
        tab = generate_patients(cfg, int(seed), 0)
        specs = load_policies()
        rows = []
        with st.spinner("Simulating..."):
            for p in pols:
                r = simulate(cfg, tab, make_policy(p, specs[p]))
                m = compute_metrics(r, tab)
                rows.append({"policy": p, "Y (%)": 100 * m["Y"],
                             "NL_Y (%)": 100 * m["NL_Y"], "DE_Y (%)": 100 * m["DE_Y"],
                             "mean delay (h)": m["wait_mean_cens"],
                             "non-home admissions (%)": 100 * m["non_home_admission_share"],
                             "bed-blocking h/1000": m["blocking_hours_per_1000"],
                             "occ H_NL (%)": 100 * m["occupancy_H_NL"],
                             "occ AC_NL (%)": 100 * m["occupancy_AC_NL"],
                             "cohort size": m["n_cohort"]})  # fmt: skip
        st.dataframe(pd.DataFrame(rows).round(2), hide_index=True, use_container_width=True)
        st.caption(f"One replication, master seed {int(seed)}, {len(tab)} synthetic patients. "
                   "Differences between policies in a single replication can be noise; no "
                   "interval is shown because none can be estimated from one run.")  # fmt: skip
        _ = np  # numpy kept for user extensions
