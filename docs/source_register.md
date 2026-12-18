# Source Register

Status: Milestone 0. Compiled 2026-12-18 by the AI assistant and **not yet
checked by the owner**. Do not cite any source from this register without
reading it yourself.

## How entries were verified

- **Bibliographic metadata** (title, authors, venue, volume, issue, pages,
  year) was checked for every DOI against Crossref and OpenAlex records
  retrieved programmatically on 2026-12-18. Where print and online years
  differ, the issue year is given first and the online year in brackets.
- **Access status** records what the AI assistant actually read:
  - *Full text reviewed*: the whole article was read.
  - *Selected sections reviewed*: only the listed sections were read.
  - *Abstract only*: only the abstract, from Crossref, OpenAlex or Europe PMC.
  - *Inaccessible*: content could not be retrieved.
- An abstract-only source is used only for what its abstract states. It is
  never cited for methods or results not visible in the abstract.
- Automated access to the publisher site `tandfonline.com` was refused (bot
  challenge). Where a source is open access through PubMed Central (PMC), the
  PMC copy was used instead.

Each entry has a key, used across the docs in the form `[L: key]`.

---

## Primary sources (mandatory)

### S1 — `Leeftink2025`
- **Citation.** Leeftink, A. G., Morris, K., Antonius, T. A. J., de Vries, W. B., & Hans, E. W. (2025). Inter-organizational pooling of NICU nurses in the Dutch neonatal network: a simulation-optimization study. *Health Care Management Science*, 28(1), 64–83.
- **DOI.** https://doi.org/10.1007/s10729-025-09697-8 (open access, CC BY 4.0; PMC11976774).
- **Access.** Full text reviewed (PMC HTML), including both appendices. The reference list was not reviewed item by item.
- **Sections reviewed.** Abstract; 1 Introduction; 2 Data analysis; 3 Simulation-optimization model (3.1–3.5); 4 Experiments and results; 5 Conclusion and discussion; Appendices A–B; data and code availability statements.
- **Relevant content.**
  - Discrete-event simulation (DES) of 9 Dutch NICUs. Event types: patient arrival, departure, shift change (every 8 h) and week change.
  - An integer linear program (ILP) is called at each shift change. It reallocates patients waiting in temporary "overbeds" and assigns flex nurses. Variables: `x_pij` (patient from primary location i treated at j), `z_pi` (rejected, i.e. treated abroad), `y_ij` (flex nurses moved) and `b_j` (understaffing slack).
  - Objective: a weighted sum with pre-emptive-style weights β = (1, 1000, 1, 5 000 000, 50 000). The authors describe the hierarchy as: minimise understaffing, then rejections, then non-primary treatment, then kilometres.
  - Patients and staff are transferred only at shift changes. This lets the model optimise allocations jointly, at the cost of realism.
  - Inputs: Poisson arrivals; exponential LOS with mean 11 days; empirical acuity and weekly operational-capacity distributions; LOS assumed independent of the treating NICU.
  - Experiments: 10-year runs, 1-year warm-up, 10 replications; 95% CIs; 28 configurations (full factorial plus baseline). Implemented in Python 3.7 with Gurobi.
- **Findings (as stated by the authors).** N-to-all pooling with 5 nurses per location reduces patient transports by about 70%. Reciprocal pairs and chaining reduce them by up to about 35%. Rejection rates do not change significantly. Gains flatten from 2 to 5 nurses per location.
- **Methodological contribution.** A concrete template for **DES with an ILP at fixed decision epochs**, a defer/reject option, and an explicitly prioritised weighted objective.
- **Limitations (stated or evident).**
  - Transfers occur only at shift changes; the authors propose studying online assignment as future work.
  - Simulated baseline transports (about 21.5%) exceed reported practice (about 15%). The authors attribute this to short-term mitigation in practice.
  - Validation was by comparison with historical data and expert discussion; the stated validity claim is qualitative.
  - Only 10 replications. The paper does not mention common random numbers, paired comparisons or multiplicity control.
  - Code and data are available only on request.
  - The paper extrapolates prevented intraventricular haemorrhages from reduced transports. BorderCare-Sim will **not** make this kind of clinical extrapolation.
