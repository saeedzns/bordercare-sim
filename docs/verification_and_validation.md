# Verification and Validation Report

This report follows the V&V framing of Sargent (2011, `[L: Sargent2011]`; the
2011 Winter Simulation Conference version was read in full, while the 2013 journal
article `[L: Sargent2013]` was read as an abstract only):
- **conceptual model validity**: are the theories and assumptions reasonable
  for the purpose?
- **computerised model verification**: is the model implemented as specified?
- **operational validity**: is the output behaviour adequate for the purpose?
- **data validity**.

Because the model is synthetic, **operational validity against real data is
impossible**. What is reported below is verification evidence, plus
plausibility and face-validity checks of the model's behaviour. None of it is
empirical validation.

All automated checks are in `tests/` and run in CI. Run them with
`python -m pytest`; the slow benchmark tests are marked `slow`.

## 1. Conceptual model validity

| Check | Evidence |
|---|---|
| Structure grounded in literature (bed-blocking, pooling, transfer delays, aftercare dependency) | `docs/literature_review.md`; each design decision classified as literature-supported or assumption in `docs/literature_to_design.md` |
| Assumptions explicit, with direction of bias | `docs/conceptual_model.md` §9 (A1–A9) |
| Information boundary: policies see only observable, current information | `entities.Snapshot`; leakage test (§2.4) |
| Fair comparison: identical environment, epochs and information for all policies | CRN design (`demand.py`); every policy uses the same `Snapshot` and decision epochs |
| Owner or domain-expert review | **Not done.** The owner did not review the conceptual model or protocol before evaluation. This is a limitation. |

## 2. Computerised model verification

### 2.1 Configuration and input generation (`tests/test_config_and_demand.py`)

- All scenarios load. Config hashes are distinct. Invalid configurations are
  rejected with a `ConfigError`; the tested examples are a probability above
  1, a non-positive epoch and an unknown facility in a capacity change.
- Capacity windows and rounding behave as specified, for example S07
  AC_NL = 26.
- The patient table is deterministic for a given (seed, replication) and
  changes with the seed. Regional streams are independent: a surge in NL
  leaves DE patients identical.
- Sampled inputs match their specification: LOS mean and CV, aftercare LOS
  mean, urgent share, aftercare share, arrival rate. Urgent patients are never
  eligible (A4).

### 2.2 Simulation logic and invariants (`tests/test_simulation.py`)

- Patient conservation and facility counter invariants are checked at
  **every** decision epoch, in every run including the evaluation
  (`Simulation.check_invariants`).
- Capacity is never exceeded. This is also reconstructed independently from
  the patient timestamps.
- P0 never crosses the border. P1 respects eligibility and does use
  collaboration.
- Timing identities hold:
  - bed time − assignment time = the recorded transfer delay, which is zero
    for home admissions and nominal × multiplier + admin for non-home ones;
  - readiness = bed time + LOS;
  - aftercare arrival = hospital departure + aftercare transfer delay;
  - final discharge = aftercare arrival + aftercare LOS.
- With zero aftercare capacity, beds are blocked. A bed freed by an aftercare
  departure is reusable in the same epoch. A release at exactly an epoch
  instant is visible to that epoch.
- Urgent priority and FIFO are respected under P0/P1.
- Edge cases: zero arrivals; abundant capacity gives no delay; extreme demand
  causes congestion but no failure; a capacity reduction blocks new admissions
  without evicting anyone.
- Runs are reproducible, and the shared patient table is never modified.

### 2.3 Analytical benchmark (`tests/test_benchmark.py`, `scripts/run_benchmark.py`)

The model is reduced to two independent M/M/c queues:
- exponential LOS;
- homogeneous Poisson arrivals;
- no aftercare, noise or cross-border movement;
- decision epoch 0.1 h.

The simulated mean queueing delay and utilisation are compared with Erlang C,
and the class waits under a two-class priority discipline with the
non-preemptive priority formula. An epoch correction of +Δ/2 is applied.
Results (20 replications × 2 regions, 500-day observation window, 60-day
follow-up; test seed 2024) are in `results/development_summary/benchmark_mmc.csv`:

