# Preliminary Experimental Design

Status: **Milestone 0 proposal.** This is *not* the frozen protocol.
Values marked "preliminary" will be assessed with **development seeds** in
Milestone 3. They are then frozen in `docs/experiment_protocol.md` and must
be approved by the owner before any evaluation seed is used.

## 1. Workflow stages

| Stage | Seeds | Purpose | Evidence status |
|---|---|---|---|
| Verification (M1–M2) | fixed test seeds `0–999` | unit, invariant and benchmark tests | software verification only |
| Development (M3) | master seed `20261218`, replications `0–29` | runtime, warm-up, variance, calibration, solver behaviour, `H_f` choice | **not** scientific evidence |
| Evaluation (M4) | master seed `90000001` (unused until approval), replications `0–99` | frozen confirmatory and exploratory analysis | synthetic experimental findings |
| Dashboard exploration (M5) | user seeds; the evaluation master seed is refused | interactive exploration | illustrative only |

The seed ranges are derived through `numpy.random.SeedSequence` with distinct
master entropies, so development and evaluation streams cannot overlap. A test
asserts that the dashboard rejects the evaluation master seed.

## 2. Run configuration (preliminary)

- Warm-up: 30 days, starting from an empty system. Adequacy will be assessed
  with Welch's graphical method and MSER-5 on daily hospital occupancy and
  daily delayed-admission share `[L: Hoad2010warmup]`.
- Observation window (cohort arrivals): 90 days.
- Follow-up: 30 days after the window, with arrivals continuing so the
  system does not drain artificially. Follow-up arrivals are not in the cohort.
- Decision epoch Δ = 1 h.
- Replications: 30 (development) and 100 (evaluation) per scenario × policy.
  Adequacy will be assessed from development-stage variance of the *paired
  differences* (CI half-width target ≤ δ/2 = 1 percentage point for P1−P0 in
  S01). The confidence-interval method follows Hoad et al.'s replication
  approach `[L: Hoad2010reps]`.
- Runtime budget: the full evaluation (10 scenarios × 4 policies × 100
  replications = 4000 runs) should complete in under about 8 h on a 4-core
  CPU. If it cannot, Δ, the scenario count or P3 is reconsidered *before* the
  freeze, never after.

## 3. Scenario matrix (10 scenarios, one factor changed at a time except S10)

| ID | Name | Change relative to S01 (illustrative) | Main RQ |
|---|---|---|---|
| S01 | Baseline | — | RQ1 |
| S02 | Moderate demand increase | `λ̄_r × 1.15`, both regions, whole horizon | RQ4 |
| S03 | Severe one-sided surge | NL `S(t) = 1.5` for observation days 20–49 | RQ1, RQ4, RQ6 |
| S04 | Correlated regional surge | both `S(t) = 1.4` for days 20–49; ρ = 0.9 | RQ4 |
| S05 | Asymmetric demand | NL `λ̄ × 1.25`, DE `λ̄ × 0.90`, whole horizon | RQ1, RQ5, RQ6 |
| S06 | Reduced hospital capacity | `H_NL` staffed capacity × 0.80 for days 20–49 | RQ1, RQ4 |
| S07 | Reduced aftercare capacity | `AC_NL`, `AC_DE` × 0.75, whole horizon | RQ3 |
| S08 | Increased transfer delays | cross-border travel × 2; administrative delay mean 6 h | RQ5 |
| S09 | Restricted cross-border eligibility | standard-patient hospital eligibility 0.7 → 0.3; aftercare 0.6 → 0.3 | RQ2, RQ5 |
| S10 | Combined stress | S04 + S07 + S08 | RQ4 |

Scenario days are counted from the start of the observation window. Surge and
capacity windows lie wholly inside it. S01 also serves as a control in which
collaboration benefits might be modest, and S04 and S10 as stress conditions
where they may vanish. The matrix therefore does not consist only of
conditions favourable to collaboration.

Sensitivity analyses (exploratory, documented, run *after* the main
evaluation with separate seeds): Δ ∈ {0.5, 2} h; θ ∈ {2, 8} h; P2 objective
weights; LOS coefficient of variation (CV) ±30%; urgent-patient eligibility (assumption A4).

## 4. Calibration rule (declared before calibration)

