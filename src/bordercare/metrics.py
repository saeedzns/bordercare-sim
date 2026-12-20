"""Replication-level outcome metrics (docs/experiment_protocol.md §5).

Denominators are explicit in every metric name/docstring. Whole-cohort
statistics include patients who were never admitted; their waiting time is
right-censored at the end of the run (a lower bound). Completed-patient
statistics are reported separately with the censored share.
"""

from __future__ import annotations

import numpy as np

from .demand import PatientTable
from .entities import State
from .scenarios import REGIONS
from .simulation import SimResult

#: Illustrative cost weights (illustrative cost units; NOT monetary values).
COST_WEIGHTS = {
    "hospital_bed_day": 1.0,
    "aftercare_place_day": 0.4,
    "non_home_allocation": 0.5,
    "transfer_hour": 0.1,
}


def _safe_mean(x: np.ndarray) -> float:
    return float(np.mean(x)) if x.size else float("nan")


def _subset_metrics(prefix: str, m: np.ndarray, d: dict, theta: float) -> dict:
    """Metrics for the cohort subset given by boolean mask ``m``."""
    out: dict[str, float] = {}
    n = int(m.sum())
    out[f"{prefix}n_cohort"] = n
    if n == 0:
        for k in ("Y", "wait_mean_cens", "wait_p90_cens", "wait_mean_admitted"):
            out[f"{prefix}{k}"] = float("nan")
        return out
    w_cens = d["w_cens"][m]
    admitted = d["admitted"][m]
    out[f"{prefix}Y"] = float(np.mean(d["delayed"][m]))
    out[f"{prefix}wait_mean_cens"] = float(np.mean(w_cens))
    out[f"{prefix}wait_median_cens"] = float(np.median(w_cens))
    out[f"{prefix}wait_p90_cens"] = float(np.quantile(w_cens, 0.90))
    out[f"{prefix}wait_p95_cens"] = float(np.quantile(w_cens, 0.95))
    out[f"{prefix}wait_mean_admitted"] = _safe_mean(w_cens[admitted])
    out[f"{prefix}share_wait_censored"] = float(np.mean(~admitted))
    out[f"{prefix}non_home_admission_share"] = (
        float(np.mean(d["non_home_adm"][m & d["admitted"]])) if (m & d["admitted"]).any() else 0.0
    )
    return out


SECONDARY_THETAS = (2.0, 8.0)


