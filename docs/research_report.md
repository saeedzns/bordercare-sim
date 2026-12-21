# BorderCare-Sim: Stochastic Simulation and Optimisation of Cross-Border Healthcare Capacity

*Research report of an independent, AI-assisted research prototype. Not
peer-reviewed. All data are synthetic; all hospitals, regions and patients are
fictional.*

## Abstract

**Background.** Neighbouring regions could pool hospital and aftercare
capacity across a national border. Whether and when this improves timely
access is unclear, and pooling may shift burdens between regions.

**Methods.** We built a synthetic stochastic discrete-event simulation of
two fictional regions, each with one acute hospital and one aftercare
facility. Patients waiting for aftercare block hospital beds. Four hourly
allocation policies were compared:
- P0: independent regional greedy;
- P1: collaborative greedy;
- P2: a collaborative lexicographic MILP;
- P3: P2 with forecast-based protection of local beds.

They were evaluated in 10 scenarios with 300 replications each, under common
random numbers and a protocol frozen with checksums. The frozen protocol was
not reviewed by the project owner. The primary outcome was the share of
patients whose admission is delayed by more than 4 h. Thirty paired
confirmatory comparisons were classified against a 2-percentage-point
relevance margin using Bonferroni-adjusted bootstrap intervals.

**Results.** All 12 000 runs completed.
- Collaboration (P1 vs P0) reduced the primary outcome by 8.5–13.5 pp in 5
  of 10 scenarios.
- It was within ±2 pp when both regions lacked aftercare capacity.
- Contrary to the pre-declared hypothesis, it raised the outcome by 3.3 pp
  [1.2, 5.5] in a one-sided demand surge, while reducing mean waiting time by
  49 h. The receiving region's own patients carried the loss (+22.6 pp).
- In one scenario, an aggregate improvement of 8.5 pp concealed a 27.6 pp
  deterioration for one region.
- The MILP improved on the greedy rule by less than 2 pp, except under severe
  aftercare shortage (2.3–2.4 pp). Sensitivity analyses showed this gain
  depends on how the objective is structured.
- Forecast-based protection had no measurable effect.

**Conclusions.** In this synthetic model, the benefit of cross-border pooling
depends on where spare capacity exists, on transfer delays, and on which
access measure and which region one looks at. The study is a methodological
demonstration. It is not evidence about any real health system, and it
supports no operational recommendation.

## 1. Introduction

Hospitals in neighbouring regions face uncertain, time-varying demand with
finite beds. Part of their capacity is lost when patients who are ready for
discharge wait for aftercare (delayed discharge or "bed-blocking";
Landeiro et al. 2019 `[L: Landeiro2019]`; Rojas-García et al. 2018
`[L: RojasGarcia2018]`). Across a national border, regions could in principle
pool capacity: a patient from a congested region could be admitted in the
neighbouring region, or a discharge-ready patient could be placed in the
neighbour's aftercare facility. Pandemic-era experience in the Euregio
Meuse-Rhine suggests such pooling faces administrative obstacles and
cross-national differences (Sommer et al. 2022 `[L: Sommer2022]`; Mesotten
et al. 2022 `[L: Mesotten2022]`). We found no peer-reviewed quantification of
routine cross-border inpatient flows for the Netherlands–Germany border
(`docs/literature_review.md` §2.3).

This project does **not** study a real border region. It builds a small,
fully synthetic and transparent model to ask under which *model* conditions
cross-border collaboration improves timely access, and when it does not. The
question is answered by stochastic discrete-event simulation (DES) with
embedded allocation policies. The policies range from independent planning to
a mixed-integer linear program (MILP). They are compared under a protocol
frozen before evaluation and analysed with paired, multiplicity-aware
statistics. The contribution is methodological care in a synthetic setting:
- a verified model;
- fair comparisons under common random numbers;
- reporting of negative and inconclusive findings.

It is not a new algorithm, and it gives no evidence about any real health
system.

## 2. Related work

**Simulation with embedded optimisation.** The closest methodological
template is Leeftink et al. (2025) `[L: Leeftink2025]`. They embed an integer
program at fixed decision epochs in a DES of a Dutch neonatal network, with a
prioritised weighted objective and a reject or defer option. We adopt the same
structure, *optimisation embedded in a simulation*, for patients rather than
staff. In the sense of Fu (2002) and Amaran et al. (2016) this is distinct
from "simulation optimisation" of design parameters
(`[L: Fu2002]`, `[L: Amaran2016]`). Lok-Visser et al. (2025)
`[L: LokVisser2025]` illustrate optimisation under demand uncertainty
evaluated by simulation.

**Patient flow, occupancy and pooling.** Stochastic models show that risk
rises at high mean occupancy (Bagust et al. 1999 `[L: Bagust1999]`). Small
units cannot sustain uniform occupancy targets (de Bruin et al. 2010
`[L: deBruin2010]`). Pooling gains diminish once a little flexibility exists
(Bekker et al. 2017 `[L: Bekker2017]`). Bed-blocking has been modelled as
blocking in queueing networks (El-Darzi et al. 1998 `[L: ElDarzi1998]`;
Koizumi et al. 2005 `[L: Koizumi2005]`; Rashwan et al. 2015 `[L: Rashwan2015]`).

**Inter-hospital allocation and forecasting.** Dijkstra et al. (2023)
`[L: Dijkstra2023]` combine occupancy forecasts and stochastic programming
for regional patient distribution in the Netherlands. Bekker et al. (2023)
`[L: Bekker2023]` describe the forecasting behind such decisions. Mehrotra
et al. (2020) `[L: Mehrotra2020]` show the value of sharing resources whose
demand peaks at different times. Our P3 is a deliberately simple,
transparent forecast-aware rule. It is not a replica of these systems.

