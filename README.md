# BorderCare-Sim

**Stochastic Simulation and Optimisation of Cross-Border Healthcare Capacity**
*(independent research prototype; Milestone 0 — research design)*

> **Disclaimer.** This is an independent, AI-assisted research prototype that
> uses **entirely synthetic data**. It is not commissioned, endorsed or
> validated by any hospital, health authority or other institution. All
> hospitals, regions and patients in the model are fictional. Results are not
> evidence about real-world healthcare effectiveness or clinical safety, and
> the software is **not** a clinical decision-support system.

## Research question

Under uncertain demand and constrained hospital and aftercare capacity, when
does coordinated cross-border patient allocation improve timely access to
care, compared with independent local planning? When are its benefits
limited, and when does it introduce trade-offs? The secondary questions
(RQ2–RQ7) are in [`docs/research_questions.md`](docs/research_questions.md).

## Approach (planned)

- A process-based discrete-event simulation (SimPy) of a fictional
  two-country network: two hospitals and two aftercare facilities. Patients
  who need aftercare block hospital beds until a place is available.
- Four allocation policies:
  - P0: independent planning;
  - P1: a collaborative greedy heuristic;
  - P2: a collaborative lexicographic MILP (SciPy/HiGHS);
  - P3: P2 with forecast-aware protection of local capacity.
- Common random numbers, paired replication-level statistics, a pre-registered
  (frozen) protocol, V&V following Sargent, and reporting following STRESS-DES.

## Status

| Milestone | Status |
|---|---|
| M0 Research design | **drafted — awaiting owner review** |
| M1 Core simulation + P0 | not started |
| M2 P1/P2(/P3) + optimisation verification | not started |
| M3 Development experiments + freeze | not started |
| M4 Frozen evaluation | not started |
| M5 Dashboard + report | not started |
| M6 Final review | not started |

## Milestone 0 documents

| Document | Content |
|---|---|
| [`docs/milestone_0_report.md`](docs/milestone_0_report.md) | What was done, open decisions, and what to review |
| [`docs/source_register.md`](docs/source_register.md) | Verified citations, access status, notes |
| [`docs/literature_review.md`](docs/literature_review.md) | Targeted review and synthesis |
| [`docs/literature_to_design.md`](docs/literature_to_design.md) | Each design decision classified as literature-supported or assumption |
| [`docs/research_questions.md`](docs/research_questions.md) | RQ1–RQ7, hypotheses, non-support conditions |
| [`docs/conceptual_model.md`](docs/conceptual_model.md) | Pathway, states, inputs, event ordering, CRN, invariants, assumptions |
| [`docs/mathematical_formulation.md`](docs/mathematical_formulation.md) | P0–P3 formal definitions, hand-worked example |
| [`docs/preliminary_experimental_design.md`](docs/preliminary_experimental_design.md) | Stages, seeds, scenarios, metrics, statistics (not yet frozen) |
| [`docs/AI_ASSISTANCE.md`](docs/AI_ASSISTANCE.md) | Record of AI assistance and owner contributions |

Worked MILP example check (requires `numpy`, `scipy`):

```bash
python scripts/m0_worked_example.py
```

## Licence

Not yet chosen. This is pending the owner's decision; see the milestone report.