- **How it informs this project.** Epoch-based MILP inside SimPy; explicit defer variable; hierarchical objective; the "transport patients vs. share capacity" framing; LOS-independence assumption (A2); and the need for paired, multiplicity-aware statistics, which S1 does not report.

### S2 — `LokVisser2025`
- **Citation.** Lok-Visser, J., Bos, H., Hans, E. W., & Leeftink, G. (2025). A chance-constrained program for the allocation of nurses in acute home healthcare. *Health Systems*, 14(4), 276–290 (online 26 Feb 2025).
- **DOI.** https://doi.org/10.1080/20476965.2025.2467643 (open access, CC BY 4.0; PMC12777871).
- **Access.** Full text reviewed (PMC HTML).
- **Sections reviewed.** Abstract; 1 Introduction; 2 Literature; 3 Problem description and methods (3.1–3.3); 4 Experiment design; 5 Results; 6 Conclusions and discussion; Appendix A.
- **Relevant content.**
  - Defines the *acute care team location problem*. ACLP-1 (single standby location) is a chance-constrained integer program, `P(Σ_{ℓ≥j} x_ℓ ≥ max_t X_jt) ≥ 1 − α_j`, with Poisson demand per time slot. It is solved exactly by enumeration.
  - ACLP-L (multiple locations) is solved by sample average approximation with 100 scenarios. Binary scenario-violation indicators `γ_js`, big-M constraints, and `Σ_s γ_js ≤ |S| α_j`; solved with Gurobi 9.1.1.
  - Validation: the ACLP-1 solutions are evaluated in a separate DES (Plant Simulation 16.1). The DES uses random service and travel times, 700-day runs and 20 runs per experiment, reports 95% CIs, and compares FCFS with a threshold priority rule.
  - Case data come from one Dutch home healthcare organisation (Mar–Dec 2021). The multi-location model uses generated instances (Solomon R101/C101/RC101).
- **Findings (as stated).** ACLP-1 is conservative. FCFS outperformed the threshold rule in the case study. In the S-ACLP-L experiments, only α_basic changed the configurations. All instances were solved within 1000 s.
- **Limitations (stated).** Deterministic, identical service times. Caution about Poisson assumptions at low rates. Large solution spaces when α is loose. Only small theoretical instances. Tactical, not online, decisions.
- **How it informs this project.**
  - Shows how to handle uncertainty *inside* the optimiser (chance constraints and scenario-based SAA) and how to evaluate an optimisation model out of sample with DES.
  - We deliberately **do not** use chance constraints in P2. Our decisions are online and per-epoch, and a chance-constrained admission rule would need a distribution of remaining LOS, which policies are not allowed to see (information model).
  - P3's forecast-based protection level is a simpler, deterministic-equivalent analogue of a service-level constraint. The SAA/chance-constrained variant is noted as future work.

### S3 — `Sargent2013` (and the related conference version `Sargent2011`)
- **Citation.** Sargent, R. G. (2013). Verification and validation of simulation models. *Journal of Simulation*, 7(1), 12–24.
- **DOI.** https://doi.org/10.1057/jos.2012.20
- **Access.** *Abstract only* for the journal article: it is not open access and the publisher site refused automated access.
- **Related version read in full.** Sargent, R. G. (2011). Verification and validation of simulation models. In S. Jain, R. R. Creasey, J. Himmelspach, K. P. White, & M. Fu (Eds.), *Proceedings of the 2011 Winter Simulation Conference* (pp. 183–198). IEEE. https://doi.org/10.1109/WSC.2011.6147750. Full text reviewed (PDF from informs-sim.org): sections 1–12.
- **Content of the 2011 version.**
  - Decision approaches to validity: the development team decides; users are involved; independent V&V; scoring models, which the author advises against.
  - Simple and complex paradigms linking V&V to model development.
  - Defined techniques: animation; comparison to other models (including analytic models); degenerate tests; event validity; extreme-condition tests; face validity; historical data validation; historical methods; internal validity (replication variability); multistage validation; operational graphics; parameter variability and sensitivity analysis; predictive validation; traces; Turing tests.
  - The four components: data validity, conceptual model validity, computerized model verification and operational validity.
  - Operational validity of a **non-observable** system: "explore model behavior" and "comparison to other models". The paper notes that without observable-system comparisons a high degree of confidence is usually not obtainable.
  - Documentation by evaluation tables, and an eight-step recommended procedure.
