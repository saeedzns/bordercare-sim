"""Documentation link check: every relative Markdown link and every backticked
repository path in README.md and docs/*.md must exist. External URLs are not fetched.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIXES = ("docs/", "src/", "scripts/", "configs/", "results/", "figures/", "dashboard/",
            "tests/", ".github/")  # fmt: skip


def main() -> int:
    files = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
    bad = []
    for f in files:
        text = f.read_text()
        for m in re.finditer(r"\]\(([^)#\s]+)(#[^)]*)?\)", text):
            target = m.group(1)
            if "://" in target or target.startswith("mailto:"):
                continue
            if not (f.parent / target).exists() and not (ROOT / target).exists():
                bad.append(f"{f.relative_to(ROOT)}: link {target}")
        for m in re.finditer(r"`([A-Za-z0-9_./-]+)`", text):
            p = m.group(1)
            if p.startswith(PREFIXES) and not any(c in p for c in "<>*{}"):
                p = p.split("::")[0]
                if not (ROOT / p).exists():
                    bad.append(f"{f.relative_to(ROOT)}: path {p}")
    for b in sorted(set(bad)):
        print("MISSING", b)
    print(f"checked {len(files)} files: {'OK' if not bad else f'{len(set(bad))} problems'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
