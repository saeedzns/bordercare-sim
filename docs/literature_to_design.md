# Literature-to-Design Mapping

Each design decision is classified as:
- **L**: *literature-supported*. A cited source supports the decision. The
  support may be at abstract level; see `docs/source_register.md`.
- **A**: *illustrative assumption*. A modelling choice with no empirical
  grounding, made for transparency, tractability or experimental control.
- **M**: *methodological standard*. Good practice taken from methodology sources.

| # | Design decision | Class | Source(s) | Notes / what the source does **not** establish |
|---|---|---|---|---|
| D1 | DES with an integer program called at fixed decision epochs | L | S1 `Leeftink2025` | S1 uses 8 h shift epochs; our Δ = 1 h is an assumption to be tested in a sensitivity run |
| D2 | Explicit defer option in the MILP | L | S1 (`z_pi` rejection) | Our defer keeps the patient waiting, whereas S1 rejects to treatment abroad |
| D3 | Hierarchical (lexicographic) objective | L + A | S1 (pre-emptive weights) | We solve sequentially rather than with huge weights, to avoid tolerance issues. The order of priorities comes from the project specification, not from the literature |
| D4 | LOS independent of treating hospital (A2) | L (as precedent) + A | S1 makes the same assumption; `Mesotten2022` suggests it is unrealistic across borders | Stated limitation |
| D5 | Bed-blocking: patient keeps the acute bed until downstream aftercare is available | L | `ElDarzi1998`, `Koizumi2005`, `Rashwan2015` | Mechanism only. Magnitudes are illustrative, and `Landeiro2019` shows prevalence varies widely |
| D6 | NHPP arrivals with diurnal profile, plus a day-level multiplier for overdispersion | L | `KimWhitt2014` | Profile shape and amplitude are illustrative |
| D7 | Lognormal hospital LOS; gamma aftercare LOS | L | `Marazzi1998` | Parameters are illustrative |
| D8 | Baseline load near 0.85 hospital occupancy | L | `Bagust1999`, `deBruin2010` | Both concern refusal or shortage risk, not a "correct" occupancy. The value is used only to place the baseline in a congested regime |
| D9 | Expect diminishing returns from pooling | L | `Bekker2017`, S1 (gains flatten from 2 to 5 nurses) | Informs H1/H4 expectations, not outcomes |
| D10 | Administrative delay and eligibility restriction for cross-border moves | L (qualitative) + A | `Sommer2022` (complex transfer regulations) | Delay distributions and eligibility probabilities are purely illustrative |
| D11 | Urgent patients ineligible for cross-border admission (A4) | A | — | Tested in a sensitivity run |
| D12 | Forecast-aware protection of local capacity (P3) | L | `Dijkstra2023` (safety levels with forecasts), `Bekker2023` | Strongly simplified compared with these sources |
| D13 | Exponential smoothing forecaster | L | `Gardner1985` | Smoothing constant set on development data only |
| D14 | No chance constraints in P2; SAA is future work | L (as contrast) | S2 `LokVisser2025`, `Luedtke2008` | The online epoch decisions lack remaining-LOS information, by design of the information model |
| D15 | Evaluate optimised policies out of sample in a richer simulator | L | S2 (DES validation of the CCP solution) | — |
| D16 | Pre-generated exogenous patient table; CRN across policies | M | `GlassermanYao1992`, STRESS 5.2 | Variance reduction is measured, not assumed |
| D17 | Paired replication-level analysis; bootstrap CIs; Monte Carlo SE | M | `Morris2019` | — |
| D18 | Warm-up by MSER-5 or Welch; replication number by CI precision | M | `Hoad2010warmup`, `Hoad2010reps` | — |
| D19 | V&V plan: traces, degenerate and extreme tests, analytic comparison, internal validity, sensitivity analysis; system declared non-observable | M | S3 `Sargent2011`/`Sargent2013` | No operational validation against a real system is possible |
| D20 | Reporting via STRESS-DES v1.1 | M | S4 `Monks2019` | — |
| D21 | Open, reusable Python model with a sharing statement | M | `Monks2025` (STARS), STRESS 6.1 | Licence to be chosen by the owner |
| D22 | Admission delay as primary outcome | L (context) + A | `Hoot2008` (boarding and bed shortage as crowding causes) | θ = 4 h is illustrative, **not** a clinical standard |
| D23 | No clinical outcome extrapolation | M / scope | Contrast with S1's extrapolation; `Wortel2022` shows transfer effects are clinical-empirical questions | — |
| D24 | Capacities, rates, probabilities and costs | A | — | All synthetic; the calibration rule is fixed in advance (`preliminary_experimental_design.md` §4) |
| D25 | Two hospitals, two aftercare facilities, one bed type | A | `Robinson2008` (simplest adequate model) | — |
| D26 | Analytic benchmark: M/M/c (Erlang C) for the isolated queueing mechanism | M | S3 (comparison to analytic models), `deBruin2010` | Validates only the queueing sub-mechanism |