- **Caveat.** The 2013 journal abstract describes *three* approaches to deciding validity; the 2011 paper describes *four*. The journal text was not read, so this project cites the 2011 version for technique definitions, and the 2013 article only for what its abstract states.
- **How it informs this project.**
  - Structure of `docs/verification_and_validation.md`.
  - Choice of techniques: traces, degenerate and extreme-condition tests, comparison with analytic queueing models, internal validity, and sensitivity analysis.
  - The explicit statement that our system is **non-observable** (synthetic), so no operational validity against a real system is possible.

### S4 — `Monks2019` (STRESS guidelines)
- **Citation.** Monks, T., Currie, C. S. M., Onggo, B. S., Robinson, S., Kunc, M., & Taylor, S. J. E. (2019). Strengthening the reporting of empirical simulation studies: Introducing the STRESS guidelines. *Journal of Simulation*, 13(1), 55–67 (online 2018).
- **DOI.** https://doi.org/10.1080/17477778.2018.1442155
- **Access.**
  - Paper: *abstract only* (publisher refused automated access).
  - Guideline: *full text reviewed* — the official **STRESS-DES v1.1 checklist** (`STRESS_DES_v1_1.docx`, MIT licence) from https://github.com/stressguidelines/stress-guides, plus the project page https://stressguidelines.github.io/stress-guides/.
- **Content.**
  - The abstract describes three 20-item checklists (DES, ABS, SD).
  - The DES checklist v1.1 has 6 sections: 1 Objectives (1.1–1.3); 2 Logic (2.1–2.5, with 2.5.1–2.5.5 components); 3 Data (3.1–3.4); 4 Experimentation (4.1–4.3); 5 Implementation (5.1–5.4); 6 Code access (6.1).
  - v1.1 added section 6, the model-sharing statement.
- **How it informs this project.** Directly structures `docs/stress_des_checklist.md` (Milestone 6) and the conceptual-model document. Item 5.2 requires us to state the random-number algorithm (PCG64) and how CRN streams are distributed.

---

## Additional sources

Unless marked otherwise, the entries below are **abstract only**. They are
used for context and for specific, abstract-level statements.

### Hospital patient flow, ED congestion, bed occupancy

