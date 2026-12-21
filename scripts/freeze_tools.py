"""Protocol freeze and SHA-256 manifest utilities.

FREEZE.json records the SHA-256 of every input that determines the evaluation
results (configuration, model/policy/metric/analysis code, protocol) and the git
commit at the time of freezing. MANIFEST.sha256 (sha256sum format) records the
checksums of every archived evaluation artifact.

Versioned corrections (CORRECTIONS.json, see docs/corrections.md) never edit
FREEZE.json or an existing manifest. Each correction records, per corrected
frozen input, the checksum before and after; the corrected outputs go to a new
directory covered by a new manifest (MANIFEST_<version>.sha256), and the
superseded outputs stay archived unchanged.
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
CORRECTIONS = FROZEN_DIR / "CORRECTIONS.json"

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


def corrections() -> list[dict]:
    return json.loads(CORRECTIONS.read_text()) if CORRECTIONS.exists() else []


def current_analysis_dir(frozen_dir: Path = FROZEN_DIR) -> Path:
    """Analysis directory of the latest documented correction (default: analysis/)."""
    f = frozen_dir / "CORRECTIONS.json"
    recs = json.loads(f.read_text()) if f.exists() else []
    return frozen_dir / (recs[-1]["analysis_dir"] if recs else "analysis")


def expected_input_hashes() -> tuple[dict[str, str], list[str]]:
    """FREEZE.json checksums with documented corrections applied in order."""
    rec = json.loads(FREEZE_FILE.read_text())
    expected = dict(rec["files"])
    problems = []
    for c in corrections():
        for p, ch in c["files"].items():
            if expected.get(p) != ch["sha256_before"]:
                problems.append(f"correction {c['id']}: 'before' checksum does not match {p}")
            expected[p] = ch["sha256_after"]
    return expected, problems


def verify_freeze_inputs() -> list[str]:
    """Return a list of problems (empty if every frozen input is unchanged,
    apart from documented corrections)."""
    if not FREEZE_FILE.exists():
        return ["protocol not frozen (results/frozen/FREEZE.json missing)"]
    expected, problems = expected_input_hashes()
    for p, h in expected.items():
        f = ROOT / p
        if not f.exists():
            problems.append(f"missing: {p}")
        elif sha256(f) != h:
            problems.append(f"changed since freeze (and not a documented correction): {p}")
    return problems


def manifest_targets() -> list[Path]:
    skip = {MANIFEST, *(FROZEN_DIR / c["manifest"] for c in corrections())}
    files = [p for p in FROZEN_DIR.rglob("*") if p.is_file() and p not in skip]
    fig = ROOT / "figures"
    if fig.exists():
        files += [p for p in fig.rglob("*") if p.is_file()]
    return sorted(files)


def manifests() -> list[Path]:
    """The original manifest followed by correction manifests, in order."""
    out = [MANIFEST] if MANIFEST.exists() else []
    return out + [FROZEN_DIR / c["manifest"] for c in corrections()]


def listed_in_manifests() -> set[str]:
    listed = set()
    for m in manifests():
        if m.exists():
            listed |= {line.split("  ", 1)[1] for line in m.read_text().splitlines()}
    return listed


def write_manifest(path: Path = MANIFEST) -> Path:
    """Write a manifest of every artifact not yet listed in an existing manifest."""
    if path.exists():
        raise SystemExit(f"{path.name} exists (never replaced silently)")
    done = listed_in_manifests()
    targets = [p for p in manifest_targets() if p.relative_to(ROOT).as_posix() not in done]
    lines = [f"{sha256(p)}  {p.relative_to(ROOT).as_posix()}" for p in targets if p != path]
    path.write_text("\n".join(lines) + "\n")
    return path


def verify_manifest() -> list[str]:
    if not MANIFEST.exists():
        return ["MANIFEST.sha256 missing"]
    problems = []
    listed = set()
    for m in manifests():
        if not m.exists():
            problems.append(f"missing manifest: {m.name}")
            continue
        for line in m.read_text().splitlines():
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
    elif cmd == "correction-manifest":
        print(write_manifest(FROZEN_DIR / corrections()[-1]["manifest"]))
    else:
        raise SystemExit("usage: freeze_tools.py freeze|manifest|correction-manifest")