Base rates and capacities in `docs/conceptual_model.md` are starting values.
During development they may be adjusted **only** to meet these criteria under
**P0** in S01, judged on development seeds:
- mean hospital occupancy in [0.80, 0.92] in each region;
- mean aftercare occupancy in [0.85, 0.97] in each region;
- the system is stable over the horizon: no sustained upward trend in queue
  length in S01.

No P1, P2 or P3 outcome is viewed during calibration. Any adjustment is logged
with before and after values.

## 5. Outcome definitions (preliminary)

Let `C` be the cohort and `C_r`, `C_c` its region and class subsets. `|·|` is
the count. Every metric is computed per replication and then summarised
across replications.

| Metric | Definition | Denominator |
|---|---|---|
| **Y (primary)** delayed admission | `(1/|C|) Σ_i 1{W_i > θ}`, with `W_i = t_i^{bed} − t_i^{arr}` and `W_i := ∞` if not admitted by end of run | whole cohort |
| Mean / median / P90 / P95 waiting | on `W_i`. Whole cohort: unadmitted patients are included at their censored value `t_end − t_i^{arr}`, which gives a lower bound; also reported for admitted patients only. The share censored is always reported | stated per variant |
| Unadmitted at run end | count of `i ∈ C` still waiting or in transit at `t_end` | cohort |
| Unresolved trajectories | count of `i ∈ C` not in DISCHARGED_HOME at `t_end` | cohort |
| Hospital / aftercare occupancy | time-average of `o_k(t)/κ_k(t)` over the observation window | facility-time |
| Bed-blocking hours | `Σ_{i∈C} B_i` (censored at `t_end` if still blocking), also per 1000 cohort patients | cohort |
| Non-home allocations | count and share of `i ∈ C` admitted outside the home region; also aftercare non-home placements | cohort / cohort aftercare users |
| Transfer burden | mean realised travel and administrative minutes per transferred patient | transferred cohort patients |
| Throughput | final discharges during the observation window | per window |
| Time in system | `t_i^{final} − t_i^{arr}`, completed patients only, with the censored share reported | completed cohort |
| Illustrative cost | weighted sum of bed-days, aftercare-days, non-home allocations and travel minutes, with weights in `configs/` and labelled *illustrative* | per replication |
| Regional access gap | `Y_NL − Y_DE` | per replication |
| Solver diagnostics | solves, mean and max runtime, timeouts, fallbacks, nontrivial-epoch share | per replication |

Censoring: the waiting-time distribution metrics are reported with the share
of censored observations. Where that share exceeds 1% in a scenario, a
Kaplan–Meier estimate of the waiting-time distribution is added (exploratory).
`Y` itself needs no censoring correction (see `docs/research_questions.md`).

## 6. Statistical analysis (preliminary)

- Paired differences `Δ_n` at the replication level under CRN. Patients are
  never treated as independent units.
- Point estimates: mean and median of `Δ_n`, and the relative difference
  `mean(Δ)/mean(Y_{P'})` when the denominator is ≥ 1 percentage point.
- Interval estimates: percentile bootstrap over replications (B = 10 000
  resamples, resampling whole replications so the pairing is preserved), with
  a BCa check, plus the paired t-interval as a cross-check. Monte Carlo
  standard error `sd(Δ)/√N` is reported for every estimate `[L: Morris2019]`.
- Multiplicity: Holm–Bonferroni over the confirmatory family of 30
  comparisons (`docs/research_questions.md`). The confirmatory classification
  uses Bonferroni-adjusted simultaneous intervals at level `1 − 0.05/30`.
  Exploratory analyses use unadjusted 95% intervals and are labelled
  exploratory.
- Uncertainty is reported in layers: Monte Carlo (CIs above), parameter
  uncertainty (one-factor sensitivity runs, §3), structural uncertainty
  (assumptions A1–A9 discussed qualitatively), and external generalisability
  (none claimed).

## 7. Failure and missing-data handling

- Every planned run is executed. A run that crashes is recorded with its
  traceback, re-run once from the same seed to detect non-determinism, and
  otherwise reported as failed and excluded *from all policies for that
  replication*, so pairing is preserved. The number of exclusions is reported.
- Solver timeouts and failures use the P1 fallback for that epoch (see
  `docs/mathematical_formulation.md` §7). They are counted, never discarded.
