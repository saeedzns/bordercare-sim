# Development Report (Milestone 3)

Every number in this report comes from **development seeds** (master seed
20261218, replications 0–29) or test seeds. **None of it is scientific
evidence.** It was used only to fix technical settings of the frozen protocol
(`docs/experiment_protocol.md`). The scripts are listed with each section. Raw
development outputs (`results/dev/`) are not archived; the summaries are in
`results/development_summary/`.

## 1. Calibration check (P0, S01 only) — `scripts/dev_calibration.py`

This rule was declared at Milestone 0, before calibration. Under P0 in S01:
- mean hospital occupancy must lie in [0.80, 0.92];
- mean aftercare occupancy must lie in [0.85, 0.97];
- there must be no sustained upward queue trend.

Only P0 outputs were looked at.

| Setting | H_NL | H_DE | AC_NL | AC_DE | Queue slope over the observation window (patients/day, mean ± 95% half-width) |
|---|---|---|---|---|---|
| M0 values, 30-day warm-up | 0.877 | 0.868 | 0.888 | 0.889 | +0.115 ± 0.079 (upward) |
| M0 values, **90-day warm-up** | 0.888 | 0.875 | 0.888 | 0.906 | −0.039 ± 0.065 (no trend) |

The occupancy criteria were met with the Milestone 0 parameter values, so
**no parameter was changed**. The upward queue trend under a 30-day warm-up
came from incomplete initialisation, not from instability: a 240-day run
showed the P0 queue levelling off after about day 75. The fix was therefore to
lengthen the warm-up (§2), not to change capacities. Individual replications
vary widely (hospital occupancy 0.77–0.997). That is a consequence of the
day-level AR(1) demand noise.

## 2. Warm-up — `scripts/dev_calibration.py`, `scripts/dev_summary.py`

MSER-5 (`analysis.mser`) was applied to the replication-averaged daily series
of the first 180 days (warm-up and observation) for:
- hospital beds occupied;
- aftercare places occupied;
- blocking patients;
- waiting patients.

- **S01 (stationary baseline):** the truncation point is 65–70 days for all
  four series and all policies. That supports the **90-day** warm-up with
  margin.
- In scenarios with surges or capacity changes inside the observation window
  (S03, S04, S06), MSER responds to the scenario's own non-stationarity, so its
  truncation point does not measure initialisation bias.
- In the overloaded scenarios S02, S07 and S10 (§5), several series reach the
  search limit (85 days) because they have no steady state.
- Every truncation point was ≤ 90 days (`results/development_summary/warmup_mser.csv`).

The trajectories are plotted in `results/development_summary/warmup_trajectories.png`.

## 3. P3 forecast smoothing constant — `scripts/dev_forecast_alpha.py`

The rule was declared in the script before running: choose α in
{0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9} to minimise the MAE of the 12-hour
forecast of local-only arrivals. The MAE is averaged over S01–S10, both
regions, development replications 0–29 and all forecast origins from day 7.
Only exogenous arrival streams were used.

| α | 0.05 | **0.10** | 0.20 | 0.30 | 0.50 | 0.70 | 0.90 |
|---|---|---|---|---|---|---|---|
| MAE (patients per 12 h) | 1.496 | **1.492** | 1.506 | 1.527 | 1.578 | 1.645 | 1.731 |

Selected: **α = 0.1** (M0 preliminary value: 0.3). The differences are small.
For comparison, the mean actual 12-hour count of local-only arrivals is about
3.3 per region. The forecast is therefore imprecise in relative terms, which is
relevant to RQ7. H_f was not tuned and stays at 12 h; 6 h and 24 h are
sensitivity variants.

## 4. Runtime and solver performance (full development grid)

Grid: 10 scenarios × 4 policies × 30 replications = 1200 runs, 4 worker
processes, 0 failures. Wall-clock time 2282 s on 4 cores (Intel Xeon
2.1 GHz). Single-core run time by policy: P0 372 s, P1 373 s, P2 4033 s,
P3 4252 s.

