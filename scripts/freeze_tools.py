"""Protocol freeze and SHA-256 manifest utilities.

FREEZE.json records the SHA-256 of every input that determines the evaluation
results (configuration, model/policy/metric/analysis code, protocol) and the git
commit at the time of freezing. MANIFEST.sha256 (sha256sum format) records the
checksums of every archived evaluation artifact.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FROZEN_DIR = ROOT / "results" / "frozen"
FREEZE_FILE = FROZEN_DIR / "FREEZE.json"
MANIFEST = FROZEN_DIR / "MANIFEST.sha256"

FROZEN_INPUTS = [
    "configs/baseline.yaml",
    "configs/scenarios.yaml",
    "configs/policies.yaml",
    "configs/sensitivity.yaml",
    "docs/experiment_protocol.md",
    "scripts/run_experiments.py",
    "scripts/analyse_results.py",
    "src/bordercare/analysis.py",
    "src/bordercare/demand.py",
    "src/bordercare/entities.py",
    "src/bordercare/experiments.py",
    "src/bordercare/forecasting.py",
    "src/bordercare/metrics.py",
    "src/bordercare/optimization.py",
    "src/bordercare/policies.py",
    "src/bordercare/resources.py",
    "src/bordercare/scenarios.py",
    "src/bordercare/seeds.py",
    "src/bordercare/simulation.py",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def freeze() -> dict:
    if FREEZE_FILE.exists():
        raise SystemExit("protocol already frozen: FREEZE.json exists (never replaced)")
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--", *FROZEN_INPUTS], cwd=ROOT, text=True
    ).strip()
    if dirty:
        raise SystemExit("commit all frozen inputs before freezing:\n" + dirty)
    rec = {
        "frozen_commit": git_commit(),
        "frozen_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "files": {p: sha256(ROOT / p) for p in FROZEN_INPUTS},
    }
    FROZEN_DIR.mkdir(parents=True, exist_ok=True)
    FREEZE_FILE.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n")
    return rec


def verify_freeze_inputs() -> list[str]:
    """Return a list of problems (empty if every frozen input is unchanged)."""
    if not FREEZE_FILE.exists():
        return ["protocol not frozen (results/frozen/FREEZE.json missing)"]
    rec = json.loads(FREEZE_FILE.read_text())
    problems = []
    for p, h in rec["files"].items():
        f = ROOT / p
        if not f.exists():
            problems.append(f"missing: {p}")
        elif sha256(f) != h:
            problems.append(f"changed since freeze: {p}")
    return problems


def manifest_targets() -> list[Path]:
    files = [p for p in FROZEN_DIR.rglob("*") if p.is_file() and p != MANIFEST]
    fig = ROOT / "figures"
    if fig.exists():
        files += [p for p in fig.rglob("*") if p.is_file()]
    return sorted(files)


def write_manifest() -> Path:
    if MANIFEST.exists():
        raise SystemExit("MANIFEST.sha256 exists (never replaced silently)")
    lines = [f"{sha256(p)}  {p.relative_to(ROOT).as_posix()}" for p in manifest_targets()]
    MANIFEST.write_text("\n".join(lines) + "\n")
    return MANIFEST


def verify_manifest() -> list[str]:
    if not MANIFEST.exists():
        return ["MANIFEST.sha256 missing"]
    problems = []
    listed = set()
    for line in MANIFEST.read_text().splitlines():
        h, p = line.split("  ", 1)
        listed.add(p)
        f = ROOT / p
        if not f.exists():
            problems.append(f"missing: {p}")
        elif sha256(f) != h:
            problems.append(f"checksum mismatch: {p}")
    for p in manifest_targets():
        rel = p.relative_to(ROOT).as_posix()
        if rel not in listed:
            problems.append(f"not in manifest: {rel}")
    return problems


if __name__ == "__main__":
    import sys

    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "freeze":
        print(json.dumps(freeze(), indent=2))
    elif cmd == "manifest":
        print(write_manifest())
    else:
        raise SystemExit("usage: freeze_tools.py freeze|manifest")
