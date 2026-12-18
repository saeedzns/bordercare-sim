# Literature Review

Status: Milestone 0. This is a **targeted** review, not a systematic review.
It was compiled by an AI assistant on 2026-12-18 and has not yet been checked
by the owner. Access levels per source are listed in
`docs/source_register.md`. Statements about abstract-only sources are limited
to what their abstracts say.

**Search scope.** Web search and Crossref, OpenAlex and Europe PMC metadata
queries were used. We did not search bibliographic databases (Scopus, Web of
Science, PubMed) systematically. **No claim of novelty is made.** A gap noted
below means only "not found in this targeted search".

---

## 1. Primary sources

### 1.1 Simulation with embedded optimisation in a healthcare network (S1)

Leeftink et al. (2025) is the closest structural precedent. They build a
discrete-event simulation (DES) of the nine Dutch NICUs. At every 8-hour
shift change, the DES calls an integer linear program (ILP) that jointly:
- assigns waiting patients (held in temporary "overbeds") to a NICU, or
  rejects them (treatment abroad); and
- assigns a pool of flexible nurses to locations.

The objective is a weighted sum whose weights (1; 1000; 1; 5·10⁶; 5·10⁴)
implement a stated priority order: understaffing, then rejections, then
non-primary treatment, then distance. Patients and staff move only at shift
changes. The authors justify this as giving a system-wide view, and list
online, on-arrival allocation as future work.

The design lessons we adopt are:
1. decision epochs at which the simulator hands a state snapshot to an
   integer program;
2. an explicit option to *not* place a patient (rejection or deferral);
3. a hierarchical objective; and
4. treating the length of stay as independent of where a patient is treated.

Methodological weaknesses we try to address:
- 10 replications;
- confidence intervals per configuration, without paired comparisons,
  common random numbers or multiplicity control;
- validation by historical comparison and expert discussion only;
- code available only on request.

The paper also extrapolates the reduction in transports to prevented
intraventricular haemorrhages. Our project deliberately makes **no** clinical
extrapolation of this kind.

### 1.2 Optimisation under uncertainty with simulation-based evaluation (S2)

Lok-Visser et al. (2025) define the *acute care team location problem* for
home healthcare.
- The single-location version is a chance-constrained integer program on the
  maximum concurrent Poisson demand per time slot. It is solved exactly by
  enumeration.
- The multi-location version is solved by sample average approximation (SAA)
  with 100 demand scenarios. The chance constraint is reformulated with
  binary scenario-violation indicators and big-M constraints
  (`Σ_s γ_js ≤ |S| α_j`).
- The single-location solutions are then evaluated in a separate DES with
  stochastic service and travel times, 20 runs of 700 days, and 95% CIs.

Two lessons follow for our project:
- **Uncertainty can sit inside the optimiser** (chance constraints or
  scenarios) rather than only in the simulator. Our P3 adopts a simple,
  deterministic analogue: a forecast-based protection level. The SAA
  variant is left as future work because it would add many binary variables
  at every epoch.
- **Optimised decisions must be evaluated out of sample**, in a simulation
  whose assumptions are richer than the optimisation model's. Our P2 and P3
  are evaluated in exactly this way.

The authors acknowledge that the model assumes deterministic service times,
and that the Poisson assumption needs care at low rates.

### 1.3 Verification and validation (S3)

The full text of the 2013 *Journal of Simulation* article could not be
accessed. The closely related 2011 Winter Simulation Conference paper by the
same author was read in full. We cite it for definitions and the journal
article only for its abstract.

Sargent separates:
- data validity;
- conceptual model validity (assumptions are correct and the structure is
  reasonable for the purpose; mainly through face validity and traces);
- computerized model verification (static and dynamic testing, traces,
  internal consistency checks); and
- operational validity.

Operational validity depends on whether the real system is *observable*.
For a non-observable system, model behaviour should be explored thoroughly
and compared with other valid models (for example analytic ones). In that
situation the paper notes that a high degree of confidence is usually not
obtainable.

