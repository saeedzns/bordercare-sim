"""Reproduce archived evaluation results.

--quick  (default) re-runs a sample of frozen (scenario, replication) tasks with the
         evaluation seed into a scratch directory and compares every non-timing
         metric with results/frozen/raw_results.csv (exact equality of the
         full-precision values).
--analysis re-runs the statistical analysis from the archived raw results into a
         scratch directory and compares all tables with the archived ones.
--full   re-runs the entire evaluation grid (several hours) and compares.

Nothing is ever written into results/frozen/ by this script.
"""

from __future__ import annotations

import argparse
import filecmp
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "results" / "frozen"
sys.path.insert(0, str(ROOT / "scripts"))
TIMING = ("wall_time_s", "solver_runtime_total_s", "solver_runtime_max_s", "solver_runtime_mean_s")


def compare_rows(new: pd.DataFrame, ref: pd.DataFrame) -> list[str]:
    key = ["scenario", "policy", "rep"]
    ref = ref.set_index(key)
    new = new.set_index(key)
    problems = []
    cols = [c for c in new.columns if c not in TIMING and c in ref.columns and c != "label"]
    for idx, r in new.iterrows():
        if idx not in ref.index:
            problems.append(f"{idx}: not in archive")
            continue
        a = ref.loc[idx]
        for c in cols:
            x, y = r[c], a[c]
            if isinstance(x, float) and isinstance(y, float) and np.isnan(x) and np.isnan(y):
                continue
            if x != y:
                problems.append(f"{idx} {c}: reproduced {x!r} != archived {y!r}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--quick", action="store_true")
    g.add_argument("--analysis", action="store_true")
    g.add_argument("--full", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()

    from bordercare.experiments import Task, run_grid
    from bordercare.seeds import EVAL_MASTER_SEED, N_EVAL_REPS, check_seed

    ref = pd.read_csv(FROZEN / "raw_results.csv", keep_default_na=False, na_values=["nan"],
                      low_memory=False)  # fmt: skip
    tmp = Path(tempfile.mkdtemp(prefix="bordercare_repro_"))
    if a.analysis:
        cmd = [sys.executable, str(ROOT / "scripts" / "analyse_results.py"), "--in", str(FROZEN),
               "--out", str(tmp / "analysis"), "--figures", str(tmp / "figures")]  # fmt: skip
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
        from freeze_tools import current_analysis_dir

        cur = current_analysis_dir()
        bad = []
        for f in sorted(cur.glob("*.csv")):
            if not filecmp.cmp(f, tmp / "analysis" / f.name, shallow=False):
                bad.append(f.name)
        for f in sorted((ROOT / "figures").glob("*.png")):
            if not filecmp.cmp(f, tmp / "figures" / f.name, shallow=False):
                bad.append("figures/" + f.name)
        print(f"compared with {cur.relative_to(ROOT)} and figures/")
        print("analysis tables and figures identical" if not bad else f"DIFFERENT: {bad}")
        return 1 if bad else 0

    check_seed(EVAL_MASTER_SEED, "reproduction", tmp)
    if a.full:
        sel = sorted({(s, r) for s, r in zip(ref.scenario, ref.rep, strict=True)})
    else:  # one replication per scenario, spread over the replication range
        scen = sorted(ref.scenario.unique())
        sel = [(s, (17 * i + 3) % N_EVAL_REPS) for i, s in enumerate(scen)]
    tasks = [Task(s, int(r), EVAL_MASTER_SEED, ["P0", "P1", "P2", "P3"]) for s, r in sel]
    print(f"re-running {len(tasks)} task(s) into {tmp}")
    run_grid(tasks, tmp / "raw_results.csv", a.workers, progress=False)
    new = pd.read_csv(tmp / "raw_results.csv", keep_default_na=False, na_values=["nan"],
                      low_memory=False)  # fmt: skip
    problems = compare_rows(new, ref)
    for p in problems[:30]:
        print("MISMATCH", p)
    print(f"compared {len(new)} runs: " + ("all non-timing metrics identical" if not problems
                                           else f"{len(problems)} mismatches"))  # fmt: skip
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