**Inputs and methodology.** Arrivals follow a non-homogeneous Poisson process
with day-level variation (Kim & Whitt 2014 `[L: KimWhitt2014]`). LOS is
lognormal or gamma (Marazzi et al. 1998 `[L: Marazzi1998]`). V&V follows
the four-component framing of Sargent (2011) `[L: Sargent2011]`. The 2013
journal version `[L: Sargent2013]` was read only as an abstract. Reporting
follows the STRESS-DES v1.1 checklist (Monks et al. 2019 `[L: Monks2019]`;
the checklist was read in full and the paper as an abstract only). Warm-up and replication choices follow Hoad et al.
(2010a, b) `[L: Hoad2010warmup]` `[L: Hoad2010reps]`. Monte Carlo error
reporting follows Morris et al. (2019) `[L: Morris2019]`. The CRN rationale
follows Glasserman & Yao (1992) `[L: GlassermanYao1992]`.

Within our targeted search we did not find a DES-plus-MILP study combining
cross-border admission with aftercare-induced blocking. This is not evidence
that none exists, and no novelty is claimed. The full review and source
register are in `docs/literature_review.md` and `docs/source_register.md`.
The register also records which sources were read in full and which only as
abstracts.

## 3. Research questions

The primary question (RQ1) asks: when does coordinated cross-border allocation
(P1) improve timely access relative to independent planning (P0)? The
secondary questions are:
- RQ2: the value of a MILP over a greedy heuristic;
- RQ3: aftercare bottlenecks;
- RQ4: surges and correlated stress;
- RQ5: transfer delays and eligibility restrictions;
- RQ6: distributional effects;
- RQ7: forecast-aware allocation.

Hypotheses H1–H7 and their non-support conditions were fixed before any
results (`docs/research_questions.md`).

The **primary outcome** Y is the share of cohort patients whose admission
delay exceeds θ = 4 h. Admission delay runs from arrival to physical arrival
at a bed, including travel and administrative delay. θ is illustrative and is
not a clinical standard. Unadmitted patients count as delayed. Comparisons
use paired differences Δ = Y(new) − Y(reference) with a relevance threshold
of δ = 2 percentage points (pp).

## 4. Conceptual simulation model

The network is two fictional regions (NL, DE). Each has one acute hospital
(60 and 80 staffed beds) and one aftercare facility (34 and 45 places).
- **Arrivals.** Patients arrive as a non-homogeneous Poisson process (10.2
  and 13.6 per day on average) with a diurnal profile and AR(1) day-level
  noise, correlated between regions (ρ = 0.3).
- **Patient attributes.**
  - 30% are urgent;
  - 70% of standard patients are eligible for cross-border admission, and
    urgent patients never are (assumption A4);
  - 25% need aftercare, and 60% of those may use aftercare across the border;
  - hospital LOS is lognormal (mean 5 days, CV 0.9);
  - aftercare LOS is gamma (mean 12 days, shape 2).
- **Allocation.** Every hour a policy assigns waiting patients to free beds
  and blocking patients to free aftercare places.
- **Transfers.** A non-home admission takes 90 min nominal travel (lognormal
  multiplier, CV 0.3) plus an exponential administrative delay (mean 1 h).
  The bed is reserved during transit.
- **Bed-blocking.** A patient needing aftercare keeps the hospital bed until
  placed.

All patient attributes are generated before the simulation from keyed random
streams. All policies therefore face identical patients: common random
numbers. Policies see only current, observable state. Assumptions A1–A9 and
their expected direction of bias are listed in `docs/conceptual_model.md` §9.

## 5. Mathematical optimisation

At each epoch P2 solves a binary program:
- variables `x_ih` (admit waiting patient i to hospital h) and `y_ja` (place
  blocking patient j in aftercare a), defined only on eligible edges;
- one assignment per patient;
- aftercare capacity;
- hospital capacity including beds freed by same-epoch aftercare departures,
  with an overflow-safe form after capacity reductions.

The objective is lexicographic: L1 number admitted > L2 priority score (urgent
first, then waited longer) > L3 aftercare placements > L4 non-home allocations
> L5 nominal travel minutes. P3 adds a protection constraint (C7): non-home
admissions into a hospital may not reduce its free beds below a forecast of
net local-only demand over the next 12 hours. The forecast is exponentially
smoothed daily counts with an hour-of-day profile, minus forecast releases.

The implementation (`src/bordercare/optimization.py`) uses `scipy.optimize.milp`
(`[L: SciPy2020]`) with the HiGHS solver (`[L: HuangfuHall2018]`). It uses three
exact reductions:
- candidate truncation by an exchange argument;
- exact integer-weight merging of adjacent levels;
- shortcuts for trivial epochs.

All three are verified against untruncated, unmerged solves and against
exhaustive enumeration. Any non-optimal solver status falls back to P1 for
that epoch. The full formulation is in `docs/mathematical_formulation.md`. A
worked example in which P1 admits one patient and P2 admits two is on
dashboard page 4.

## 6. Experimental design

There are ten scenarios: baseline; demand +15%; one-sided NL surge ×1.5;
correlated surge ×1.4; asymmetric demand; NL hospital capacity −20%; aftercare
capacity −25%; doubled transfer and administrative delays; restricted
eligibility; and combined stress. Surges and the hospital capacity reduction
apply to observation days 20–50; the aftercare reduction applies throughout. An input-only offered-load calculation shows that
S02, S07 and S10 overload aftercare by design (ρ ≈ 1.04, 1.19 and 1.35).
Their absolute outcome levels depend on run length.

Each run uses:
- a 90-day warm-up from empty (MSER-5 on development data);
- a 90-day cohort window;
- a 30-day follow-up.

There are **300 replications** per scenario × policy (evaluation master seed
90000001), for 12 000 runs. N was set by the pre-declared precision rule from
development variance (`docs/development_report.md`).

