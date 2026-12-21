# Corrections to frozen artifacts

The project rules require that a defect found after the protocol freeze is
documented, that the affected outputs are invalidated, and that a versioned
correction is created. Frozen results are never silently replaced. This file
is the human-readable log. `results/frozen/CORRECTIONS.json` is the
machine-readable record that `scripts/verify_frozen.py`, `scripts/reproduce.py`
and the dashboard read.

How a correction works:
- `FREEZE.json` and the original `MANIFEST.sha256` are never edited.
- Each correction records the SHA-256 of every corrected frozen input before
  and after the fix. `verify_frozen.py` accepts a changed input only if it
  matches a documented correction.
- Corrected outputs go into a new directory, covered by a new manifest.
- The superseded outputs stay archived unchanged, so that they can be compared.

## C1: analysis v1.1 (2026-12-21)

| Item | Detail |
|---|---|
| Found by | `scripts/reproduce.py --analysis`, run right after the evaluation: re-running the analysis gave a different `scenario_contrasts.csv`. |
| Defect | `scenario_effect()` in `scripts/analyse_results.py` (a frozen input) seeded its bootstrap with Python's `hash((s_new, s_ref, policy, metric))`. Python randomises string hashing per process, so the bootstrap confidence limits of these rows changed from run to run. |
| Fix | The seed key is now `zlib.crc32("s_new\|s_ref\|policy\|metric") % 10000`, which is deterministic. No other change was made. |
| Affected outputs | `scenario_contrasts.csv`: the 8 exploratory rows "Y(S07) − Y(S01) under P*" and "blocking_hours_per_1000(S07) − blocking_hours_per_1000(S01) under P*", columns `ci95_lo` and `ci95_hi` only. The matching lines of `statistical_report.md` §3 are also affected. |
| Unaffected | Simulation runs and `raw_results.csv`; run log and metadata; all confirmatory results; all other tables; every point estimate and MCSE; all seven figures. Figures and tables are byte-identical when regenerated. |
| Size of change | The interval limits moved by at most 0.025 pp for Y and at most 36 blocking hours per 1000 patients, out of about 37 000. This is Monte Carlo noise of the bootstrap. No classification or conclusion changed. |
| Materiality | Not material to any finding. It is still corrected, because the reproducibility claim requires bit-identical re-analysis. |
| Superseded | `results/frozen/analysis/` (v1.0, kept and still covered by `MANIFEST.sha256`). |
| Current | `results/frozen/analysis_v1.1/`, covered by `MANIFEST_v1.1.sha256`. |
| Checks after the fix | Two independent runs of the analysis were byte-identical. `reproduce.py --analysis` reports the tables and figures identical. `verify_frozen.py` passes all checks and lists C1. |
| Lesson | Never derive random seeds from `hash()` of strings. `tests/test_analysis.py::test_analysis_seed_keys_are_deterministic` guards against a recurrence. |