| | Value |
|---|---|
| Epochs needing a solve (P2/P3) | 37.8% on average (7%–66% per run) |
| Solver calls per solved epoch | 1.5 on average (merged and skipped stages) |
| Mean solve time per solved epoch | 5.3 ms (1.8–11.1 ms per run); maximum single epoch 0.09 s |
| Largest MILP | 74 binary variables |
| Fallbacks / timeouts / failures | **0 / 0 / 0** across 571 108 (P2) and 571 366 (P3) solved epochs |
| Maximum reported MIP gap | 0 |

**Runtime development.** The first implementation solved five sequential
MILPs per epoch and took about 70 s for one P2 run in S02. Two exact
reductions, both verified by tests, cut this to about 20 s:
- merging (L1, L2) and (L4, L5) with exact integer weights;
- skipping a stage when the incumbent attains a proven bound.

The development grid was restarted after these changes, so all numbers here
come from the frozen code.

## 5. Scenario suitability

An input-only offered-load calculation (`scripts/offered_load.py`, protocol §3)
shows that S02, S07 and S10 are overloaded by design (aftercare ρ ≈ 1.04,
1.19 and 1.35). In the development runs these scenarios show very high
delayed-admission shares under every policy (Y ≈ 0.73–0.81). Their absolute
levels depend on run length.

The scenarios were not changed. They were specified at Milestone 0, and
changing them after viewing development outcomes would risk outcome-driven
design. They are reported with this caveat. They are informative as stress
conditions where pooling cannot compensate for structural under-capacity.

## 6. Outcome variability and replication adequacy — `scripts/dev_summary.py`

The pre-declared adequacy rule asks that the 95% CI half-width of P1 − P0 on Y
in S01 be ≤ δ/2 = 1 percentage point.

| Comparison (S01) | SD of paired Δ (pp) | 95% half-width at N = 100 | N needed for ≤ 1 pp |
|---|---|---|---|
| P1 − P0 | 8.7 | 1.7 pp | 292 |
| P2 − P1 | 0.46 | 0.09 pp | 1 |
| P3 − P2 | 0.0 (identical in all 30 replications) | 0 | — |

P1 − P0 varies strongly between replications. The benefit of pooling depends on
how congested a replication happens to be (day-level demand noise). The
paired SD across scenarios ranges from 1.7 pp (S10) to 17.7 pp (S05).
Following the rule, the evaluation uses **N = 300** replications. The
estimated runtime is 6.3 h, within the 8 h budget. Only precision entered
this decision. Common random numbers reduce the variance of P2 − P1 and P3 − P2
to a small fraction of what independent sampling would give
(`crn_efficiency.csv` in the evaluation analysis).

## 7. Analytical benchmark — `scripts/run_benchmark.py`

See `docs/verification_and_validation.md` §2.3. All 10 compared quantities lie
within the 95% Monte Carlo interval of the simulation.

Two benchmark-script problems were found and fixed before the final run. The
model was not changed.
- The first version used a 5-day follow-up. At ρ = 0.9, some cohort patients
  were still unadmitted at run end, which gave an undefined mean. The
  follow-up was raised to 60 days.
- With only 10 replications, one case (c = 30, ρ = 0.85) lay outside its 95%
  interval (2.74 ± 0.36 h vs 3.21 h). A rerun with 24 replications and another
  seed gave 3.02 ± 0.34 h. The final script uses 20 replications.

## 8. What development outcomes were seen, and how they were (not) used

The development grid computes all policies' outcomes, and the assistant saw
them while checking the pipeline (for example, development P1 − P0 appeared
adverse in some overloaded scenarios, and P3 was identical to P2 in S01 and
S08). **No scenario, policy rule, metric or analysis choice was changed in
response to policy outcomes.** The only decisions informed by development data
are those in protocol §10:
- warm-up, from P0 trajectories;
- α, from exogenous forecast error;
- N, from variance.