| Case | Quantity | Analytic | Simulated mean ± 95% half-width | Relative error | Within CI |
|---|---|---|---|---|---|
| FCFS c=10 rho=0.8 | wq_h | 9.870 | 10.034 ± 1.244 | +1.7% | yes |
| FCFS c=10 rho=0.8 | utilisation | 0.800 | 0.806 ± 0.008 | +0.8% | yes |
| FCFS c=10 rho=0.9 | wq_h | 32.149 | 33.682 ± 5.140 | +4.8% | yes |
| FCFS c=10 rho=0.9 | utilisation | 0.900 | 0.906 ± 0.008 | +0.7% | yes |
| FCFS c=30 rho=0.85 | wq_h | 3.212 | 3.308 ± 0.465 | +3.0% | yes |
| FCFS c=30 rho=0.85 | utilisation | 0.850 | 0.852 ± 0.004 | +0.2% | yes |
| Priority c=10 rho=0.8 p_urgent=0.3 | wq_h | 9.870 | 10.011 ± 1.261 | +1.4% | yes |
| Priority c=10 rho=0.8 p_urgent=0.3 | utilisation | 0.800 | 0.806 ± 0.008 | +0.8% | yes |
| Priority c=10 rho=0.8 p_urgent=0.3 | wq_urgent_h | 2.634 | 2.631 ± 0.184 | -0.1% | yes |
| Priority c=10 rho=0.8 p_urgent=0.3 | wq_standard_h | 12.971 | 13.200 ± 1.766 | +1.8% | yes |

Waiting times are in hours. All analytic values lie inside the simulation's 95% intervals. The simulated values are slightly above the analytic ones in most cases (waits +1% to +5%, utilisation +0.2% to +0.8%). The cases share the test seed, so their sampling errors are correlated and should not be read as independent confirmations. A small positive bias from the hourly decision grid cannot be excluded, but it is not detectable at this precision.

### 2.4 Optimisation verification (`tests/test_optimization.py`)

| Test | What it shows |
|---|---|
| `test_milp_matches_enumeration` (60 random instances; C3b overflow; C7 in 1/3) | The lexicographic optimum of the MILP equals exhaustive enumeration, and the returned assignment is feasible under a direct, non-matrix feasibility check. The canonicalised decision keeps all five levels. |
| `test_truncation_is_exact` (40 instances) | Candidate truncation does not change any optimal level |
| `test_merged_stages_equal_five_stage_procedure` (40 instances) | Merged and skipped stages give the same levels as five sequential solves |
| `test_lexicographic_never_degrades_higher_levels` | L1 of the full procedure equals the L1-only optimum |
| `test_shortcuts_are_exact` (P2, P3) | Full simulations with and without shortcuts are identical |
| `test_solver_failure_falls_back_to_p1` | A forced non-optimal status leads to the P1 decision; fallbacks and timeouts are counted |
| `test_no_future_information_leakage` (P2, P3) | Changing one patient's LOS leaves all earlier decisions identical, and changes later ones |
| `test_worked_example_policies` | P0, P1 and P2 reproduce the hand-worked example (0, 1 and 2 admissions) |
| `test_protection_blocks_cross_border_only`, `test_forecaster_*` | C7 blocks only non-home admissions. The forecaster is exact on constant histories and uses past data only. |

### 2.5 Experiment and analysis pipeline

- `tests/test_analysis.py`:
  - Holm adjustment matches known values;
  - every classification boundary case is checked;
  - percentile, BCa and t intervals agree on normal data;
  - bootstrap coverage is close to nominal;
  - pairing is enforced;
  - failed replications are excluded for all policies;
  - MSER detects a known transient;
  - the seed policy refuses misuse of the evaluation seed.
- `tests/test_dashboard.py`:
  - every dashboard page renders;
  - dashboard numbers equal recomputation from the raw rows;
  - the lab refuses the evaluation seed and shows no intervals for single runs.
- `scripts/reproduce.py` re-runs archived evaluation runs and requires exact
  equality of every non-timing metric. `scripts/verify_frozen.py` checks the
  SHA-256 manifest, frozen inputs and grid completeness. Results of both are
  in §4.

## 3. Operational validity (plausibility only)

The modelled system is synthetic and **non-observable**, so no comparison with
a real system is possible (`Sargent2011`). The checks below use only the
**development** replications (master seed 20261218, reps 0–29;
`results/development_summary/dev_outcome_overview.csv`). They test whether
behaviour is directionally plausible. They are not validation against reality.

| Check | Expectation | Development observation | Verdict |
|---|---|---|---|
| Calibration occupancy (P0, S01) | hospital in [0.80, 0.92], aftercare in [0.85, 0.97] (rule fixed at M0; `docs/development_report.md` §1) | H_NL 0.888, H_DE 0.875, AC_NL 0.888, AC_DE 0.906 | consistent |
| Load ordering | aftercare-overloaded scenarios (S02, S07, S10, ρ > 1) show the highest delay shares | mean Y 0.73–0.81 under every policy, versus 0.09–0.20 in S01 | consistent |
| Degenerate check: home-only policy | P0 ignores transfer delays and eligibility, so P0 outcomes in S08 and S09 must equal S01 exactly under CRN | P0 mean Y identical in S01, S08 and S09 (0.203551) | consistent |
| Direction of pooling effect | cross-border pooling helps most when demand is asymmetric (S05) or one hospital loses capacity (S06) | P1−P0 mean Y: S05 −0.16, S06 −0.15; S01 −0.11 | consistent |
| Pooling under joint overload | pooling cannot create capacity when both regions are overloaded | S02, S07, S10: P1 is not better than P0 (mean Y P1 ≥ P0) | consistent, and noted as a negative development finding |
| Increased transfer delay (S08) | smaller pooling benefit than S01 | P1−P0: S08 −0.078 versus S01 −0.110 | consistent |
| Restricted eligibility (S09) | smaller pooling benefit than S01 | P1−P0: S09 −0.095 versus S01 −0.110 | consistent |
| Protection (P3) | protection reserves home capacity, so P3 should differ from P2 only rarely in the baseline | P3 and P2 identical in S01 and S08 | consistent; it also means P3 had little opportunity to matter |

