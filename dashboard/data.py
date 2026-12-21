"""Data access and consistency checks for the dashboard.

The dashboard only *reads* archived artifacts. Every number it shows comes from
`raw_results.csv` and the analysis tables produced by `scripts/analyse_results.py`,
or from a live exploratory simulation run in the laboratory page.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def results_dir() -> Path:
    """Frozen evaluation results by default; BORDERCARE_RESULTS overrides (development)."""
    p = Path(os.environ.get("BORDERCARE_RESULTS", ROOT / "results" / "frozen"))
    return p if p.is_absolute() else (ROOT / p)


def is_frozen(d: Path) -> bool:
    return d.resolve() == (ROOT / "results" / "frozen").resolve()


def _read(p: Path) -> pd.DataFrame:
    return pd.read_csv(p, keep_default_na=False, na_values=["nan", ""], low_memory=False)


def analysis_dir(d: Path) -> Path:
    """Latest analysis version: a documented correction (CORRECTIONS.json) names it."""
    c = d / "CORRECTIONS.json"
    recs = json.loads(c.read_text()) if c.exists() else []
    return d / (recs[-1]["analysis_dir"] if recs else "analysis")


def corrections(d: Path | None = None) -> list[dict]:
    c = (d or results_dir()) / "CORRECTIONS.json"
    return json.loads(c.read_text()) if c.exists() else []


def load(d: Path | None = None) -> dict[str, pd.DataFrame]:
    d = d or results_dir()
    out = {"raw": _read(d / "raw_results.csv")}
    for f in sorted(analysis_dir(d).glob("*.csv")):
        try:
            out[f.stem] = _read(f)
        except pd.errors.EmptyDataError:
            out[f.stem] = pd.DataFrame()
    return out


def load_sensitivity() -> dict[str, dict[str, pd.DataFrame]]:
    base = ROOT / "results" / "sensitivity"
    out = {}
    if base.exists():
        for v in sorted(p for p in base.iterdir() if (p / "raw_results.csv").exists()):
            out[v.name] = load(v)
    return out


def _close(a: float, b: float, rtol: float) -> bool:
    return abs(a - b) <= rtol * max(1.0, abs(a), abs(b))


def consistency_problems(data: dict[str, pd.DataFrame], rtol: float = 1e-9) -> list[str]:
    """Recompute key dashboard numbers from the raw rows and compare with the tables."""
    raw = data["raw"]
    raw = raw[raw["status"] != "failed"]
    probs: list[str] = []
    summ = data.get("summary_by_scenario_policy")
    if summ is not None and len(summ):
        for _, r in summ[summ.metric.isin(["Y", "wait_mean_cens", "NL_Y", "DE_Y"])].iterrows():
            x = raw[(raw.scenario == r.scenario) & (raw.policy == r.policy)][r.metric]
            if not _close(x.mean(), r["mean"], rtol) or len(x) != r["n"]:
                probs.append(f"summary {r.scenario}/{r.policy}/{r.metric}: table {r['mean']} "
                             f"vs raw {x.mean()}")  # fmt: skip
    conf = data.get("confirmatory_Y")
    if conf is not None and len(conf):
        for _, r in conf.iterrows():
            sub = raw[raw.scenario == r.scenario]
            a = sub[sub.policy == r.new].set_index("rep")["Y"]
            b = sub[sub.policy == r.ref].set_index("rep")["Y"]
            d = (a - b.loc[a.index]).mean()
            if not _close(d, r["mean"], rtol):
                probs.append(f"confirmatory {r.new}-{r.ref} {r.scenario}: {r['mean']} vs {d}")
    return probs


def mean_ci(raw: pd.DataFrame, metric: str) -> pd.DataFrame:
    """Mean and 95% t-interval per scenario x policy (computed from raw rows)."""
    from scipy import stats

    rows = []
    for (s, p), g in raw.groupby(["scenario", "policy"]):
        x = g[metric].to_numpy(float)
        x = x[np.isfinite(x)]
        if len(x) < 2:
            continue
        h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
        rows.append(dict(scenario=s, policy=p, mean=x.mean(), lo=x.mean() - h,
                         hi=x.mean() + h, n=len(x)))  # fmt: skip
    return pd.DataFrame(rows)
