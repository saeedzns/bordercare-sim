"""Run BorderCare-Sim experiment grids.

Stages
------
development  master seed 20261218, writes to results/dev/<tag>/ (git-ignored)
evaluation   master seed 90000001, writes to results/frozen/ ; only allowed when the
             protocol is frozen (results/frozen/FREEZE.json) and every frozen input
             file is unchanged; refuses to overwrite existing evaluation results
sensitivity  master seed 31000001, variants from configs/sensitivity.yaml,
             writes to results/sensitivity/<variant>/ (exploratory)

Examples
--------
python scripts/run_experiments.py --stage development --tag dev_full --reps 0-29
python scripts/run_experiments.py --stage evaluation
python scripts/run_experiments.py --stage sensitivity --variant theta_2h
"""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from freeze_tools import verify_freeze_inputs  # noqa: E402

from bordercare.experiments import Task, run_grid  # noqa: E402
from bordercare.scenarios import load_scenarios, load_yaml  # noqa: E402
from bordercare.seeds import (  # noqa: E402
    DEV_MASTER_SEED,
    EVAL_MASTER_SEED,
    N_EVAL_REPS,
    SENSITIVITY_MASTER_SEED,
    check_seed,
)

POLICIES = ["P0", "P1", "P2", "P3"]


def parse_reps(s: str) -> list[int]:
    out: list[int] = []
    for part in s.split(","):
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def environment_info() -> dict:
    import numpy
    import pandas
    import scipy
    import simpy

    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        dirty = bool(
            subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()
        )
    except Exception:  # noqa: BLE001
        commit, dirty = "unknown", None
    return {
        "python": platform.python_version(),
        "platform": platform.platform(terse=True),
        "processor_count": __import__("os").cpu_count(),
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
        "simpy": simpy.__version__,
        "pandas": pandas.__version__,
        "git_commit": commit,
        "git_dirty": dirty,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--stage", required=True, choices=["development", "evaluation", "sensitivity"])
    ap.add_argument("--scenarios", default="all")
    ap.add_argument("--policies", default=",".join(POLICIES))
    ap.add_argument("--reps", default=None, help="e.g. 0-29 (default: stage default)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--tag", default="dev", help="development output sub-directory")
    ap.add_argument("--variant", default=None, help="sensitivity variant name")
    ap.add_argument("--keep-daily", action="store_true")
    a = ap.parse_args()

    scenarios = list(load_scenarios()) if a.scenarios == "all" else a.scenarios.split(",")
    policies = a.policies.split(",")
    extra, pol_over, theta = {}, {}, 4.0

    if a.stage == "development":
        seed, out = DEV_MASTER_SEED, ROOT / "results" / "dev" / a.tag
        reps = parse_reps(a.reps or "0-29")
        label = a.tag
    elif a.stage == "evaluation":
        seed, out = EVAL_MASTER_SEED, ROOT / "results" / "frozen"
        reps = parse_reps(a.reps or f"0-{N_EVAL_REPS - 1}")
        if a.scenarios != "all" or a.policies != ",".join(POLICIES) or a.reps:
            sys.exit("evaluation runs the full frozen grid only")
        problems = verify_freeze_inputs()
        if problems:
            sys.exit("refusing evaluation: frozen inputs changed:\n  " + "\n  ".join(problems))
        if (out / "raw_results.csv").exists():
            sys.exit("refusing evaluation: results/frozen/raw_results.csv exists (never replaced)")
        label = "evaluation"
    else:
        if not a.variant:
            sys.exit("--variant is required for the sensitivity stage")
        variants = load_yaml(ROOT / "configs" / "sensitivity.yaml")
        v = variants[a.variant]
        seed = SENSITIVITY_MASTER_SEED
        out = ROOT / "results" / "sensitivity" / a.variant
        reps = parse_reps(a.reps or str(v.get("reps", "0-29")))
        extra = v.get("overrides", {})
        pol_over = v.get("policy_overrides", {})
        theta = float(v.get("theta_h", 4.0))
        policies = v.get("policies", policies)
        scenarios = v.get("scenarios", scenarios)
        label = a.variant

    check_seed(seed, a.stage, out)
    out.mkdir(parents=True, exist_ok=True)
    tasks = [
        Task(s, r, seed, policies, extra, pol_over, theta, a.keep_daily, label)
        for s in scenarios
        for r in reps
    ]
    meta = {
        "stage": a.stage,
        "label": label,
        "master_seed": seed,
        "scenarios": scenarios,
        "policies": policies,
        "replications": [min(reps), max(reps), len(reps)],
        "extra_overrides": extra,
        "policy_overrides": pol_over,
        "theta_h": theta,
        "workers": a.workers,
        "environment": environment_info(),
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    t0 = time.perf_counter()
    rows = run_grid(
        tasks,
        out / "raw_results.csv",
        a.workers,
        log_path=out / "run_log.txt",
        daily_dir=(out / "daily") if a.keep_daily else None,
    )
    meta["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    meta["wall_clock_s"] = round(time.perf_counter() - t0, 1)
    meta["n_rows"] = len(rows)
    meta["n_failed"] = sum(r["status"] == "failed" for r in rows)
    meta["n_retried"] = sum(r["status"] == "ok_after_retry" for r in rows)
    (out / "run_metadata.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: meta[k] for k in ("n_rows", "n_failed", "wall_clock_s")}))


if __name__ == "__main__":
    main()