The confirmatory family is P1−P0, P2−P1 and P3−P2 on Y in all ten scenarios
(m = 30). Each comparison is classified with Bonferroni-adjusted percentile
bootstrap intervals (level 1 − 0.05/30, B = 10 000) against δ = 2 pp:
- relevant improvement;
- detectable but below relevance;
- negligible (equivalent);
- relevant deterioration;
- inconclusive.

Holm-adjusted paired t-tests and t-intervals are reported alongside.
Everything else is exploratory, with unadjusted 95% intervals. The protocol
was frozen with SHA-256 checksums before any evaluation seed was used
(`docs/experiment_protocol.md`, `results/frozen/FREEZE.json`). **The project
owner did not review the protocol before it was frozen.**

## 7. Verification and validation

Verification evidence is in `docs/verification_and_validation.md` (§2).
- **Simulation.** Conservation and counter invariants are checked at every
  epoch of every run. Unit and integration tests cover the event logic,
  eligibility, timing identities, blocking and capacity reductions.
- **Analytical benchmark.** An M/M/c reduction matches Erlang C and the
  priority-queue formula in all ten compared quantities.
- **Optimisation.** The MILP equals exhaustive enumeration on 60 random
  instances. Truncation and merging are exact on 80 further instances.
  Shortcuts and fallback are verified, and a leakage test shows that decisions
  never depend on unobservable future information.
- **Evaluation integrity.** All 12 000 runs completed with 0 failures and 0 retries, with
  invariant checks active in every run. `scripts/verify_frozen.py` confirms
  the SHA-256 manifests, the frozen inputs and a complete grid with matching
  configuration hashes. `scripts/reproduce.py --quick` re-executed 10
  scenario × replication tasks (40 runs) and obtained identical values for
  every non-timing metric. The full 12 000-run reproduction (`--full`) was
  not run. `reproduce.py --analysis` exposed one analysis-only defect, a
  process-randomised bootstrap seed affecting 8 exploratory interval limits.
  It was corrected as a documented, versioned correction (C1, analysis v1.1;
  `docs/corrections.md`), and the original v1.0 tables are kept. After the
  correction, re-analysis reproduces every table and figure byte for byte.

There is **no empirical validation**: the parameters are synthetic and no
real system is represented. Face validity follows from mechanisms established
in the literature (bed-blocking as queueing-network blocking; pooling gains).
Domain-expert review was not obtained.

## 8. Results

All numbers in this section are computed from
`results/frozen/raw_results.csv` by `scripts/analyse_results.py`. They come from
the corrected analysis tables in `results/frozen/analysis_v1.1/` (see
`docs/corrections.md`; the correction changed only 8 exploratory interval
limits). Effects are paired differences in percentage points (pp); negative
means fewer delayed admissions. These are **properties of a synthetic model**.

### 8.1 Run completion

All 12 000 evaluation runs completed:
- 0 failures, 0 retries, 0 excluded replications;
- wall-clock time 6.0 h on 4 worker processes.

In P2 and P3 the solver always returned an optimal solution (MIP gap 0). There
were no time-outs and no fallbacks to P1. Solve times:
- mean per non-trivial epoch: 2.3–8.4 ms, depending on scenario;
- largest single solve: 0.11 s;
- largest model in any epoch of any run: 87 variables.

### 8.2 Primary outcome by scenario (Figure 1)

Y is the share of the 90-day cohort with admission delay > 4 h (mean over 300
replications, 95% t-interval, %):

| Scenario | P0 | P1 | P2 | P3 |
|---|---|---|---|---|
| S01 Baseline | 21.5 [19.9, 23.2] | 9.6 [8.2, 10.9] | 9.2 [7.9, 10.5] | 9.2 [7.9, 10.5] |
| S02 Demand +15% | 73.8 [73.2, 74.5] | 74.7 [74.0, 75.5] | 73.2 [72.5, 74.0] | 73.2 [72.5, 74.0] |
| S03 NL surge | 40.9 [39.7, 42.1] | 44.2 [42.5, 45.9] | 43.3 [41.7, 45.0] | 43.3 [41.7, 45.0] |
| S04 Correlated surge | 62.0 [61.3, 62.7] | 60.3 [59.6, 60.9] | 59.3 [58.7, 59.9] | 59.3 [58.7, 59.9] |
| S05 Asymmetric demand | 41.5 [41.3, 41.7] | 33.0 [30.4, 35.6] | 31.9 [29.4, 34.4] | 31.9 [29.4, 34.4] |
| S06 NL capacity −20% | 31.4 [29.9, 32.9] | 17.9 [16.3, 19.6] | 17.5 [15.9, 19.1] | 17.5 [15.9, 19.1] |
| S07 Aftercare −25% | 79.1 [78.7, 79.6] | 80.1 [79.9, 80.4] | 77.8 [77.5, 78.0] | 77.8 [77.5, 78.0] |
| S08 Transfer delays | 21.5 [19.9, 23.2] | 12.9 [11.4, 14.5] | 12.2 [10.8, 13.6] | 12.2 [10.8, 13.6] |
| S09 Restricted eligibility | 21.5 [19.9, 23.2] | 11.2 [9.8, 12.5] | 11.0 [9.6, 12.3] | 10.9 [9.6, 12.3] |
| S10 Combined stress | 80.9 [80.6, 81.2] | 81.6 [81.4, 81.8] | 79.3 [79.1, 79.5] | 79.3 [79.0, 79.5] |

The P0 rows of S01, S08 and S09 are identical. This is a design check, not a
coincidence: P0 never uses cross-border options, and the scenarios share
common random numbers. The overloaded scenarios (S02, S07, S10) have Y of
73–82% under every policy.

### 8.3 Confirmatory comparisons (Figure 2)