| Key | Citation | DOI | Access | Use in this project |
|---|---|---|---|---|
| `Gunal2010` | Günal, M. M., & Pidd, M. (2010). Discrete event simulation for performance modelling in health care: a review of the literature. *Journal of Simulation*, 4(1), 42–51. | 10.1057/jos.2009.25 | Abstract only | Context: DES is widely used for hospital performance modelling; specificity dominates and generic models are rare |
| `Brailsford2009` | Brailsford, S. C., Harper, P. R., Patel, B., & Pitt, M. (2009). An analysis of the academic literature on simulation and modelling in health care. *Journal of Simulation*, 3(3), 130–140. | 10.1057/jos.2009.10 | Abstract only | Context: the healthcare simulation literature, and its level of implementation |
| `Mohiuddin2017` | Mohiuddin, S., Busby, J., Savović, J., Richards, A., Northstone, K., Hollingworth, W., Donovan, J., & Vasilakis, C. (2017). Patient flow within UK emergency departments: a systematic review of the use of computer simulation modelling methods. *BMJ Open*, 7(5), e015007. | 10.1136/bmjopen-2016-015007 | Abstract only | The abstract reports poor reporting of modelling assumptions and rare implementation (3 of 21 studies). Motivates our assumption register and the STRESS reporting |
| `Hoot2008` | Hoot, N. R., & Aronsky, D. (2008). Systematic review of emergency department crowding: causes, effects, and solutions. *Annals of Emergency Medicine*, 52(2), 126–136.e1. | 10.1016/j.annemergmed.2008.03.014 | Abstract only (Europe PMC) | Inpatient boarding and hospital bed shortages are listed among the commonly studied causes of ED crowding. Justifies modelling admission delay as the primary outcome |
| `Bagust1999` | Bagust, A., Place, M., & Posnett, J. W. (1999). Dynamics of bed use in accommodating emergency admissions: stochastic simulation model. *BMJ*, 319(7203), 155–158. | 10.1136/bmj.319.7203.155 | Abstract only | Hypothetical-hospital DES. Risks become discernible above about 85% mean occupancy, with regular shortages at 90% or more. Informs the baseline load regime |
| `deBruin2010` | de Bruin, A. M., Bekker, R., van Zanten, L., & Koole, G. M. (2010). Dimensioning hospital wards using the Erlang loss model. *Annals of Operations Research*, 178(1), 23–43 (online 2009). | 10.1007/s10479-009-0647-8 | Abstract only | A uniform 85% target occupancy is unrealistic, especially for small units. Queueing models quantify refused admissions. Informs the analytical benchmark (Erlang-type models) and the load regime |
| `Harper2002` | Harper, P. R., & Shahani, A. K. (2002). Modelling for the planning and management of bed capacities in hospitals. *Journal of the Operational Research Society*, 53(1), 11–18. | 10.1057/palgrave/jors/2601278 | Abstract only | Deterministic spreadsheet calculations underestimate bed needs. Supports stochastic DES over deterministic capacity arithmetic |
| `Bekker2017` | Bekker, R., Koole, G., & Roubos, D. (2017). Flexible bed allocations for hospital wards. *Health Care Management Science*, 20(4), 453–466 (online 2016). | 10.1007/s10729-016-9364-4 | Abstract only | Pooling and flexibility guidelines: "a little flexibility" captures most economies of scale in large systems. Informs H1 and assumption A3 |
| `Hulshof2012` | Hulshof, P. J. H., Kortbeek, N., Boucherie, R. J., Hans, E. W., & Bakker, P. J. M. (2012). Taxonomic classification of planning decisions in health care: a structured review of the state of the art in OR/MS. *Health Systems*, 1(2), 129–175. | 10.1057/hs.2012.18 | Abstract only | Positions our decisions at the *offline/online operational* level (patient-to-bed allocation) |
| `Rais2011` | Rais, A., & Viana, A. (2011). Operations research in healthcare: a survey. *International Transactions in Operational Research*, 18(1), 1–31 (online 2010). | 10.1111/j.1475-3995.2010.00767.x | Abstract only | General background on OR in healthcare |

### Delayed discharge, bed-blocking, aftercare

