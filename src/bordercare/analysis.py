"""Statistical analysis of replication-level results (docs/experiment_protocol.md §8).

All inference uses replications as the independent unit; policy comparisons use
paired differences under common random numbers. Differences are always
``new policy - reference policy``; for ``Y`` a negative difference is an
improvement.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

BOOT_B = 10_000
BOOT_SEED = 424242  # bootstrap resampling stream (analysis only, not a model seed)
DELTA = 0.02  # practical-relevance threshold for Y (2 percentage points)
ALPHA = 0.05
CONFIRMATORY = [("P1", "P0"), ("P2", "P1"), ("P3", "P2")]
EXPLORATORY_PAIRS = [("P2", "P0"), ("P3", "P0"), ("P3", "P1")]
SUBGROUPS = ["NL_Y", "DE_Y", "urgent_Y", "standard_Y", "localonly_Y"]
TIMING_COLS = ("wall_time_s", "solver_runtime_total_s", "solver_runtime_max_s",
               "solver_runtime_mean_s")  # fmt: skip

KEY_METRICS = [
    "Y",
    "NL_Y",
    "DE_Y",
    "urgent_Y",
    "standard_Y",
    "localonly_Y",
    "wait_mean_cens",
    "wait_median_cens",
    "wait_p90_cens",
    "wait_p95_cens",
    "wait_mean_admitted",
    "share_wait_censored",
    "unadmitted_at_end",
    "unresolved_at_end",
    "non_home_admission_share",
    "non_home_admissions",
    "non_home_aftercare",
    "transfer_burden_minutes",
    "blocking_hours_per_1000",
    "occupancy_H_NL",
    "occupancy_H_DE",
    "occupancy_AC_NL",
    "occupancy_AC_DE",
    "throughput_window",
    "time_in_system_mean_completed_days",
    "cost_illustrative",
    "access_gap_NL_minus_DE",
]


# ----------------------------------------------------------------------------- data
def load_raw(path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read raw results. Returns (usable rows, excluded (scenario, rep) pairs).

    A replication with any failed policy run is excluded for *all* policies of
    that scenario so that pairing is preserved (protocol §7).
    """
    df = pd.read_csv(path, keep_default_na=False, na_values=["nan", ""], low_memory=False)
    bad = df.loc[df["status"] == "failed", ["scenario", "rep"]].drop_duplicates()
    if len(bad):
        key = df.set_index(["scenario", "rep"]).index
        drop = key.isin(pd.MultiIndex.from_frame(bad))
        df = df.loc[~drop]
    return df.reset_index(drop=True), bad


def paired(df: pd.DataFrame, scenario: str, metric: str, new: str, ref: str) -> np.ndarray:
    sub = df[df["scenario"] == scenario]
    a = sub[sub["policy"] == new].set_index("rep")[metric]
    b = sub[sub["policy"] == ref].set_index("rep")[metric]
    idx = a.index.intersection(b.index)
    if len(idx) != len(a) or len(idx) != len(b):
        raise ValueError(f"unpaired replications in {scenario} {new}-{ref}")
    return (a.loc[idx] - b.loc[idx]).to_numpy(dtype=float)


# ------------------------------------------------------------------------ intervals
def _rng(*key: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([BOOT_SEED, *key]))


def boot_means(x: np.ndarray, rng: np.random.Generator, B: int = BOOT_B) -> np.ndarray:
    idx = rng.integers(0, len(x), size=(B, len(x)))
    return x[idx].mean(axis=1)


def percentile_ci(bm: np.ndarray, level: float) -> tuple[float, float]:
    a = (1 - level) / 2
    return float(np.quantile(bm, a)), float(np.quantile(bm, 1 - a))


def bca_ci(x: np.ndarray, bm: np.ndarray, level: float) -> tuple[float, float]:
    """Bias-corrected and accelerated bootstrap interval for the mean."""
    theta = x.mean()
    prop = np.mean(bm < theta)
    if prop <= 0 or prop >= 1 or np.all(x == x[0]):
        return (float("nan"), float("nan"))
    z0 = stats.norm.ppf(prop)
    jack = (x.sum() - x) / (len(x) - 1)
    d = jack.mean() - jack
    den = 6.0 * (np.sum(d**2) ** 1.5)
    acc = np.sum(d**3) / den if den > 0 else 0.0
    out = []
    for q in ((1 - level) / 2, 1 - (1 - level) / 2):
        z = stats.norm.ppf(q)
        adj = stats.norm.cdf(z0 + (z0 + z) / (1 - acc * (z0 + z)))
        out.append(float(np.quantile(bm, adj)))
    return out[0], out[1]