The 30 comparisons and their classifications, using Bonferroni-adjusted
bootstrap CIs and δ = 2 pp, are in
`results/frozen/analysis_v1.1/confirmatory_Y.csv` and the statistical report.
Summary:

| Comparison | Relevant improvement | Detectable, below δ | Negligible (equivalent) | Inconclusive | Relevant deterioration |
|---|---|---|---|---|---|
| P1−P0 | S01, S05, S06, S08, S09 | – | S02, S07, S10 | S03, S04 | – |
| P2−P1 | S07, S10 | S01–S06, S08, S09 | – | – | – |
| P3−P2 | – | – | all ten | – | – |

The bootstrap and t-interval classifications agree in all 30 comparisons.

### 8.4 Hypotheses

**H1 (RQ1, confirmatory): partly supported, and contradicted in S03.**
- P1 improved Y by more than δ in S05 (−8.5 pp, adjusted CI [−12.4, −4.5])
  and S06 (−13.5 pp [−15.2, −11.9]).
- In the baseline the improvement was larger than anticipated: −11.9 pp
  [−13.6, −10.3].
- In **S03 (one-sided NL surge), a scenario where H1 predicted a relevant
  improvement, P1 increased Y by +3.3 pp [+1.2, +5.5].** The class is
  "inconclusive" only because the interval does not lie wholly above +δ.
  Under the pre-declared rule, H1 is therefore not supported for S03.
- In S04 (correlated surge) the effect was −1.7 pp [−2.5, −1.0]
  (inconclusive), consistent with the expected limit.
- In the three overloaded scenarios, P1 was equivalent to P0 within ±δ. Its
  intervals nevertheless lie above zero in S07 (+1.0 [+0.4, +1.7]) and S10
  (+0.7 [+0.3, +1.0]). These are small but detectable deteriorations, which
  the "negligible" class does not by itself convey.

**S03 is not a uniform deterioration.** Exploratory secondary outcomes (95%
CIs, unadjusted) show that P1 cut the mean censored waiting time in S03 from
78.4 h to 29.6 h (−48.9 h [−51.6, −46.2]) and the 90th percentile from 334 h
to 86 h. It nonetheless raised the share delayed > 4 h. The 2-hour and 8-hour
thresholds point the same way, but more weakly at 8 h:
- Y_θ=2h: +5.5 pp [+4.2, +6.9];
- Y_θ=8h: +2.1 pp [+0.7, +3.5].

Regionally, NL patients gained −18.5 pp, while DE patients lost +22.6 pp
[+20.8, +24.5] (Figure 3). One reading consistent with these numbers (it was
not isolated by a dedicated experiment): in this model, pooling during a
one-sided surge turned a few very long NL waits into many moderate waits,
spread over both regions. Cross-border admissions also add 90 min of nominal
travel and an administrative delay (mean 1 h), and both count towards the
4-hour threshold. **Whether that counts as an improvement depends on the outcome
measure.** The pre-declared primary measure says it does not. Similar pairs
(Y slightly up, mean wait strongly down) occur in S02 (+0.9 pp; −40.3 h) and
S07 (+1.0 pp; −6.3 h). In S10 both measures worsen under P1: mean wait
+17.5 h, and 22.7 more patients unadmitted at the end of the run.

**H2 (RQ2, P2 vs P1): small effects, relevant only in the aftercare-overloaded
scenarios.**
- P2 had lower Y than P1 in all ten scenarios.
- The difference exceeded δ only in S07 (−2.4 pp [−2.6, −2.2]) and S10
  (−2.3 pp [−2.5, −2.1]).
- In S09, where H2 expected the largest benefit, it was −0.2 pp
  [−0.4, −0.1], below relevance.
- P2 made fewer non-home admissions than P1 in every scenario, for example
  S10: 9.5% versus 20.0% of admissions.
- In S07 and S10, P2 recovered the small P1 deterioration: P2−P0 in S07 is
  −1.4 pp, and in S10 −1.6 pp.

**H3 (RQ3, exploratory): increase supported, mitigation not supported.**
- Reducing aftercare capacity (S07 vs S01) raised bed-blocking under P0 by
  36 662 hours per 1000 cohort patients [36 100, 37 210] and Y by 57.6 pp
  [56.1, 59.2]. Every policy showed the same direction.
- Collaboration did not mitigate this. The P1−P0 effect in S07 is
  12.9 pp [11.9, 14.0] *less favourable* than in S01. Bed-blocking under P1
  was 572 h/1000 higher than under P0 in S07 [421, 735].
- A plausible explanation, not isolated experimentally: when both aftercare
  facilities are overloaded, cross-border placement cannot create aftercare
  capacity, and cross-border admissions add transfer delay.

**H4 (RQ4, exploratory): partly supported.**
- The P1 benefit was larger in S05 and S06 than in S04. Contrasts against
  S04: −6.8 pp [−9.3, −4.1] and −11.8 pp [−12.8, −10.8].
- It was smaller in S10 (+2.4 pp [+1.9, +2.9] relative to S04).
- It was **not** larger in S03 than in S04: +5.0 pp [+3.7, +6.4], meaning
  less favourable. By the pre-declared criterion, H4 is not supported for S03.

**H5 (RQ5, exploratory): supported.** Both changes reduced the P1 benefit
relative to S01, which was −11.9 pp:
- longer transfer and administrative delays (S08): +3.4 pp [+3.1, +3.6]
  less favourable;
- restricted eligibility (S09): +1.6 pp [+1.5, +1.8] less favourable.

In both, P1 remained a relevant improvement over P0 (S08 −8.6 pp, S09
−10.3 pp).

**H6 (RQ6, exploratory): supported; aggregate gains can conceal regional
losses.** The pre-declared concealment indicator flagged S05 for P1, P2 and
P3 versus P0:
- aggregate improvement of −8.5 to −9.6 pp;
- **DE patients worse by +27.6 pp [+25.2, +30.1]** under P1;
- NL patients better by −43.2 pp.

