# Experiment Protocol (frozen for the evaluation)

**Status:** this protocol is frozen before any evaluation seed is used. The freeze
is recorded in `results/frozen/FREEZE.json`, which holds the git commit and the
SHA-256 of every input file that determines the evaluation results: this
protocol, the configuration files, and the model, policy, metric, analysis and
runner code. `scripts/run_experiments.py --stage evaluation` refuses to run if
any of those files has changed, or if evaluation results already exist.

**Owner review.** The project owner instructed the AI assistant to "go ahead and
finish the whole project" without reviewing the Milestone 0 open decisions
individually. The assistant therefore froze this protocol using the defaults it
had recommended at Milestone 0 (listed in §11). **The owner did not review this
protocol before it was frozen.** This is a limitation of the study's
governance, and it is reported in the research report.

Everything here describes a **synthetic** study. The hospitals, regions,
patients and parameters are fictional. No result can be read as evidence about
a real health system.

## 1. Objectives and hypotheses

The objectives and hypotheses are as stated in `docs/research_questions.md`
(RQ1–RQ7, H1–H7). The primary outcome is Y, the share of cohort patients whose
admission delay (arrival to physical arrival at a bed, including travel and
administrative delay) exceeds θ = 4 h. A patient who is never admitted counts
as delayed. The relevance threshold is δ = 2 percentage points.

## 2. Model version and inputs

| Item | Value |
|---|---|
| Model code | `src/bordercare/` at the frozen commit (see FREEZE.json) |
| Baseline parameters | `configs/baseline.yaml` |
| Scenarios | `configs/scenarios.yaml` (S01–S10) |
| Policies | `configs/policies.yaml` (P0–P3) |
| Sensitivity variants | `configs/sensitivity.yaml` (exploratory, run after the evaluation) |
| Software | Python 3.13, NumPy, SciPy (HiGHS through `scipy.optimize.milp`), SimPy, pandas; versions recorded in `results/frozen/run_metadata.json` |

## 3. Scenarios

Scenario days are counted from the start of the observation window. All
scenarios were specified at Milestone 0, before any results existed, and were
**not changed afterwards**. The table below adds an *input-only* stability
characterisation computed by `scripts/offered_load.py`. It gives the offered
load ρ (arrival rate × mean LOS / staffed capacity) averaged over the
observation window, under home-region routing. No simulation output was used
to compute it.

| ID | Name | Change relative to S01 | ρ H_NL | ρ H_DE | ρ AC_NL | ρ AC_DE |
|---|---|---|---|---|---|---|
| S01 | Baseline | — | 0.85 | 0.85 | 0.90 | 0.91 |
| S02 | Moderate demand increase | demand × 1.15, both regions, whole horizon | 0.98 | 0.98 | 1.03 | 1.04 |
| S03 | Severe one-sided surge | NL demand × 1.5, days 20–50 | 0.99 | 0.85 | 1.05 | 0.91 |
| S04 | Correlated regional surge | both × 1.4, days 20–50; noise correlation 0.9 | 0.96 | 0.96 | 1.02 | 1.03 |
| S05 | Asymmetric demand | NL × 1.25, DE × 0.90, whole horizon | 1.06 | 0.77 | 1.12 | 0.82 |
| S06 | Reduced hospital capacity | H_NL × 0.8, days 20–50 | 0.91 | 0.85 | 0.90 | 0.91 |
| S07 | Reduced aftercare capacity | AC_NL, AC_DE × 0.75, whole horizon | 0.85 | 0.85 | 1.18 | 1.20 |
| S08 | Increased transfer delays | cross-border travel 180 min, admin delay mean 6 h | 0.85 | 0.85 | 0.90 | 0.91 |
| S09 | Restricted eligibility | standard hospital eligibility 0.3; aftercare eligibility 0.3 | 0.85 | 0.85 | 0.90 | 0.91 |
| S10 | Combined stress | S04 + S07 + S08 | 0.96 | 0.96 | 1.33 | 1.36 |

Hospital ρ excludes bed-blocking, so effective hospital load is higher. In
S02, S07 and S10 total aftercare capacity is below the offered load
(ρ > 1). These scenarios are therefore **overloaded by design**. Their
queues grow over the run, and their absolute outcome levels depend on the run
length. Policy comparisons within a scenario stay valid, because every policy
sees the same inputs and horizon. Absolute levels in these scenarios are
reported but are not interpreted as steady-state values. This was identified
during development from the inputs, and it is documented rather than corrected:
changing the scenarios after viewing development outcomes was ruled out.