def t_ci(x: np.ndarray, level: float) -> tuple[float, float]:
    n = len(x)
    se = x.std(ddof=1) / math.sqrt(n)
    h = stats.t.ppf(1 - (1 - level) / 2, n - 1) * se
    return float(x.mean() - h), float(x.mean() + h)


def t_pvalue(x: np.ndarray) -> float:
    if np.all(x == x[0]):
        return 1.0 if x[0] == 0 else 0.0
    return float(stats.ttest_1samp(x, 0.0).pvalue)


def holm(p: list[float]) -> list[float]:
    p = np.asarray(p, float)
    m = len(p)
    order = np.argsort(p, kind="stable")
    adj = np.empty(m)
    running = 0.0
    for k, i in enumerate(order):
        running = max(running, min(1.0, (m - k) * p[i]))
        adj[i] = running
    return adj.tolist()


def classify(lo: float, hi: float, delta: float = DELTA) -> str:
    """Pre-registered classification (docs/research_questions.md)."""
    if hi < -delta:
        return "relevant improvement"
    if hi < 0 and lo > -delta:
        return "detectable, below relevance"
    if lo > delta:
        return "relevant deterioration"
    if lo > -delta and hi < delta:
        return "negligible (equivalent)"
    return "inconclusive"


# ------------------------------------------------------------------ comparisons
@dataclass
class Comparison:
    scenario: str
    new: str
    ref: str
    metric: str
    n: int
    mean: float
    median: float
    sd: float
    mcse: float
    rel: float
    ci95_pct: tuple
    ci95_bca: tuple
    ci95_t: tuple
    ci_adj_pct: tuple
    ci_adj_t: tuple
    p_t: float
    family_size: int

    def row(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if not isinstance(v, tuple)}
        for k in ("ci95_pct", "ci95_bca", "ci95_t", "ci_adj_pct", "ci_adj_t"):
            d[f"{k}_lo"], d[f"{k}_hi"] = getattr(self, k)
        return d


def compare(df, scenario, metric, new, ref, family_size=1, key=(0,)) -> Comparison | None:
    x = paired(df, scenario, metric, new, ref)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 2:
        return None
    bm = boot_means(x, _rng(*key))
    adj_level = 1 - ALPHA / family_size
    base = df[(df["scenario"] == scenario) & (df["policy"] == ref)][metric].mean()
    return Comparison(
        scenario, new, ref, metric, n,
        float(x.mean()), float(np.median(x)), float(x.std(ddof=1)),
        float(x.std(ddof=1) / math.sqrt(n)),
        float(x.mean() / base) if abs(base) >= 0.01 else float("nan"),
        percentile_ci(bm, 0.95), bca_ci(x, bm, 0.95), t_ci(x, 0.95),
        percentile_ci(bm, adj_level), t_ci(x, adj_level), t_pvalue(x), family_size,
    )  # fmt: skip


def confirmatory(df: pd.DataFrame, scenarios: list[str]) -> pd.DataFrame:
    """The pre-registered family: P1-P0, P2-P1, P3-P2 on Y in every scenario."""
    pairs = [p for p in CONFIRMATORY if p[0] in set(df["policy"])]
    m = len(pairs) * len(scenarios)
    rows = []
    for i, (new, ref) in enumerate(pairs):
        for j, s in enumerate(scenarios):
            c = compare(df, s, "Y", new, ref, family_size=m, key=(1, i, j))
            rows.append(c.row())
    out = pd.DataFrame(rows)
    out["p_holm"] = holm(out["p_t"].tolist())
    out["holm_reject"] = out["p_holm"] < ALPHA
    out["classification"] = [
        classify(lo, hi) for lo, hi in zip(out["ci_adj_pct_lo"], out["ci_adj_pct_hi"], strict=True)
    ]
    out["classification_t"] = [
        classify(lo, hi) for lo, hi in zip(out["ci_adj_t_lo"], out["ci_adj_t_hi"], strict=True)
    ]
    out["analysis"] = "confirmatory"
    return out


def exploratory(df: pd.DataFrame, scenarios: list[str], metrics: list[str]) -> pd.DataFrame:
    """Unadjusted 95% intervals; labelled exploratory."""
    pols = set(df["policy"])
    pairs = [p for p in CONFIRMATORY + EXPLORATORY_PAIRS if p[0] in pols and p[1] in pols]
    rows = []
    for i, (new, ref) in enumerate(pairs):
        for j, s in enumerate(scenarios):
            for k, mtr in enumerate(metrics):
                if mtr not in df:
                    continue
                c = compare(df, s, mtr, new, ref, key=(2, i, j, k))
                if c is not None:  # metric undefined (e.g. no transfers under P0)
                    rows.append(c.row())
    out = pd.DataFrame(rows)
    out["analysis"] = "exploratory"
    return out