| Key | Citation | DOI | Access | Use |
|---|---|---|---|---|
| `RojasGarcia2018` | Rojas-García, A., Turner, S., Pizzo, E., Hudson, E., Thomas, J., & Raine, R. (2018). Impact and experiences of delayed discharge: a mixed-studies systematic review. *Health Expectations*, 21(1), 41–56 (online 2017). | 10.1111/hex.12619 | Abstract only | Delayed discharge is associated with cancellations, treatment delay and repercussions for subsequent services; most studies are of moderate or low quality. Motivates RQ3. Clinical associations are **not** modelled |
| `Landeiro2019` | Landeiro, F., Roberts, K., Gray, A. M., & Leal, J. (2019). Delayed hospital discharges of older patients: a systematic review on prevalence and costs. *The Gerontologist*, 59(2), e86–e97 (online 2017). | 10.1093/geront/gnx028 | Abstract only | Prevalence of delayed discharge varies widely (1.6–91.3%; weighted mean 22.8%). This wide range is why aftercare parameters are explored in scenarios rather than fixed |
| `ElDarzi1998` | El-Darzi, E., Vasilakis, C., Chaussalet, T., & Millard, P. H. (1998). A simulation modelling approach to evaluating length of stay, occupancy, emptiness and bed blocking in a hospital geriatric department. *Health Care Management Science*, 1(2), 143–149. | 10.1023/A:1019054921219 | Abstract only (Europe PMC) | Models blockage of acute beds by patients waiting for long-stay places as a queueing system. Precedent for our BLOCKING state |
| `Koizumi2005` | Koizumi, N., Kuno, E., & Smith, T. E. (2005). Modeling patient flows using a queuing network with blocking. *Health Care Management Science*, 8(1), 49–60. | 10.1007/s10729-005-5216-3 | Abstract only (Europe PMC) | Defines blocking as patients forced to remain in their current facility until downstream space is available, and finds "upstream blocking". This is the mechanism we implement |
| `Rashwan2015` | Rashwan, W., Abo-Hamad, W., & Arisha, A. (2015). A system dynamics view of the acute bed blockage problem in the Irish healthcare system. *European Journal of Operational Research*, 247(1), 276–293. | 10.1016/j.ejor.2015.05.043 | Abstract only (Semantic Scholar) | ED overcrowding stems from delayed flows to wards congested by patients awaiting post-acute beds. Supports the RQ3 causal chain |

### Cross-border and inter-organisational collaboration

| Key | Citation | DOI | Access | Use |
|---|---|---|---|---|
| `Glinos2010` | Glinos, I. A., Baeten, R., Helble, M., & Maarse, H. (2010). A typology of cross-border patient mobility. *Health & Place*, 16(6), 1145–1155. | 10.1016/j.healthplace.2010.08.001 | Abstract only (Europe PMC) | Covers *planned* cross-border care (motivation × funding). Our model concerns *unplanned, capacity-driven* allocation, a different type. This scope limitation is stated explicitly |
| `Sommer2022` | Sommer, A., Rehbock, C., Vos, C., et al. (2022). Impacts and lessons learned of the first three COVID-19 waves on cross-border collaboration in the field of emergency medical services and interhospital transports in the Euregio-Meuse-Rhine: a qualitative review of expert opinions. *Frontiers in Public Health*, 10, 841013. | 10.3389/fpubh.2022.841013 | Abstract only | 22 expert interviews. Cross-border transfer regulations proved complex, and patients were sometimes transported far outside the border region; experts call for formalised agreements and data exchange. Motivates the administrative-delay and eligibility parameters (RQ5) |
| `Mesotten2022` | Mesotten, D., Meijs, D. A. M., van Bussel, B. C. T., et al. (2022). Differences and similarities among COVID-19 patients treated in seven ICUs in three countries within one region: an observational cohort study. *Critical Care Medicine*, 50(4), 595–606 (online 2021). | 10.1097/CCM.0000000000005314 | Abstract only | Large practice and capacity differences across the Belgian, Dutch and German parts of one Euregio. Explains why assumption A2 (LOS independent of hospital) is a simplification |
| `Wortel2022` | Wortel, S. A., Bakhshi-Raiez, F., Termorshuizen, F., de Lange, D. W., Dongelmans, D. A., & de Keizer, N. F. (2022). Comparison of patient characteristics and long-term mortality between transferred and non-transferred COVID-19 patients in Dutch intensive care units: a national cohort study. *Acta Anaesthesiologica Scandinavica*, 66(9), 1107–1115. | 10.1111/aas.14129 | Abstract only | 27.6% of Dutch COVID-19 ICU patients were transferred; there was no adjusted 180-day mortality difference. Cited only as context that transfer safety is an empirical clinical question outside our scope |
| `Dijkstra2023` | Dijkstra, S., Baas, S., Braaksma, A., & Boucherie, R. J. (2023). Dynamic fair balancing of COVID-19 patients over hospitals based on forecasts of bed occupancy. *Omega*, 116, 102801 (online 2022). | 10.1016/j.omega.2022.102801 | Selected sections reviewed (PMC9671547): abstract, §1 introduction including §1.1 literature (dynamic load balancing) and §1.2 contribution, start of §3 data description | The closest methodological precedent for forecast-aware inter-regional allocation: within-region load balancing with occupancy forecasts and safety levels, and an inter-regional stochastic program over bed surplus/shortage scenarios, using Dutch data. Directly motivates P3 and RQ7 |
| `Bekker2023` | Bekker, R., uit het Broek, M., & Koole, G. (2023). Modeling COVID-19 hospital admissions and occupancy in the Netherlands. *European Journal of Operational Research*, 304(1), 207–218. | 10.1016/j.ejor.2021.12.044 | Abstract only | Forecasts of admissions (via linear programming) and occupancy (residual LOS plus queueing results) were used for inter-regional transfer decisions. Context for P3 |
| `Mehrotra2020` | Mehrotra, S., Rahimian, H., Barah, M., Luo, F., & Schantz, K. (2020). A model of supply-chain decisions for resource sharing with an application to ventilator allocation to combat COVID-19. *Naval Research Logistics*, 67(5), 303–320. | 10.1002/nav.21905 | Abstract only | Stochastic optimisation of resource sharing between entities whose demand peaks at different times; a central coordinator adds efficiency. Supports the asymmetric versus correlated surge contrast (RQ4) |

