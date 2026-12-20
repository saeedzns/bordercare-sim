"""Dashboard smoke tests and consistency checks against the archived results."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "dashboard" / "app.py")
FROZEN = ROOT / "results" / "frozen"
sys.path.insert(0, str(ROOT / "dashboard"))

streamlit_testing = pytest.importorskip("streamlit.testing.v1")
AppTest = streamlit_testing.AppTest

have_frozen = (FROZEN / "raw_results.csv").exists()


def _results_dir() -> Path:
    return Path(os.environ.get("BORDERCARE_RESULTS", FROZEN))


@pytest.mark.skipif(not (_results_dir() / "raw_results.csv").exists(), reason="no results")
def test_dashboard_numbers_match_raw_results():
    import data as D

    probs = D.consistency_problems(D.load(_results_dir()))
    assert probs == []


@pytest.mark.parametrize("page", range(7))
def test_pages_render_without_exceptions(page):
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[page]).run()
    assert not at.exception, at.exception


def test_lab_refuses_evaluation_seed():
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[6]).run()
    at.number_input[0].set_value(90000001).run()
    at.button[0].click().run()
    assert any("reserved for the frozen evaluation" in e.value for e in at.error)
    assert not at.dataframe  # nothing was simulated


@pytest.mark.slow
def test_lab_runs_single_exploratory_replication():
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[6]).run()
    at.select_slider[0].set_value(15).run()
    at.button[0].click().run()
    assert not at.exception
    assert len(at.dataframe) == 1
    df = at.dataframe[0].value
    assert set(df["policy"]) == {"P0", "P1"}
    assert not any("CI" in c for c in df.columns)  # no intervals for single runs