## 4. Policies

| Policy | Rule | Parameters |
|---|---|---|
| P0 | Greedy, home region only | — |
| P1 | Greedy, home first, then cross-border if eligible | — |
| P2 | Myopic lexicographic MILP (L1 admissions > L2 priority > L3 aftercare placements > L4 non-home allocations > L5 travel minutes) | HiGHS, time limit 2 s per solve, exact relative gap 0; fallback to P1 for the epoch on any non-optimal status |
| P3 | P2 + forecast-based protection of local beds (constraint C7) | H_f = 12 h; smoothing α = 0.1 (chosen on development data, §10); profile 28 days; release window 7 days |

The implementation details (exact truncation, merged exact-weight stages,
shortcuts) are in `docs/mathematical_formulation.md` §9. They are verified in
`tests/test_optimization.py`.

## 5. Run settings

| Setting | Value |
|---|---|
| Start state | empty system |
| Warm-up | **90 days** (outcomes discarded) |
| Observation window (cohort arrivals) | 90 days |
| Follow-up | 30 days, with arrivals continuing; follow-up arrivals are not in the cohort |
| Horizon | 210 days |
| Decision epoch | Δ = 1 h, the same for all policies |
| Replications | **300** per scenario × policy (replications 0–299) |
| Evaluation master seed | **90000001**; streams `SeedSequence([seed, replication, stream, keys…])` |
| Common random numbers | one exogenous patient table per (scenario, replication), shared by P0–P3; the simulator draws no random numbers |
| Grid | 10 scenarios × 4 policies × 300 replications = 12 000 runs |

Seed governance (`src/bordercare/seeds.py`): tests use seeds 0–999, development
uses master seed 20261218, sensitivity analyses use 31000001, and the
dashboard and exploratory runs may use any seed except 90000001. Code refuses
to use the evaluation seed for any purpose other than evaluation or a
read-only reproduction into a scratch directory.

## 6. Outcomes

- **Primary:** Y (θ = 4 h), as defined in `docs/research_questions.md`.
- **Secondary (exploratory):** Y by region (NL_Y, DE_Y), by priority class
  (urgent_Y, standard_Y), and for local-only patients (localonly_Y); Y at
  θ = 2 h and 8 h (Y_theta2, Y_theta8); mean, median, P90 and P95 admission
  delay, with unadmitted patients censored at the run end and the censored
  share reported; patients unadmitted or unresolved at the end; bed-blocking
  hours per 1000 cohort patients; occupancy per facility; non-home admission
  share and non-home aftercare placements; transfer burden (mean realised
  travel plus administrative minutes per non-home allocation); throughput;
  time in system; illustrative cost (weights in `metrics.py`, explicitly
  illustrative); regional access gap NL_Y − DE_Y; solver diagnostics
  (non-trivial epochs, solves, fallbacks, timeouts, failures, solve times);
  P3 forecast MAE and protection activity.

Metric definitions are those in `src/bordercare/metrics.py` at the frozen commit.

## 7. Statistical analysis (implemented in `src/bordercare/analysis.py`)

1. Unit of analysis: the replication. Policies are compared through paired
   differences Δ_n = Y(new)_n − Y(ref)_n.
2. **Confirmatory family** (m = 30): P1−P0, P2−P1 and P3−P2 on Y, in each of
   S01–S10.
   - For each comparison: mean and median Δ, SD, Monte Carlo SE, and relative
     difference (when the reference mean is ≥ 1 pp).
   - Percentile bootstrap over replications (B = 10 000; resampling stream
     seeded with 424242 and the comparison index), with unadjusted 95%
     intervals and a BCa 95% check.
   - Paired t-interval as a second check.
   - Two-sided paired t-test, Holm-adjusted over the 30 comparisons.
3. **Classification** uses the Bonferroni-adjusted percentile bootstrap
   interval at level 1 − 0.05/30, with δ = 2 pp (rules in
   `docs/research_questions.md`). The classification from the adjusted
   t-interval is reported alongside, and any disagreement is reported.