### Simulation-optimisation, stochastic and integer programming, solvers

| Key | Citation | DOI | Access | Use |
|---|---|---|---|---|
| `Fu2002` | Fu, M. C. (2002). Optimization for simulation: theory vs. practice. *INFORMS Journal on Computing*, 14(3), 192–215. | 10.1287/ijoc.14.3.192.113 | Abstract only | Terminology. Our design is *optimisation within simulation* (a policy evaluated by DES), not simulation-optimisation of design parameters. Stated to avoid overclaiming |
| `Amaran2016` | Amaran, S., Sahinidis, N. V., Sharda, B., & Bury, S. J. (2016). Simulation optimization: a review of algorithms and applications. *Annals of Operations Research*, 240(1), 351–380 (online 2015). | 10.1007/s10479-015-2019-x | Abstract only | Same as above |
| `Luedtke2008` | Luedtke, J., & Ahmed, S. (2008). A sample approximation approach for optimization with probabilistic constraints. *SIAM Journal on Optimization*, 19(2), 674–699. | 10.1137/070702928 | Abstract only | Theory behind SAA for chance constraints (as used in S2). Future-work variant of P3 |
| `HuangfuHall2018` | Huangfu, Q., & Hall, J. A. J. (2018). Parallelizing the dual revised simplex method. *Mathematical Programming Computation*, 10(1), 119–142 (online 2017). | 10.1007/s12532-017-0130-5 | Abstract only | Citation for the HiGHS solver's simplex core |
| `SciPy2020` | Virtanen, P., Gommers, R., Oliphant, T. E., et al. (2020). SciPy 1.0: fundamental algorithms for scientific computing in Python. *Nature Methods*, 17(3), 261–272. | 10.1038/s41592-019-0686-2 | Abstract only | Software citation for `scipy.optimize.milp` |

### Stochastic inputs, forecasting

