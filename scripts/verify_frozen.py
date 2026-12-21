"""Verify the integrity of the frozen evaluation.

Checks
1. every file listed in results/frozen/MANIFEST.sha256 (and in any correction
   manifest named in CORRECTIONS.json) exists and matches its SHA-256, and no
   unlisted file exists in results/frozen/ or figures/;
2. the frozen inputs (FREEZE.json) still match the current repository, apart from
   documented corrections (CORRECTIONS.json, docs/corrections.md);
3. the raw results contain the complete grid (10 scenarios x 4 policies x 300
   replications) with the evaluation master seed and the frozen config hashes.

Exit code 0 only if checks 1 and 3 pass and check 2 reports no change.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from freeze_tools import (  # noqa: E402
    FREEZE_FILE,
    FROZEN_DIR,
    corrections,
    listed_in_manifests,
    manifests,
    verify_freeze_inputs,
    verify_manifest,
)


def main() -> int:
    ok = True
    print("1. Manifest checksums")
    probs = verify_manifest()
    for p in probs:
        print("   FAIL", p)
    ok &= not probs
    if not probs:
        names = ", ".join(m.name for m in manifests())
        print(f"   OK ({len(listed_in_manifests())} files; {names})")

    print("2. Frozen inputs unchanged since freeze")
    probs = verify_freeze_inputs()
    for p in probs:
        print("   CHANGED", p)
    ok &= not probs
    if not probs:
        rec = json.loads(FREEZE_FILE.read_text())
        print(f"   OK (frozen at commit {rec['frozen_commit'][:12]}, {rec['frozen_utc']})")
        for c in corrections():
            print(f"   documented correction {c['id']} ({c['version']}): {', '.join(c['files'])}")

    print("3. Completeness of the evaluation grid")
    raw = FROZEN_DIR / "raw_results.csv"
    if not raw.exists():
        print("   FAIL raw_results.csv missing")
        return 1
    df = pd.read_csv(
        raw, usecols=["scenario", "policy", "rep", "master_seed", "config_hash", "status"]
    )
    from bordercare.scenarios import load_scenarios, scenario_config
    from bordercare.seeds import EVAL_MASTER_SEED, N_EVAL_REPS

    exp = len(load_scenarios()) * 4 * N_EVAL_REPS
    seeds = set(df.master_seed)
    hashes = {s: scenario_config(s).config_hash() for s in load_scenarios()}
    bad_hash = sum(df.config_hash != df.scenario.map(hashes))
    dup = int(df.duplicated(["scenario", "policy", "rep"]).sum())
    failed = int((df.status == "failed").sum())
    print(f"   rows {len(df)} (expected {exp}), duplicates {dup}, failed {failed}, "
          f"seeds {sorted(seeds)}, config-hash mismatches {bad_hash}")  # fmt: skip
    good = len(df) == exp and dup == 0 and seeds == {EVAL_MASTER_SEED} and bad_hash == 0
    print("   OK" if good else "   FAIL")
    ok &= good
    print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
