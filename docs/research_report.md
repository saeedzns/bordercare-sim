# BorderCare-Sim: Stochastic Simulation and Optimisation of Cross-Border Healthcare Capacity

*Research report of an independent, AI-assisted research prototype. Not
peer-reviewed. All data are synthetic; all hospitals, regions and patients are
fictional.*

## Abstract

ABSTRACT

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

The implementation (`src/bordercare/optimization.py`, SciPy/HiGHS) uses three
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
- **Evaluation integrity.** EVAL_VV

There is **no empirical validation**: the parameters are synthetic and no
real system is represented. Face validity follows from mechanisms established
in the literature (bed-blocking as queueing-network blocking; pooling gains).
Domain-expert review was not obtained.

## 8. Results

RESULTS

## 9. Statistical analysis

STATS

## 10. Discussion

DISCUSSION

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
