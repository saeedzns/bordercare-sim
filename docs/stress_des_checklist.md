# STRESS-DES Reporting Checklist (v1.1)

This checklist follows the STRESS-DES guidelines (Monks et al. 2019,
`[L: Monks2019]`). The item wording is from the STRESS-DES v1.1 template, which
was read from the public repository of the guidelines. Each entry states where
the item is answered in this repository.

| Item | Recommendation (abridged) | Where / answer |
|---|---|---|
| **1.1** Purpose of the model | Background and objectives | `docs/research_report.md` §1; `docs/conceptual_model.md` §1. A synthetic comparison of allocation policies in a fictional two-region network with bed-blocking. |
| **1.2** Model outputs | Define all reported performance measures | `docs/research_questions.md` (Y, with its equation); `docs/experiment_protocol.md` §6; implemented in `src/bordercare/metrics.py`. |
| **1.3** Experimentation aims | Objectives of the experiments | RQ1–RQ7 and H1–H7 in `docs/research_questions.md`; scenario matrix in `docs/experiment_protocol.md` §3. |
| **2.1** Base model overview diagram | Diagrams and description | `docs/conceptual_model.md` (state diagram and flow); network diagram on dashboard page 2. |
| **2.2** Base model logic | Logic in enough detail | `docs/conceptual_model.md` §§3–6 (states, transitions, event order, decision epochs); `src/bordercare/simulation.py`. |
| **2.3** Scenario logic | Differences between base case and scenarios | `configs/scenarios.yaml`; `docs/experiment_protocol.md` §3 (table with input-only offered loads). |
| **2.4** Algorithms | Algorithms that mimic processes or rules | P0/P1 greedy rule and the P2/P3 MILP: `docs/mathematical_formulation.md` §§3–9; forecasting §5 and §9.7. |
| **2.5.1** Entities | Entities and attributes | Patients: region, priority class, cross-border eligibility (hospital and aftercare), need for aftercare, LOS, travel and administrative delays (`docs/conceptual_model.md` §§3–4; `src/bordercare/demand.py`). |
| **2.5.2** Activities | Activities and routing | Waiting → transit → treatment → (discharge \| blocking → transit → aftercare → discharge) (`docs/conceptual_model.md` §3). |
| **2.5.3** Resources | Resources and their use | Hospital beds H_NL (60), H_DE (80); aftercare places AC_NL (34), AC_DE (45). A bed is reserved during transit and blocked by discharge-ready patients. |
| **2.5.4** Queues | Queue discipline | No fixed discipline. The policy decides every hour. P0/P1: urgent first, then FIFO by arrival; aftercare by readiness time. P2/P3: lexicographic objective (L2 priority score). |
| **2.5.5** Entry/exit points | Boundaries and arrival mechanism | Entry: non-homogeneous Poisson arrivals per region (thinning). Exit: discharge home from hospital or aftercare. No reneging or diversion (A1). |
| **3.1** Data sources | Data sources | None. All parameters are synthetic and illustrative. Literature informed the structure, not the values (`docs/literature_to_design.md`). |
| **3.2** Pre-processing | Data manipulation | Not applicable (no data). |
| **3.3** Input parameters | All inputs and values | `configs/baseline.yaml`, `configs/scenarios.yaml`, `configs/policies.yaml`; distributions in `docs/conceptual_model.md` §4. |
| **3.4** Assumptions | Assumptions where data are missing | `docs/conceptual_model.md` §9 (A1–A9), with their expected direction of bias. |
| **4.1** Initialisation | Terminating or not; warm-up | Non-terminating. Starts empty. 90-day warm-up chosen by MSER-5 on development data (`docs/development_report.md`). |
| **4.2** Run length | Run length and units | 210 days in total: 90 warm-up, 90 cohort window, 30 follow-up. Time unit: hours. |
| **4.3** Estimation approach | Replications, intervals | 300 independent replications per scenario × policy, with common random numbers. Paired bootstrap and t intervals. Replication adequacy assessed in `docs/development_report.md`. |
| **5.1** Software | OS, language, packages | Python 3.13, SimPy 4.1, NumPy 2, SciPy 1.18 (HiGHS), pandas 3. Exact versions and platform in `results/frozen/run_metadata.json` and `requirements.txt`. |
| **5.2** Random sampling | RNG algorithm | NumPy PCG64 via `SeedSequence([master, replication, stream, keys…])`. Independent keyed streams for day-level noise, arrivals per (region, day) and each patient attribute (`src/bordercare/demand.py`). |
| **5.3** Model execution | Event-processing mechanism | Process interaction (SimPy). Hourly decision epochs run after all same-time events (`timeout(0)`). Facilities are explicit counters with invariant checks. Execution is deterministic given the inputs. |
| **5.4** System specification | Run time and hardware | 4-core Intel Xeon 2.1 GHz, 15 GB RAM, Linux container. Wall-clock time of the evaluation is in `results/frozen/run_metadata.json` and reported in `docs/research_report.md`. |
| **6.1** Model sharing statement | How to obtain the model | Source code, configuration, frozen results and scripts are in this repository (`README.md`: installation and reproduction). Licence: see `README.md` (pending the owner's choice). |