These development outcomes were inspected for plausibility. They were not used
to choose scenarios or policies (`docs/development_report.md` §8). The
corresponding frozen-evaluation estimates are in `docs/research_report.md`
§8.

## 4. Integrity and reproduction checks

All checks were run after the frozen evaluation finished (2026-12-21 UTC).

| Check | Command | Result |
|---|---|---|
| Run completion | `run_metadata.json` | 12 000 rows, 0 failed, 0 retried; evaluation seed 90000001, reps 0–299 |
| Invariants | checked at every epoch of every run (`Simulation.check_invariants`) | no violation; a violation would have failed the run |
| Manifest checksums | `python scripts/verify_frozen.py` | OK: 30 files in `MANIFEST.sha256` (v1.0) and `MANIFEST_v1.1.sha256` |
| Frozen inputs | same | unchanged since the freeze (commit 3bd71d9), apart from the documented correction C1 to `scripts/analyse_results.py` |
| Grid completeness | same | 12 000 of 12 000 rows; no duplicates; one master seed; 0 configuration-hash mismatches |
| Simulation reproduction | `python scripts/reproduce.py --quick` | 10 tasks (40 runs; reps chosen as (17i+3) mod 300) re-executed; all non-timing metrics identical |
| Full reproduction | `python scripts/reproduce.py --full` | **not run** (about 6 h of compute) |
| Analysis reproduction | `python scripts/reproduce.py --analysis` | v1.0: `scenario_contrasts.csv` differed between runs, which revealed defect C1. v1.1: every table and figure byte-identical |
| Dashboard consistency | `tests/test_dashboard.py` against the frozen results | summary and confirmatory numbers equal recomputation from raw rows (relative tolerance 1e-9) |

Defect C1 is described in `docs/corrections.md`. It affected only the
bootstrap interval limits of 8 exploratory rows, by at most 0.025 pp on Y. It
was not material to any finding.

## 5. Data validity

There are no data. Every parameter is an illustrative assumption and is listed
in `configs/`. The literature informed the model structure and the plausible
orders of magnitude only (`docs/literature_to_design.md`). This is the main
reason no external validity can be claimed.

## 6. Final review (Milestone 6, 2026-12-21)

| Check | Result |
|---|---|
| Clean install | A fresh virtual environment with `pip install -r requirements.txt` and `pip install -e .`: all pinned versions installed; `pip check` reports no broken requirements |
| Dependencies | Python 3.13.18; numpy 2.5.3, pandas 3.0.5, scipy 1.18.1, simpy 4.1.2, matplotlib 3.11.2, PyYAML 6.0.3, streamlit 1.68.0, altair 6.4.0, pytest 9.1.1, ruff 0.17.8 |
| Lint and format | `ruff check` and `ruff format --check` on `src tests scripts dashboard`: clean |
| Test suite | Full suite including slow tests: 220 tests pass in the clean environment (about 50 s) |
| Reproduction | `reproduce.py --quick`: identical; `reproduce.py --analysis`: identical (after correction C1); `--full` not run |
| Frozen-result integrity | `verify_frozen.py`: all checks pass |
| Dashboard smoke test | Streamlit served headless and all 7 pages opened in Chromium against the frozen results: 0 exceptions, 0 page errors; the sidebar consistency check passed |
| Documentation links | `scripts/check_links.py`: all relative links and anchors in 17 Markdown files resolve |
| CI | GitHub Actions passes on every commit since the frozen results were committed. Earlier failures were in the "Frozen results integrity" step, expected while the evaluation was running |
| Claim audit | Every number in the report's §§8–10, the abstract and the README summary was checked against the v1.1 analysis tables and the raw results. Corrected during the audit: one wrong direction (DE in S06), one overstated count, one variable count. Citations were adjusted where a claim went beyond what the source register shows was read |
| Citation audit | Every key cited in the report appears in its reference list and in `docs/source_register.md`, and vice versa. Abstract-only sources are cited only for abstract-level content |
| Privacy and security | No credentials, personal data, e-mail addresses, machine-specific paths or AI model identifiers in tracked files (pattern scan of the repository) |
