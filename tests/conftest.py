"""Shared test helpers: hand-built patient tables and small configurations."""

from __future__ import annotations

import numpy as np
import pytest

from bordercare.demand import PatientTable
from bordercare.scenarios import custom_config


def make_table(rows: list[dict], n_days: int = 10) -> PatientTable:
    """Build a PatientTable from explicit rows (times in hours).

    Defaults: standard, not eligible, no aftercare, LOS 24 h, travel multipliers 1,
    admin delays 0.
    """
    defaults = dict(
        region=0,
        t_arr=0.0,
        urgent=False,
        elig_h=False,
        needs_ac=False,
        elig_ac=False,
        los_h=24.0,
        los_ac=24.0,
        v_hosp_cross=1.0,
        v_ac_same=1.0,
        v_ac_cross=1.0,
        admin_h=0.0,
        admin_ac=0.0,
    )
    full = [{**defaults, **r} for r in rows]
    full.sort(key=lambda r: (r["t_arr"], r["region"]))
    cols = {}
    for k, v in defaults.items():
        dtype = np.int8 if k == "region" else (bool if isinstance(v, bool) else float)
        cols[k] = np.array([r[k] for r in full], dtype=dtype)
    return PatientTable(**cols, daily_multiplier=np.ones((n_days, 2)))


def small_config(**over) -> object:
    """A tiny deterministic network (2 beds per hospital, 1 aftercare place each)."""
    base = {
        "run": {"warmup_days": 0, "observation_days": 5, "followup_days": 0},
        "decision": {"epoch_hours": 1.0},
        "network": {
            "hospitals": {
                "H_NL": {"region": "NL", "capacity": 2},
                "H_DE": {"region": "DE", "capacity": 2},
            },
            "aftercare": {
                "AC_NL": {"region": "NL", "capacity": 1},
                "AC_DE": {"region": "DE", "capacity": 1},
            },
        },
        "transfers": {
            "hospital_cross_border_minutes": 90,
            "aftercare_same_country_minutes": 30,
            "aftercare_cross_country_minutes": 90,
            "travel_cv": 0.0,
            "admin_delay_mean_hours": 0.0,
        },
    }
    from bordercare.scenarios import deep_merge

    return custom_config(deep_merge(base, over))


@pytest.fixture
def baseline_short():
    """Baseline parameters with a shortened horizon for fast integration tests."""
    return custom_config({"run": {"warmup_days": 5, "observation_days": 15, "followup_days": 5}})