def summary_table(df: pd.DataFrame, metrics: list[str]) -> pd.DataFrame:
    """Mean, SD, Monte Carlo SE and 95% t-interval per scenario x policy."""
    rows = []
    for (s, p), g in df.groupby(["scenario", "policy"], sort=True):
        for mtr in metrics:
            if mtr not in g:
                continue
            x = g[mtr].to_numpy(float)
            x = x[np.isfinite(x)]
            if len(x) < 2:
                continue
            lo, hi = t_ci(x, 0.95)
            rows.append(dict(scenario=s, policy=p, metric=mtr, n=len(x), mean=x.mean(),
                             sd=x.std(ddof=1), mcse=x.std(ddof=1) / math.sqrt(len(x)),
                             ci95_lo=lo, ci95_hi=hi, median=np.median(x),
                             min=x.min(), max=x.max()))  # fmt: skip
    return pd.DataFrame(rows)


def crn_efficiency(df: pd.DataFrame, scenarios: list[str]) -> pd.DataFrame:
    """Variance of paired differences vs. the variance if runs were independent."""
    rows = []
    for new, ref in CONFIRMATORY:
        if new not in set(df["policy"]):
            continue
        for s in scenarios:
            d = paired(df, s, "Y", new, ref)
            sub = df[df["scenario"] == s]
            va = sub[sub["policy"] == new]["Y"].var(ddof=1)
            vb = sub[sub["policy"] == ref]["Y"].var(ddof=1)
            vd = d.var(ddof=1)
            rows.append(dict(scenario=s, new=new, ref=ref, var_paired=vd,
                             var_independent=va + vb,
                             variance_ratio=vd / (va + vb) if va + vb > 0 else np.nan))  # fmt: skip
    return pd.DataFrame(rows)


def contrast_of_effects(df, s1, s2, new="P1", ref="P0", metric="Y", key=(3,)) -> dict:
    """Exploratory difference-in-differences of a policy effect between two scenarios.

    Scenarios share master seed and replication index, so the effects are paired
    by replication (the exogenous streams are shared where the scenarios'
    inputs coincide).
    """
    d1 = paired(df, s1, metric, new, ref)
    d2 = paired(df, s2, metric, new, ref)
    x = d1 - d2
    bm = boot_means(x, _rng(*key))
    lo, hi = percentile_ci(bm, 0.95)
    return dict(contrast=f"[{new}-{ref}]({s1}) - [{new}-{ref}]({s2})", metric=metric,
                mean=float(x.mean()), mcse=float(x.std(ddof=1) / math.sqrt(len(x))),
                ci95_lo=lo, ci95_hi=hi, analysis="exploratory")  # fmt: skip


def concealment(expl: pd.DataFrame, delta: float = DELTA) -> pd.DataFrame:
    """RQ6 indicator: aggregate Y improves (95% CI below 0) while a subgroup's
    95% CI lies wholly above +delta/2."""
    rows = []
    agg = expl[expl["metric"] == "Y"]
    for _, a in agg.iterrows():
        sub = expl[(expl["scenario"] == a["scenario"]) & (expl["new"] == a["new"])
                   & (expl["ref"] == a["ref"]) & expl["metric"].isin(SUBGROUPS)]  # fmt: skip
        for _, g in sub.iterrows():
            flag = bool(a["ci95_pct_hi"] < 0 and g["ci95_pct_lo"] > delta / 2)
            rows.append(dict(scenario=a["scenario"], new=a["new"], ref=a["ref"],
                             subgroup=g["metric"], aggregate_mean=a["mean"],
                             subgroup_mean=g["mean"], subgroup_ci_lo=g["ci95_pct_lo"],
                             subgroup_ci_hi=g["ci95_pct_hi"], concealment=flag))  # fmt: skip
    return pd.DataFrame(rows)


def replications_needed(sd: float, target_halfwidth: float, level: float = 0.95) -> int:
    z = stats.norm.ppf(1 - (1 - level) / 2)
    return int(math.ceil((z * sd / target_halfwidth) ** 2))


def mser(y: np.ndarray, batch: int = 5) -> int:
    """MSER-b truncation point (in observations) for a single output series."""
    n = len(y) // batch
    z = y[: n * batch].reshape(n, batch).mean(axis=1)
    best, best_d = np.inf, 0
    for d in range(n // 2):
        w = z[d:]
        s = w.var() / len(w)
        if s < best:
            best, best_d = s, d
    return best_d * batch