| Key | Citation | DOI | Access | Use |
|---|---|---|---|---|
| `KimWhitt2014` | Kim, S.-H., & Whitt, W. (2014). Are call center and hospital arrivals well modeled by nonhomogeneous Poisson processes? *Manufacturing & Service Operations Management*, 16(3), 464–480. | 10.1287/msom.2014.0490 | Abstract only | ED arrival data consistent with an NHPP when analysed carefully. Overdispersion arises from day-to-day rate variation, which motivates our daily multiplier `M_r(d)` |
| `Marazzi1998` | Marazzi, A., Paccaud, F., Ruffieux, C., & Beguin, C. (1998). Fitting the distributions of length of stay by parametric models. *Medical Care*, 36(6), 915–927. | 10.1097/00005650-199806000-00014 | Abstract only | Lognormal, Weibull and gamma models fit most LOS distributions; the best family varies by group and country. Justifies the lognormal hospital LOS and gamma aftercare LOS, and their sensitivity analysis |
| `Gardner1985` | Gardner, E. S. (1985). Exponential smoothing: the state of the art. *Journal of Forecasting*, 4(1), 1–28. | 10.1002/for.3980040103 | Abstract only | Exponential smoothing as a transparent forecaster for P3. The abstract notes that conventional parameter choices are often arbitrary, so the smoothing constant will be set on development data |

### Simulation methodology, experimental design, statistics

| Key | Citation | DOI | Access | Use |
|---|---|---|---|---|
| `Robinson2008` | Robinson, S. (2008). Conceptual modelling for simulation Part I: definition and requirements. *Journal of the Operational Research Society*, 59(3), 278–290. | 10.1057/palgrave.jors.2602368 | Abstract only | Requirements of validity, credibility, utility and feasibility; prefer the simplest model. Structures `conceptual_model.md` |
| `Hoad2010warmup` | Hoad, K., Robinson, S., & Davies, R. (2010). Automating warm-up length estimation. *Journal of the Operational Research Society*, 61(9), 1389–1403. | 10.1057/jors.2009.87 | Abstract only | MSER-5 for warm-up estimation (Milestone 3) |
| `Hoad2010reps` | Hoad, K., Robinson, S., & Davies, R. (2010). Automated selection of the number of replications for a discrete-event simulation. *Journal of the Operational Research Society*, 61(11), 1632–1644. | 10.1057/jors.2009.121 | Abstract only | Replication-number selection by CI precision (Milestone 3) |
| `GlassermanYao1992` | Glasserman, P., & Yao, D. D. (1992). Some guidelines and guarantees for common random numbers. *Management Science*, 38(6), 884–908. | 10.1287/mnsc.38.6.884 | Abstract only | CRN is provably beneficial under monotonicity and continuity conditions on event timing, which may not hold here. We therefore report the realised variance reduction instead of assuming it |
| `Morris2019` | Morris, T. P., White, I. R., & Crowther, M. J. (2019). Using simulation studies to evaluate statistical methods. *Statistics in Medicine*, 38(11), 2074–2102. | 10.1002/sim.8086 | Abstract only | ADEMP planning structure (aims, data-generating mechanisms, estimands, methods, performance measures), Monte Carlo SE reporting, and coding practices for the statistical analysis plan |
| `Monks2025` | Monks, T., Harper, A., & Mustafee, N. (2025). Towards sharing tools and artefacts for reusable simulations in healthcare. *Journal of Simulation*, 19(6), 619–638 (online 2024). | 10.1080/17477778.2024.2347882 | Abstract only | The STARS framework for sharing open, reusable Python DES models. Informs the repository structure and the model-sharing statement (STRESS 6.1) |

---

## Searched but not included

- **Dedicated peer-reviewed studies quantifying routine (non-pandemic)
  Netherlands–Germany cross-border inpatient flows.** None were found in the
  searches run so far. The European Commission and AEBR reports on
  cross-border patient mobility were found but are grey literature, and they
  were not reviewed. **Open gap:** this needs targeted searching
  (PubMed/Scopus) by the owner before any statement about real cross-border
  flows is made.
- `Osorio2009` (EJOR, 10.1016/j.ejor.2008.04.035): metadata verified, but no
  abstract or full text could be retrieved, so it was excluded.
- Textbook references considered for later milestones (not reviewed; not yet
  cited): Law (2015), *Simulation Modeling and Analysis*, 5th ed.; Efron &
  Tibshirani (1993), *An Introduction to the Bootstrap*; Gross et al.,
  *Fundamentals of Queueing Theory*. They will be added only once the
  relevant sections have actually been consulted.
