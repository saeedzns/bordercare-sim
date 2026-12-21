"""Tests of the statistical analysis code (analysis.py)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from bordercare import analysis as an


def test_holm_known_values():
    p = [0.01, 0.04, 0.03, 0.005]
    # sorted: 0.005*4=0.02, 0.01*3=0.03, 0.03*2=0.06, 0.04*1=0.04 -> monotone 0.06
    assert an.holm(p) == pytest.approx([0.03, 0.06, 0.06, 0.02])


@pytest.mark.parametrize(
    "lo,hi,label",
    [
        (-0.05, -0.03, "relevant improvement"),
        (-0.015, -0.002, "detectable, below relevance"),
        (-0.01, 0.01, "negligible (equivalent)"),
        (0.03, 0.05, "relevant deterioration"),
        (-0.03, -0.01, "inconclusive"),
        (-0.01, 0.03, "inconclusive"),
    ],
)
def test_classification(lo, hi, label):
    assert an.classify(lo, hi, 0.02) == label


def test_intervals_agree_for_normal_data():
    x = np.random.default_rng(1).normal(0.5, 1.0, 400)
    bm = an.boot_means(x, an._rng(9))
    p = an.percentile_ci(bm, 0.95)
    b = an.bca_ci(x, bm, 0.95)
    t = an.t_ci(x, 0.95)
    for ci in (p, b):
        assert ci[0] == pytest.approx(t[0], abs=0.02) and ci[1] == pytest.approx(t[1], abs=0.02)


def test_bootstrap_coverage_is_nominal():
    rng = np.random.default_rng(2)
    hits = 0
    for k in range(200):
        x = rng.exponential(1.0, 60)
        lo, hi = an.percentile_ci(an.boot_means(x, an._rng(k), B=2000), 0.95)
        hits += lo <= 1.0 <= hi
    assert 0.88 <= hits / 200 <= 0.99


def _toy_frame():
    rows = []
    rng = np.random.default_rng(3)
    for s in ["S01", "S02"]:
        for r in range(50):
            base = rng.uniform(0.1, 0.3)
            for p, shift in [("P0", 0.0), ("P1", -0.05), ("P2", -0.05), ("P3", -0.049)]:
                rows.append(dict(scenario=s, rep=r, policy=p, status="ok",
                                 Y=base + shift + rng.normal(0, 0.002)))  # fmt: skip
    return pd.DataFrame(rows)


def test_confirmatory_family_and_pairing():
    df = _toy_frame()
    c = an.confirmatory(df, ["S01", "S02"])
    assert len(c) == 6 and (c["family_size"] == 6).all()
    p10 = c[(c["new"] == "P1")]
    assert (p10["classification"] == "relevant improvement").all()
    assert (c[c["new"] == "P2"]["classification"] == "negligible (equivalent)").all()
    # Bonferroni interval is wider than the unadjusted one
    assert (c["ci_adj_pct_hi"] - c["ci_adj_pct_lo"] > c["ci95_pct_hi"] - c["ci95_pct_lo"]).all()
    eff = an.crn_efficiency(df, ["S01"])
    assert (eff["variance_ratio"] < 0.05).all()  # strong positive correlation


def test_unpaired_replications_are_rejected():
    df = _toy_frame()
    df = df.drop(df[(df["policy"] == "P1") & (df["rep"] == 3)].index)
    with pytest.raises(ValueError):
        an.paired(df, "S01", "Y", "P1", "P0")


def test_failed_replications_excluded_for_all_policies(tmp_path):
    df = _toy_frame()
    df.loc[(df["scenario"] == "S01") & (df["rep"] == 7) & (df["policy"] == "P2"), "status"] = (
        "failed"
    )
    f = tmp_path / "raw.csv"
    df.to_csv(f, index=False)
    ok, bad = an.load_raw(f)
    assert len(bad) == 1
    assert not ((ok["scenario"] == "S01") & (ok["rep"] == 7)).any()
    assert ((ok["scenario"] == "S02") & (ok["rep"] == 7)).sum() == 4


def test_mser_detects_initial_transient():
    y = np.concatenate([np.linspace(0, 10, 50), 10 + np.random.default_rng(0).normal(0, 1, 300)])
    assert 30 <= an.mser(y) <= 80


def test_seed_policy():
    from bordercare.seeds import EVAL_MASTER_SEED, SeedPolicyError, check_seed

    with pytest.raises(SeedPolicyError):
        check_seed(EVAL_MASTER_SEED, "development")
    with pytest.raises(SeedPolicyError):
        check_seed(EVAL_MASTER_SEED, "exploratory")
    with pytest.raises(SeedPolicyError):
        check_seed(123, "evaluation")
    with pytest.raises(SeedPolicyError):
        check_seed(EVAL_MASTER_SEED, "reproduction", out_dir="results/frozen/x")
    check_seed(EVAL_MASTER_SEED, "evaluation")
    check_seed(5, "exploratory")


def test_analysis_seed_keys_are_deterministic():
    """Correction C1: Python's built-in hash() of str is randomised per process,
    so it must never feed a random seed. No project code may call it."""
    import ast
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    offenders = []
    for d in ("src", "scripts", "dashboard"):
        for f in (root / d).rglob("*.py"):
            for node in ast.walk(ast.parse(f.read_text())):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id == "hash"):  # fmt: skip
                    offenders.append(f"{f.relative_to(root)}:{node.lineno}")
    assert offenders == []