In S03, DE patients were worse by +22.6 pp. That is not flagged as
"concealment", because the aggregate did not improve. In S06, both regions
gained (DE −2.6 pp, NL −27.7 pp). Regional effects of P1
are shown in Figure 3. Urgent-priority patients improved or were unaffected
in all scenarios except S07 and S10, where they were worse by +0.5–0.6 pp.

**H7 (RQ7, P3 vs P2): not supported.**
- P3 was equivalent to P2 in all ten scenarios. Every adjusted interval lies
  within ±0.2 pp, far inside ±δ.
- Exploratory subgroup effects were all below 0.12 pp in absolute value,
  including local-only (ineligible) patients.
- Protection was active in about 209–601 hourly epochs per run (1601 in S09)
  out of 5040.
- The forecast MAE was 1.44–1.81 arrivals per 12 h, against a mean of about
  3.3.
- Protection rarely changed a decision. In this model, forecast-based
  protection with these settings added computation without a measurable
  effect.

### 8.5 Secondary outcomes (Figures 4, 5 and 7)

- **Bed-blocking.** P1 reduced bed-blocking relative to P0 in every scenario
  except S07, where it increased. In S05 the 95% CI includes 0.
- **Waiting times.** Mean censored waiting time fell under P1 in nine of ten
  scenarios. The exception is S10: +17.5 h [+15.7, +19.2].
- **Non-home admissions.** The share of admissions outside the home region
  was 3–21% under P1 and 3–17% under P2/P3. P0 has none, by construction.

### 8.6 Threshold sensitivity (pre-declared secondary metrics)

With θ = 2 h and θ = 8 h, the P1−P0 directions match the primary θ = 4 h in
every scenario. Every effect keeps its sign. The S03 deterioration shrinks as
θ grows: +5.5, then +3.3, then +2.1 pp. This is consistent with §8.4: pooling
removes long waits and adds short ones. The P2−P1 effects are negative at all three thresholds. The P3−P2
effects stay below 0.1 pp in absolute value at all three.

### 8.7 Sensitivity analyses (exploratory)

There are nine pre-declared variants. Each has 30 replications with a separate
master seed, 31000001, and each ran after the evaluation. Full tables are in
`results/sensitivity/sensitivity_report.md`. All 2 190 runs completed without
failure. With only 30 replications, the intervals are wide: about ±4 pp for
P1−P0. The variants' `run_metadata.json` files record a "dirty" working tree
and several commits, because documentation and analysis tools were committed
while the variants ran. `git diff` shows no change to `src/`, `configs/` or
`scripts/run_experiments.py` between the evaluation and the end of the
sensitivity runs.

- **Decision epoch 0.5 h or 2 h.**
  - With a 0.5 h epoch, the P1−P0, P2−P1 and P3−P2 effects in S01, S03 and
    S05 have the same sign as in the frozen evaluation and similar size.
  - With a 2 h epoch, the S05 benefit of P1 is smaller (−4.8 pp
    [−12.0, +2.5]), and its interval includes 0.
  - The S03 point estimates stay adverse: +3.7 and +4.6 pp.
- **Hospital LOS variability ±30%.** Same signs and similar sizes as the frozen
  estimates in S01 and S03.
- **Urgent patients cross-border eligible (relaxing A4).** The estimates are
  close to the frozen ones: S01 −13.8 pp, S03 +3.2 pp, S05 −8.1 pp.
  Assumption A4 does not drive the main pattern.
- **P2 with a single weighted objective instead of the lexicographic
  hierarchy.** The non-home penalty is 0.25 or 0.75 of an admission. **The
  RQ2 results depend on this choice:**
  - In S03, weighted P2 beat P1 by −3.8 pp [−4.5, −3.1] (penalty 0.25) and
    −3.3 pp [−4.0, −2.5] (penalty 0.75). It made far fewer cross-border
    admissions than P1: 4.8% versus 15.0% of admissions. The frozen
    lexicographic estimate is −0.9 pp.
  - In S10, the weighted P2 almost stopped admitting across the border
    (≤ 0.1%) and had no advantage over P1: −0.04 pp [−0.4, +0.3]. The frozen
    lexicographic estimate is −2.3 pp.
  - The frozen conclusion "optimisation helps by more than δ only under
    aftercare shortage" is therefore specific to the lexicographic objective.
    The S03 result also suggests that using cross-border admissions more
    selectively can avoid part of the S03 deterioration. This is consistent
    with the transfer-delay explanation in §8.4.
- **P3 forecast horizon 6 h or 24 h.**
  - P3−P2 stayed within ±0.1 pp.
  - With a 24 h horizon, protection was active in about 196 epochs per run
    but never changed a decision: P3 equalled P2 exactly.
  - The null result for RQ7 is not specific to the 12 h horizon.
- **Threshold θ = 2 h or 8 h.** See §8.6. These use the frozen runs.

## 9. Statistical analysis

- **Pairing and CRN.** Policies within a replication share one pre-generated
  patient table. For P1−P0, the variance of paired differences was 0.19–0.59
  times the variance under independent sampling, except S05 (0.93). For P2−P1
  and P3−P2 the ratio was ≤ 0.17. Pairing therefore shortened the intervals
  substantially (`crn_efficiency.csv`).
- **Precision.** The Monte Carlo standard error of the mean paired difference
  was ≤ 0.68 pp for P1−P0, except S05 (1.26 pp), and ≤ 0.08 pp for P2−P1.
  Every interval half-width is well below δ = 2 pp, except P1−P0 in S05: its
  adjusted CI [−12.4, −4.5] is wide, but still lies wholly below −δ.
- **Robustness of the interval method.** The Bonferroni-adjusted percentile
  bootstrap and the adjusted t-interval give the same classification in all
  30 confirmatory comparisons. BCa intervals are stored alongside.