def compute_metrics(res: SimResult, table: PatientTable, theta_h: float = 4.0) -> dict:
    """All replication-level metrics for one run, as a flat dict."""
    cfg = res.cfg
    a, b = cfg.cohort_window
    T = cfg.horizon_h
    t_arr = table.t_arr
    cohort = (t_arr >= a) & (t_arr < b)
    in_bed = ~np.isnan(res.t_bed)
    w = np.where(in_bed, res.t_bed - t_arr, T - t_arr)  # censored at T when not in bed
    delayed = np.where(in_bed, res.t_bed - t_arr > theta_h, (T - t_arr) > theta_h)
    fname = res.facility_names
    fac_region = np.array([cfg.facility(n).region for n in fname])
    home_reg = np.array(REGIONS)[table.region]
    hosp_assigned = res.hosp >= 0
    non_home_adm = np.zeros(len(table), bool)
    non_home_adm[hosp_assigned] = fac_region[res.hosp[hosp_assigned]] != home_reg[hosp_assigned]
    ac_assigned = res.ac >= 0
    non_home_ac = np.zeros(len(table), bool)
    non_home_ac[ac_assigned] = fac_region[res.ac[ac_assigned]] != home_reg[ac_assigned]
    d = {"w_cens": w, "admitted": in_bed, "delayed": delayed, "non_home_adm": non_home_adm}

    out: dict[str, float] = {}
    out.update(_subset_metrics("", cohort, d, theta_h))
    for th in SECONDARY_THETAS:  # exploratory threshold sensitivity (protocol §9)
        dl = np.where(in_bed, res.t_bed - t_arr > th, (T - t_arr) > th)
        out[f"Y_theta{th:g}"] = float(dl[cohort].mean()) if cohort.any() else float("nan")
    for r_id, r in enumerate(REGIONS):
        out.update(_subset_metrics(f"{r}_", cohort & (table.region == r_id), d, theta_h))
    out.update(_subset_metrics("urgent_", cohort & table.urgent, d, theta_h))
    out.update(_subset_metrics("standard_", cohort & ~table.urgent, d, theta_h))
    out.update(_subset_metrics("localonly_", cohort & ~table.elig_h, d, theta_h))
    out["access_gap_NL_minus_DE"] = out["NL_Y"] - out["DE_Y"]

    st = res.state
    out["unadmitted_at_end"] = int(
        np.sum(cohort & np.isin(st, (State.WAITING, State.IN_TRANSIT_TO_HOSP)))
    )
    out["unresolved_at_end"] = int(np.sum(cohort & (st != State.DISCHARGED)))

    # transfers (cohort)
    nh = cohort & non_home_adm
    out["non_home_admissions"] = int(nh.sum())
    out["transfer_burden_minutes"] = _safe_mean(res.hosp_delay_h[nh] * 60.0)
    ac_c = cohort & ac_assigned
    out["aftercare_placements"] = int(ac_c.sum())
    out["non_home_aftercare"] = int(np.sum(cohort & non_home_ac))
    out["non_home_aftercare_share"] = (
        float(np.mean(non_home_ac[ac_c])) if ac_c.any() else float("nan")
    )
    for r_id, r in enumerate(REGIONS):
        mr = cohort & (table.region == r_id)
        out[f"{r}_non_home_admissions"] = int(np.sum(mr & non_home_adm))
        out[f"{r}_travel_minutes_total"] = float(
            np.nansum(res.hosp_delay_h[mr & non_home_adm]) * 60.0
        )

    # bed-blocking (cohort, censored at T) and facility-level window measures
    ready = cohort & ~np.isnan(res.t_ready) & table.needs_ac
    leave = np.where(np.isnan(res.t_leave_hosp), T, res.t_leave_hosp)
    blk = np.where(ready, leave - np.nan_to_num(res.t_ready), 0.0)
    n_c = max(int(cohort.sum()), 1)
    out["blocking_hours_cohort"] = float(blk.sum())
    out["blocking_hours_per_1000"] = float(blk.sum() / n_c * 1000.0)
    out["blocking_censored"] = int(np.sum(ready & np.isnan(res.t_leave_hosp)))
    obs_h = b - a
    for n in fname:
        cap = res.capacity_integral[n]
        out[f"occupancy_{n}"] = res.occupied_integral[n] / cap if cap > 0 else float("nan")
    for h, v in res.blocking_integral.items():
        out[f"blocking_bed_hours_window_{h}"] = float(v)
        cap = res.capacity_integral[h]
        out[f"blocking_share_{h}"] = float(v / cap) if cap > 0 else float("nan")
    for r, v in res.waiting_integral.items():
        out[f"mean_queue_{r}"] = float(v / obs_h)
    fd = res.final_discharges
    out["throughput_window"] = int(np.sum((fd >= a) & (fd < b)))

    # time in system (completed cohort patients only)
    done = cohort & ~np.isnan(res.t_final)
    out["time_in_system_mean_completed_days"] = _safe_mean((res.t_final - t_arr)[done] / 24.0)
    out["share_completed"] = float(done.sum() / n_c)

    # illustrative cost (illustrative units; see COST_WEIGHTS)
    hosp_bed_days = sum(res.occupied_integral[n] for n in fname if n.startswith("H_")) / 24.0
    ac_days = sum(res.occupied_integral[n] for n in fname if n.startswith("AC_")) / 24.0
    n_nonhome = out["non_home_admissions"] + out["non_home_aftercare"]
    transfer_h = float(np.nansum(res.hosp_delay_h[cohort]) + np.nansum(res.ac_delay_h[cohort]))
    out["cost_illustrative"] = (
        COST_WEIGHTS["hospital_bed_day"] * hosp_bed_days
        + COST_WEIGHTS["aftercare_place_day"] * ac_days
        + COST_WEIGHTS["non_home_allocation"] * n_nonhome
        + COST_WEIGHTS["transfer_hour"] * transfer_h
    )
    out["transfer_cost_illustrative"] = (
        COST_WEIGHTS["non_home_allocation"] * n_nonhome + COST_WEIGHTS["transfer_hour"] * transfer_h
    )

    # diagnostics
    out["n_epochs"] = res.n_epochs
    out["wall_time_s"] = res.wall_time_s
    for k, v in (res.policy_diag or {}).items():
        out[f"solver_{k}"] = v
    return out
