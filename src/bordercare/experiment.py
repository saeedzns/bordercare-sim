"""Experiment execution: scenario x replication x policy grids.

Each worker task is one (scenario, replication): the exogenous patient table is
generated once and shared by all policies (common random numbers). Failed runs
are retried once from the same seed; persistent failures are recorded and the
whole replication is flagged so that pairing can be preserved in the analysis.
"""

from __future__ import annotations

import csv
import json
import multiprocessing as mp
import os
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .demand import generate_patients
from .metrics import compute_metrics
from .policies import load_policies, make_policy
from .scenarios import ModelConfig, scenario_config
from .simulation import simulate

META_COLS = [
    "scenario",
    "policy",
    "rep",
    "master_seed",
    "config_hash",
    "table_fingerprint",
    "n_patients",
    "status",
]


@dataclass
class Task:
    scenario: str
    rep: int
    master_seed: int
    policies: list[str]
    extra_overrides: dict = field(default_factory=dict)
    policy_overrides: dict = field(default_factory=dict)  # name -> spec patch
    theta_h: float = 4.0
    keep_daily: bool = False
    label: str = ""  # variant label for sensitivity runs


def _policy_specs(task: Task) -> dict:
    from .scenarios import deep_merge

    specs = load_policies()
    return {n: deep_merge(specs[n], task.policy_overrides.get(n, {})) for n in task.policies}


def run_task(task: Task) -> tuple[list[dict], dict]:
    """Run all policies of one task. Returns (metric rows, daily trajectories)."""
    cfg: ModelConfig = scenario_config(task.scenario, extra_overrides=task.extra_overrides)
    table = generate_patients(cfg, task.master_seed, task.rep)
    fp = table.fingerprint()
    specs = _policy_specs(task)
    rows, daily = [], {}
    for name in task.policies:
        meta = {
            "scenario": task.scenario,
            "policy": name,
            "rep": task.rep,
            "master_seed": task.master_seed,
            "config_hash": cfg.config_hash(),
            "table_fingerprint": fp,
            "n_patients": len(table.t_arr),
            "label": task.label,
        }
        err = None
        for attempt in range(2):
            try:
                res = simulate(cfg, table, make_policy(name, specs[name]))
                m = compute_metrics(res, table, theta_h=task.theta_h)
                if attempt == 1:
                    meta["status"] = "ok_after_retry"
                else:
                    meta["status"] = "ok"
                rows.append({**meta, **m})
                if task.keep_daily:
                    daily[name] = res.daily
                err = None
                break
            except Exception:  # noqa: BLE001 - recorded, never silently dropped
                err = traceback.format_exc()
        if err is not None:
            rows.append({**meta, "status": "failed", "error": err})
    if table.fingerprint() != fp:  # the shared table must be unmodified
        raise RuntimeError("patient table was modified during simulation")
    return rows, daily


def _worker(task: Task):
    t0 = time.perf_counter()
    rows, daily = run_task(task)
    return task, rows, daily, time.perf_counter() - t0


def run_grid(
    tasks: list[Task],
    out_csv: Path,
    n_workers: int | None = None,
    log_path: Path | None = None,
    daily_dir: Path | None = None,
    progress: bool = True,
) -> list[dict]:
    """Execute tasks in parallel and write one CSV row per (scenario, policy, rep)."""
    n_workers = n_workers or max(1, (os.cpu_count() or 1))
    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    all_rows: list[dict] = []
    t_start = time.perf_counter()
    log = open(log_path, "a") if log_path else None  # noqa: SIM115
    try:
        ctx = mp.get_context("fork") if hasattr(os, "fork") else mp.get_context()
        with ctx.Pool(n_workers, maxtasksperchild=50) as pool:
            for i, (task, rows, daily, dt) in enumerate(
                pool.imap_unordered(_worker, tasks, chunksize=1), start=1
            ):
                all_rows.extend(rows)
                if daily_dir is not None and daily:
                    daily_dir.mkdir(parents=True, exist_ok=True)
                    np.savez_compressed(
                        daily_dir / f"{task.label or 'base'}_{task.scenario}_r{task.rep:03d}.npz",
                        **{f"{p}__{k}": v for p, d in daily.items() for k, v in d.items()},
                    )
                failed = [r for r in rows if r["status"] == "failed"]
                msg = (
                    f"[{i}/{len(tasks)}] {task.label} {task.scenario} rep {task.rep}: "
                    f"{dt:.1f}s, failed={len(failed)}, elapsed={time.perf_counter() - t_start:.0f}s"
                )
                if log:
                    log.write(msg + "\n")
                    for r in failed:
                        log.write(r["error"] + "\n")
                    log.flush()
                if progress and (i % max(1, len(tasks) // 50) == 0 or failed):
                    print(msg, flush=True)
    finally:
        if log:
            log.close()
    write_rows(all_rows, out_csv)
    return all_rows


def sort_key(r: dict):
    return (r.get("label", ""), r["scenario"], r["rep"], r["policy"])


def write_rows(rows: list[dict], path: Path) -> None:
    rows = sorted(rows, key=sort_key)
    cols: list[str] = []
    for c in META_COLS + ["label"]:
        if c not in cols:
            cols.append(c)
    for r in rows:
        for k in r:
            if k not in cols and k != "error":
                cols.append(k)
    if any("error" in r for r in rows):
        cols.append("error")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: _fmt(r.get(k, "")) for k in cols})


def _fmt(v):
    if isinstance(v, float):
        if np.isnan(v):
            return "nan"
        return repr(v)  # full precision, platform independent
    if isinstance(v, (dict, list, tuple)):
        return json.dumps(v, sort_keys=True)
    return v