- **Multiplicity.** After Holm adjustment over m = 30, the P1−P0 and P2−P1
  comparisons have p < 0.05, except P1−P0 in S02 (p = 0.07). No P3−P2
  comparison does: the smallest adjusted p is 0.42.
  - Statistical significance is not the decision criterion: the relevance
    classification against δ is.
  - Several "significant" effects are practically negligible. Examples are
    P1−P0 in S07 and S10, and most P2−P1 effects.
- **Exploratory analyses** use unadjusted 95% intervals. They include
  subgroups, secondary outcomes, scenario contrasts (paired by replication
  across scenarios), the concealment indicator and the θ variants. Read them
  as descriptive. There are more than 1000 exploratory intervals (17 metrics ×
  6 comparisons × 10 scenarios), so many would exclude zero by chance alone.
- **Warm-up and run length.** The 90-day warm-up was chosen on development
  data (MSER-5, queue-slope check). In the overloaded scenarios S02, S07 and
  S10, queues are not stationary, so absolute levels there depend on run
  length (§11). Their between-policy differences are read as differences
  within a 90-day window.
- **Failed runs.** None. The pre-declared rule (exclude a failed
  scenario × replication for all policies) was therefore not used
  (`excluded_replications.csv` is empty).

## 10. Discussion

**What the model suggests.** In this synthetic two-region network, letting
the allocation rule use the neighbour's hospital and aftercare beds (P1)
reduced the share of patients waiting more than 4 hours by 8–14 pp in five of
ten scenarios. These were scenarios where one region had spare capacity, or
where capacity was moderately loaded on both sides. When both regions were
structurally short of aftercare (S02, S07, S10), pooling did not help on the
primary measure. Its effect was within ±2 pp, with small detectable
deteriorations. That matches basic queueing intuition: pooling redistributes
capacity but does not create it.

**The most informative result is the one that went against the hypothesis.**
In the one-sided surge (S03), pooling raised the 4-hour delay share by 3.3 pp
while cutting mean waiting time by 49 h. The receiving region's own patients
bore the cost: DE delays > 4 h rose by 23 pp. A similar but formally
"concealed" pattern appears in S05. Which measure matters (a threshold share,
a mean, a tail percentile, or a regional gap) is a value judgement, and this
study cannot make it. The model shows that the judgement changes the
conclusion. Any real evaluation of cross-border pooling should report regional
and threshold-sensitive outcomes, not one aggregate.

**Optimisation versus heuristic.** The lexicographic MILP (P2) was never
worse than the greedy rule (P1) on Y, and it made far fewer non-home
admissions. Its benefit on Y exceeded δ only in S07 and S10, the two
scenarios with the most severe aftercare shortage, by about 2.3–2.4 pp. In this small network, a sensible priority
heuristic captured most of what optimisation could achieve per epoch. The
mechanism was not isolated. In S07, P2 also had less bed-blocking than P1
(−471 h per 1000 patients) and fewer non-home admissions (15.0% versus
21.4%). The size of the gain depends on the objective, though (§8.7). A single
weighted objective gave a larger gain than the lexicographic one in S03 and
none in S10, mainly by admitting across the border far less often. "The
value of optimisation" therefore depends on what is being optimised, and the
pre-declared lexicographic hierarchy is one choice among several.
Per-epoch solve times were milliseconds, so computation is not a
barrier at this scale. That would need re-checking for larger networks.

**Forecast-aware protection.** P3 had no measurable effect. This could mean
that protection is unhelpful in this setting. It could equally reflect design
choices that were not tuned on outcomes, by intention: the 12-hour horizon,
the forecast quality (MAE about 1.5 arrivals per 12 h against a mean of
about 3.3), and the protection rule. The 6-hour and 24-hour horizon variants (§8.7) were also null,
but forecast quality and the form of the protection rule were not varied. We therefore conclude
only that *this* P3 specification did not matter here.

**Relation to the literature.** The direction of the findings matches
established mechanisms:
- bed-blocking dominates delays when aftercare is short (`[L: ElDarzi1998]`,
  `[L: Koizumi2005]`, `[L: Rashwan2015]`);
- sharing resources helps most when the entities' demand peaks at different
  times (`[L: Mehrotra2020]`, abstract);
- Dijkstra et al. (2023) `[L: Dijkstra2023]` build fairness explicitly into
  dynamic balancing of patients across hospitals. Our S03 and S05 results
  illustrate why such distributional criteria matter.

We make no claim of novelty beyond the combination and the transparent,
pre-registered-style protocol of a synthetic study. We also make no claim
that the numbers transfer to any real border region.

**What would be needed for practical relevance.** Every parameter here is
illustrative:
- real arrival, length-of-stay and aftercare data;
- legal and administrative constraints on cross-border admission;
- patient preferences and travel burden;
- domain-expert review.

Without these, the results show what *can* happen in a plausible model. They
do not show what *would* happen anywhere. They support no recommendation for
or against any real collaboration.

## 11. Limitations

These limitations are stated as plainly as possible. Several of them could change the conclusions.

1. **Synthetic parameters, no empirical validation.** Every number is an
   illustrative assumption. Effect sizes depend on these choices (occupancy
   around 0.85–0.9, eligibility shares, travel times). No statement about real
   hospitals, regions or patients follows from this study. The system is
   non-observable in Sargent's sense, so operational validity cannot be
   established.
2. **No clinical outcomes.** Y is an access metric with an illustrative
   threshold. Delays are not linked to harm, and transfers are not linked to
   risk, continuity of care, family burden or patient preference. A shorter
   delay obtained by a cross-border transfer is not necessarily better care.