4. **Exploratory analyses** use unadjusted 95% intervals and are labelled as
   exploratory:
   - subgroup and secondary metrics for P1−P0, P2−P1, P3−P2, P2−P0, P3−P0 and
     P3−P1;
   - the RQ6 concealment indicator (aggregate 95% CI below 0 while a subgroup's
     95% CI lies wholly above +δ/2 = 1 pp);
   - RQ3–RQ5 scenario contrasts of the P1−P0 effect (differences in
     differences paired by replication): S03−S04, S05−S04, S06−S04, S10−S04,
     S08−S01, S09−S01, S07−S01, S03−S01;
   - S07 − S01 bed-blocking and Y under each policy;
   - the variance reduction achieved by common random numbers.
5. Hypotheses are judged by the criteria stated in `docs/research_questions.md`.
   Every comparison is reported, including negative, negligible and
   inconclusive results.

## 8. Failure handling

A run that raises an exception is retried once from the same inputs. If it
fails again it is recorded as failed, with its traceback in the run log, and
that (scenario, replication) is excluded for **all** policies so that pairing
is preserved. The number of exclusions is reported. Solver timeouts and
failures use the P1 fallback for that epoch. They are counted and reported,
never discarded.

## 9. Sensitivity analyses (exploratory, after the evaluation)

These variants are listed in `configs/sensitivity.yaml` and frozen with this
protocol. They run with master seed 31000001 on replications 0–29:

- decision epoch 0.5 h and 2 h (S01, S03, S05; P0–P3);
- P2 with a single non-dominant weighted objective, non-home penalty 0.25 and
  0.75 admission-equivalents (S01, S03, S09, S10; P1, P2);
- hospital LOS CV −30% and +30% (S01, S03; P0–P2);
- assumption A4 relaxed, with urgent patients eligible with probability 0.5
  (S01, S03, S05; P0–P2);
- P3 horizon H_f of 6 h and 24 h (S01, S03, S05; P2, P3);
- θ of 2 h and 8 h, computed from the main evaluation as secondary metrics.

The variants are reported descriptively with unadjusted 95% intervals of the
paired differences. They are not used to change any confirmatory conclusion.

## 10. Decisions taken during development (development seeds only)

Details and evidence are in `docs/development_report.md`.

| Item | M0 preliminary | Frozen | Basis |
|---|---|---|---|
| Warm-up | 30 days | **90 days** | MSER-5 on P0/S01 daily trajectories suggested truncation at about 65–75 days. With 30 days, the queue still trended upward over the observation window. |
| Calibration | — | **no parameter change** | P0/S01 occupancy met the pre-declared bands with the M0 values |
| P3 smoothing α | 0.3 | **0.1** | Lowest MAE of the 12 h local-only arrival forecast over S01–S10 (pre-declared rule); exogenous arrivals only, no policy outcomes |
| P3 horizon H_f | 12 h | 12 h (not tuned) | Kept at the M0 value. H_f 6 h and 24 h are sensitivity variants |
| Replications | 100 | **300** | Pre-declared adequacy rule: the 95% CI half-width of P1−P0 in S01 should be ≤ δ/2 = 1 pp. The development SD of the paired difference (8.7 pp) requires about 292 replications; 100 would give about 1.7 pp. The estimated runtime of about 6.3 h on 4 cores is within the 8 h budget. Only precision, not any outcome direction, entered this decision. |
| θ sensitivity | separate runs | secondary metrics in the main runs | Saves runtime; same seeds |
| Lexicographic solves | 5 sequential | at most 3 sequential (exactly merged L1+L2 and L4+L5; stages skipped when a proven bound is attained) | About a quarter of the original solve time. Equivalence is tested against the 5-stage procedure and enumeration |

## 11. Defaults adopted without individual owner confirmation

- Primary outcome Y with θ = 4 h and δ = 2 pp.
- Strict lexicographic objective hierarchy (L1 above L4), with a
  weight-sensitivity analysis (§9).
- Assumption A4 (urgent patients not cross-border eligible), with a
  sensitivity variant (§9).
- P3 implemented, because it passed verification.

## 12. Integrity rules

- No scenario, parameter, policy or analysis change after evaluation results
  have been viewed. Any later change must be a new, separately labelled
  analysis that does not replace the frozen one.
- `results/frozen/` is written once. Files are never replaced. Checksums are in
  `results/frozen/MANIFEST.sha256` and are checked by `scripts/verify_frozen.py`.
- Dashboard and exploratory runs can never write to `results/frozen/` or use
  the evaluation seed.