BorderCare-Sim is synthetic, so the system is non-observable by
construction. The appropriate techniques are:
- traces;
- degenerate and extreme-condition tests;
- comparison with analytic queueing models (M/M/c, Erlang-type) on matching
  sub-models;
- internal validity (variability across replications); and
- parameter sensitivity analysis.

No operational validity against a real system is possible, and the project
will not claim any.

### 1.4 Reporting (S4)

The STRESS guidelines (Monks et al. 2019) provide checklists for DES, ABS and
SD studies. The STRESS-DES v1.1 checklist was obtained from the official
repository and read in full. Its sections are:
1. objectives (purpose, outputs, experimentation aims);
2. logic (overview diagram, base and scenario logic, algorithms, and
   entities, activities, resources, queues and entry/exit points);
3. data (sources, pre-processing, input parameters, assumptions);
4. experimentation (initialisation, run length, estimation approach);
5. implementation (software, random sampling, model execution, system
   specification); and
6. code access.

Item 5.2 requires stating the random-number algorithm and how streams are
distributed for common random numbers. Item 3.3 requires justification for
each chosen distribution. Both are addressed in `docs/conceptual_model.md`.
The completed checklist is a Milestone 6 deliverable.

## 2. Thematic synthesis of additional literature

### 2.1 Hospital patient flow, ED congestion and occupancy

Reviews document extensive use of DES for hospital performance (Günal & Pidd
2010; Brailsford et al. 2009). A systematic review of UK emergency
department simulation reports poor reporting of modelling assumptions, and
implementation reported in only 3 of 21 studies (Mohiuddin et al. 2017).
Inpatient boarding and hospital bed shortages are among the commonly
studied causes of ED crowding (Hoot & Aronsky 2008). This supports admission
delay, rather than ED process detail, as our primary outcome.

Bagust et al. (1999) show with a stochastic model of a *hypothetical*
hospital that risks become discernible above about 85% mean bed occupancy.
de Bruin et al. (2010) show that a uniform 85% target is unrealistic for
small units, and quantify refused admissions with the Erlang loss model.
Harper & Shahani (2002) show that deterministic calculations underestimate
bed requirements.

Together, these sources justify three choices:
- a stochastic model;
- a baseline at moderate-to-high load; and
- the use of queueing results as analytic benchmarks for model sub-mechanisms.

On pooling, Bekker et al. (2017) conclude that in large systems a little
flexibility captures most economies of scale. We therefore expect diminishing
returns from collaboration, and do not presume large effects.

### 2.2 Delayed discharge and bed-blocking

Systematic reviews show that delayed discharge is common, but its
prevalence varies enormously: 1.6–91.3%, with a weighted mean of 22.8%
(Landeiro et al. 2019). It is associated with cancellations and delays for
subsequent services, although the evidence quality is mostly moderate or low
(Rojas-García et al. 2018).

Modelling precedents treat bed-blocking as **blocking in a queueing network**:
- El-Darzi et al. (1998) model acute beds blocked by patients waiting for
  long-stay places;
- Koizumi et al. (2005) formalise blocking as patients forced to remain
  upstream until downstream space is free, and identify facility-specific
  bottlenecks that cause upstream blocking; and
- Rashwan et al. (2015) link ED overcrowding to wards congested by patients
  awaiting post-acute beds.

Our BLOCKING state and the RQ3 causal chain follow this mechanism directly.
Given the wide prevalence range, aftercare capacity is treated as a scenario
lever (S07), not a fixed calibrated quantity.

### 2.3 Cross-border and inter-organisational collaboration

The cross-border patient mobility literature found here mostly concerns
*planned* care (Glinos et al. 2010). This differs from the unplanned,
capacity-driven allocation we model.

Pandemic-era evidence from the Euregio Meuse-Rhine shows:
- cross-border transfer regulations were complex, and national procedures
  disrupted earlier informal arrangements (Sommer et al. 2022, qualitative,
  22 interviews); and
- ICU capacity and practice differed substantially across the three national
  parts of one region (Mesotten et al. 2022).

In a Dutch national ICU cohort, 27.6% of COVID-19 patients were transferred;
transfer was not associated with adjusted 180-day mortality (Wortel et al.
2022). This is clinical evidence, outside our scope.