3. **Simplified structure.**
   - two regions with one hospital and one aftercare facility each;
   - one generic bed type;
   - no ward, specialty or staffing constraints;
   - no reneging or diversion outside the network (A1);
   - LOS independent of the treating hospital (A2);
   - urgent patients never transferred (A4; a sensitivity variant relaxes
     this);
   - perfect knowledge of current occupancy;
   - deterministic eligibility, fixed at arrival.
4. **Overloaded stress scenarios.** S02, S07 and S10 have aftercare offered
   load above capacity. Their absolute outcome levels reflect a growing
   backlog and depend on run length. They are informative only as relative
   comparisons under structural overload.
5. **Policy scope.** All policies are myopic or near-myopic, and P2 optimises
   only the current epoch. P3's forecast is deliberately simple, and its
   protection levels depend on a 12-hour horizon that was not tuned. Better
   forecast-based or stochastic-programming policies (for example Dijkstra et
   al. 2023) could behave differently.
6. **Statistical scope.**
   - Confirmatory conclusions cover only the 30 pre-declared comparisons on Y.
   - Subgroup, secondary-metric and sensitivity results are exploratory and
     unadjusted.
   - The pre-registered classification has no category for statistically
     detectable deteriorations smaller than δ, which the scheme labels
     "negligible". Holm-adjusted p-values are therefore reported alongside.
   - Sensitivity variants use 30 replications only.
7. **Governance.**
   - The research design, protocol and analysis plan were produced with AI
     assistance.
   - They were frozen and executed **without review by the project owner or
     any domain expert**, despite the project specification asking for owner
     approval before evaluation.
   - Literature coverage was a targeted search. Several sources were read
     only as abstracts (`docs/source_register.md`).
8. **Hardware-dependent runtimes.** Solver times are reported for one machine
   and are not a performance claim.
9. **The conclusion depends on the outcome measure.** In S03 (and, more
   weakly, S02 and S07), the pre-declared primary measure and the mean or
   tail waiting time point in opposite directions.
   - The primary measure is the share delayed > 4 h.
   - The confirmatory conclusion follows Y, as pre-declared.
   - The waiting-time results are exploratory and do not override it.
   - Neither measure is "correct". A real assessment would need stakeholders
     to decide which access criterion matters.
10. **Partial reproduction.** Only 40 of the 12 000 evaluation runs were
    re-executed (`reproduce.py --quick`). Determinism of the full set is
    supported by design (pre-generated input tables, no random draws inside
    the simulator) and by the tests, but it was not checked run by run.

## 12. Future work

- Obtain owner and domain-expert review of the conceptual model, scenarios
  and outcome definitions. Re-run the frozen design as a confirmatory
  replication, or pre-register a revised one.
- If real, governed and anonymised aggregate data become available, calibrate
  and validate the arrival, LOS and aftercare processes. That would require
  ethical and data-protection approval. No such data were used here.
- Add clinically meaningful outcome proxies only with clinical input, and
  model transfer burden and risk explicitly.
- Study non-myopic policies: rolling-horizon or stochastic programming with
  forecast scenarios, and admission control that reserves capacity for
  non-transferable patients. Compare them with the transparent rules studied
  here.
- Extend the network (more hospitals, several bed types, staff constraints),
  and analyse which structural assumptions drive the conclusions.
- Replace the fixed classification scheme with an equivalence-testing
  framework that also separates small detectable deteriorations.

## 13. References

Each entry gives the citation key used in the text. Access level (full text or abstract only) for every source is recorded in [`source_register.md`](source_register.md); claims in this report rely only on what was actually read.

- `Amaran2016` Amaran, S., Sahinidis, N. V., Sharda, B., & Bury, S. J. (2016). Simulation optimization: a review of algorithms and applications. *Annals of Operations Research*, 240(1), 351–380 (online 2015). https://doi.org/10.1007/s10479-015-2019-x
- `Bagust1999` Bagust, A., Place, M., & Posnett, J. W. (1999). Dynamics of bed use in accommodating emergency admissions: stochastic simulation model. *BMJ*, 319(7203), 155–158. https://doi.org/10.1136/bmj.319.7203.155
- `Bekker2017` Bekker, R., Koole, G., & Roubos, D. (2017). Flexible bed allocations for hospital wards. *Health Care Management Science*, 20(4), 453–466 (online 2016). https://doi.org/10.1007/s10729-016-9364-4
- `Bekker2023` Bekker, R., uit het Broek, M., & Koole, G. (2023). Modeling COVID-19 hospital admissions and occupancy in the Netherlands. *European Journal of Operational Research*, 304(1), 207–218. https://doi.org/10.1016/j.ejor.2021.12.044
- `deBruin2010` de Bruin, A. M., Bekker, R., van Zanten, L., & Koole, G. M. (2010). Dimensioning hospital wards using the Erlang loss model. *Annals of Operations Research*, 178(1), 23–43 (online 2009). https://doi.org/10.1007/s10479-009-0647-8
- `Dijkstra2023` Dijkstra, S., Baas, S., Braaksma, A., & Boucherie, R. J. (2023). Dynamic fair balancing of COVID-19 patients over hospitals based on forecasts of bed occupancy. *Omega*, 116, 102801 (online 2022). https://doi.org/10.1016/j.omega.2022.102801
- `ElDarzi1998` El-Darzi, E., Vasilakis, C., Chaussalet, T., & Millard, P. H. (1998). A simulation modelling approach to evaluating length of stay, occupancy, emptiness and bed blocking in a hospital geriatric department. *Health Care Management Science*, 1(2), 143–149. https://doi.org/10.1023/A:1019054921219
- `Fu2002` Fu, M. C. (2002). Optimization for simulation: theory vs. practice. *INFORMS Journal on Computing*, 14(3), 192–215. https://doi.org/10.1287/ijoc.14.3.192.113
- `GlassermanYao1992` Glasserman, P., & Yao, D. D. (1992). Some guidelines and guarantees for common random numbers. *Management Science*, 38(6), 884–908. https://doi.org/10.1287/mnsc.38.6.884
- `Hoad2010reps` Hoad, K., Robinson, S., & Davies, R. (2010). Automated selection of the number of replications for a discrete-event simulation. *Journal of the Operational Research Society*, 61(11), 1632–1644. https://doi.org/10.1057/jors.2009.121
- `Hoad2010warmup` Hoad, K., Robinson, S., & Davies, R. (2010). Automating warm-up length estimation. *Journal of the Operational Research Society*, 61(9), 1389–1403. https://doi.org/10.1057/jors.2009.87
- `HuangfuHall2018` Huangfu, Q., & Hall, J. A. J. (2018). Parallelizing the dual revised simplex method. *Mathematical Programming Computation*, 10(1), 119–142 (online 2017). https://doi.org/10.1007/s12532-017-0130-5
- `KimWhitt2014` Kim, S.-H., & Whitt, W. (2014). Are call center and hospital arrivals well modeled by nonhomogeneous Poisson processes? *Manufacturing & Service Operations Management*, 16(3), 464–480. https://doi.org/10.1287/msom.2014.0490
- `Koizumi2005` Koizumi, N., Kuno, E., & Smith, T. E. (2005). Modeling patient flows using a queuing network with blocking. *Health Care Management Science*, 8(1), 49–60. https://doi.org/10.1007/s10729-005-5216-3
- `Landeiro2019` Landeiro, F., Roberts, K., Gray, A. M., & Leal, J. (2019). Delayed hospital discharges of older patients: a systematic review on prevalence and costs. *The Gerontologist*, 59(2), e86–e97 (online 2017). https://doi.org/10.1093/geront/gnx028
- `Leeftink2025` Leeftink, A. G., Morris, K., Antonius, T. A. J., de Vries, W. B., & Hans, E. W. (2025). Inter-organizational pooling of NICU nurses in the Dutch neonatal network: a simulation-optimization study. *Health Care Management Science*, 28(1), 64–83. https://doi.org/10.1007/s10729-025-09697-8
- `LokVisser2025` Lok-Visser, J., Bos, H., Hans, E. W., & Leeftink, G. (2025). A chance-constrained program for the allocation of nurses in acute home healthcare. *Health Systems*, 14(4), 276–290 (online 26 Feb 2025). https://doi.org/10.1080/20476965.2025.2467643
- `Marazzi1998` Marazzi, A., Paccaud, F., Ruffieux, C., & Beguin, C. (1998). Fitting the distributions of length of stay by parametric models. *Medical Care*, 36(6), 915–927. https://doi.org/10.1097/00005650-199806000-00014
- `Mehrotra2020` Mehrotra, S., Rahimian, H., Barah, M., Luo, F., & Schantz, K. (2020). A model of supply-chain decisions for resource sharing with an application to ventilator allocation to combat COVID-19. *Naval Research Logistics*, 67(5), 303–320. https://doi.org/10.1002/nav.21905
- `Mesotten2022` Mesotten, D., Meijs, D. A. M., van Bussel, B. C. T., et al. (2022). Differences and similarities among COVID-19 patients treated in seven ICUs in three countries within one region: an observational cohort study. *Critical Care Medicine*, 50(4), 595–606 (online 2021). https://doi.org/10.1097/CCM.0000000000005314
- `Monks2019` Monks, T., Currie, C. S. M., Onggo, B. S., Robinson, S., Kunc, M., & Taylor, S. J. E. (2019). Strengthening the reporting of empirical simulation studies: introducing the STRESS guidelines. *Journal of Simulation*, 13(1), 55–67 (online 2018). https://doi.org/10.1080/17477778.2018.1442155 — paper read as abstract only; STRESS-DES v1.1 checklist read in full.
- `Morris2019` Morris, T. P., White, I. R., & Crowther, M. J. (2019). Using simulation studies to evaluate statistical methods. *Statistics in Medicine*, 38(11), 2074–2102. https://doi.org/10.1002/sim.8086
- `Rashwan2015` Rashwan, W., Abo-Hamad, W., & Arisha, A. (2015). A system dynamics view of the acute bed blockage problem in the Irish healthcare system. *European Journal of Operational Research*, 247(1), 276–293. https://doi.org/10.1016/j.ejor.2015.05.043
- `RojasGarcia2018` Rojas-García, A., Turner, S., Pizzo, E., Hudson, E., Thomas, J., & Raine, R. (2018). Impact and experiences of delayed discharge: a mixed-studies systematic review. *Health Expectations*, 21(1), 41–56 (online 2017). https://doi.org/10.1111/hex.12619
- `Sargent2011` Sargent, R. G. (2011). Verification and validation of simulation models. In S. Jain, R. R. Creasey, J. Himmelspach, K. P. White, & M. Fu (Eds.), *Proceedings of the 2011 Winter Simulation Conference* (pp. 183–198). IEEE. https://doi.org/10.1109/WSC.2011.6147750
- `Sargent2013` Sargent, R. G. (2013). Verification and validation of simulation models. *Journal of Simulation*, 7(1), 12–24. https://doi.org/10.1057/jos.2012.20 — read as abstract only.
- `Sommer2022` Sommer, A., Rehbock, C., Vos, C., et al. (2022). Impacts and lessons learned of the first three COVID-19 waves on cross-border collaboration in the field of emergency medical services and interhospital transports in the Euregio-Meuse-Rhine: a qualitative review of expert opinions. *Frontiers in Public Health*, 10, 841013. https://doi.org/10.3389/fpubh.2022.841013
- `SciPy2020` Virtanen, P., Gommers, R., Oliphant, T. E., et al. (2020). SciPy 1.0: fundamental algorithms for scientific computing in Python. *Nature Methods*, 17(3), 261–272. https://doi.org/10.1038/s41592-019-0686-2