These sources motivate three model elements: administrative delay,
eligibility restrictions and asymmetric capacity (RQ5). They also explain
why LOS independence across hospitals (assumption A2) is a simplification.

We found **no** peer-reviewed quantification of routine (non-pandemic)
Netherlands–Germany inpatient flows in this search. No parameter in the
model is presented as reflecting such flows.

### 2.4 Optimisation and forecasting for inter-hospital allocation

The closest precedent for forecast-aware, inter-regional allocation is
Dijkstra et al. (2023, selected sections read):
- within-region load balancing uses occupancy forecasts and safety levels;
- inter-regional reallocation uses a stochastic program over scenarios of
  future bed surplus or shortage; and
- the model is fed by forecasts of admissions, LOS and ward–ICU transfers
  from Dutch data.

Bekker et al. (2023) describe the admission and occupancy forecasting used
for Dutch inter-regional transfer decisions. Mehrotra et al. (2020) show, for
ventilators, that sharing among entities whose demand peaks at different
times improves efficiency under a central coordinator.

These works motivate P3 (forecast-based protection) and the contrast between
asymmetric and correlated surges (RQ4). Our P3 is deliberately much simpler
than Dijkstra et al.: a single protection level from exponential smoothing,
with no scenario-based stochastic program. RQ7 therefore asks only whether a
*transparent* forecast-aware rule adds value over myopic optimisation.

Terminology: following Fu (2002) and Amaran et al. (2016), "simulation
optimisation" usually means optimising design parameters via simulation. Our
design is *optimisation embedded in a simulation*: a MILP policy evaluated by
DES. This is the same structure as S1, and the term is used in that sense.

### 2.5 Stochastic inputs

Emergency department arrivals are consistent with a non-homogeneous Poisson
process (NHPP) when analysed carefully. Overdispersion arises when days with
different rates are pooled (Kim & Whitt 2014). This motivates an NHPP with a
diurnal profile and a separate stochastic daily multiplier.

Lognormal, Weibull and gamma models describe most LOS distributions, and the
best family varies across groups and countries (Marazzi et al. 1998). Hence
the choice of lognormal hospital LOS and gamma aftercare LOS, with LOS
variability included in the sensitivity analysis.

### 2.6 Experimental methodology

Robinson (2008) sets out the requirements of a conceptual model (validity,
credibility, utility, feasibility) and argues for the simplest model that
meets them. Hoad et al. (2010a, 2010b) provide automated procedures for
warm-up (MSER-5) and for the number of replications.

Glasserman & Yao (1992) give conditions under which common random numbers
(CRN) provably reduce variance. Optimisation-based routing may violate the
monotonicity those conditions rely on, so we will measure the realised
variance reduction rather than assume it.

Morris et al. (2019) provide the ADEMP structure and Monte Carlo standard
error reporting, which we adapt for the statistical analysis plan. Monks et
al. (2025, STARS) motivate releasing the model as reusable open code.

## 3. Gaps and how this project positions itself (without claiming novelty)

1. S1 allocates *staff* across a single-country network. Our model allocates
   *patients* across a border with *aftercare-induced blocking*. Within this
   targeted search we did not find a DES-plus-MILP study combining
   cross-border admission allocation with aftercare bed-blocking. This is not
   evidence that none exists.
2. Statistical practice in the primary simulation-optimisation sources does
   not include paired CRN comparisons or multiplicity control. Our
   contribution is methodological care, not a new algorithm.
3. Real cross-border flow data were not found. All results remain synthetic.

## 4. Open literature tasks for the owner

- Read S3 (journal version) and the full STRESS paper yourself, and confirm
  or correct the notes above.
- Run a database search (Scopus/PubMed) on: "cross-border" AND ("hospital"
  OR "patient transfer") AND ("simulation" OR "optimisation"); and on
  "bed blocking" AND "discrete event simulation". Record any new sources in
  the register.
- Decide whether grey literature (European Commission or AEBR reports on
  cross-border mobility) should be reviewed for context.
