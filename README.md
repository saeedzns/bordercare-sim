# BorderCare-Sim

**Stochastic Simulation and Optimisation of Cross-Border Healthcare Capacity**
*(independent, AI-assisted research prototype)*

> **Disclaimer.** This is an independent, AI-assisted research prototype that
> uses **entirely synthetic data**. It is not commissioned, endorsed or
> validated by any hospital, health authority or other institution. All
> hospitals, regions and patients in the model are fictional. Results describe
> the behaviour of a stochastic model. They are not evidence about real-world
> healthcare effectiveness or clinical safety, and the software is **not** a
> clinical decision-support system. The research report has not been
> peer-reviewed.

## Research question

Under uncertain demand and constrained hospital and aftercare capacity, when
does coordinated cross-border patient allocation improve timely access to
care, compared with independent local planning? When are its benefits
limited, and when does it introduce trade-offs? Secondary questions RQ2–RQ7
cover optimisation versus heuristics, aftercare bottlenecks, surges, transfer
restrictions, distributional effects and forecasting
([`docs/research_questions.md`](docs/research_questions.md)).

## What the prototype does

- **Simulation.** A process-based discrete-event simulation (SimPy) of a
  fictional two-region network: two acute hospitals and two aftercare
  facilities. Patients who need aftercare keep their hospital bed
  (bed-blocking) until an aftercare place is assigned.
- **Policies**, compared under common random numbers. They decide every hour:
  - **P0**: independent regional planning (greedy, home region only);
  - **P1**: a collaborative greedy heuristic (home first, then cross-border if
    eligible);
  - **P2**: a collaborative lexicographic MILP (SciPy/HiGHS), verified against
    exhaustive enumeration;
  - **P3**: P2 plus forecast-based protection of local beds.
- **Experiments.** 10 scenarios × 4 policies × 300 replications under a
  protocol frozen with SHA-256 checksums, with a pre-specified paired
  statistical analysis (bootstrap, Holm and Bonferroni, practical-relevance
  classification).
- **Dashboard.** A Streamlit research demonstrator with 7 pages. It reads the
  archived results and offers an exploratory laboratory that is kept
  separate from them.

## Results

RESULTS_SUMMARY

Full results: [`docs/research_report.md`](docs/research_report.md) and
[`results/frozen/analysis/statistical_report.md`](results/frozen/analysis/statistical_report.md).

## Installation

Requires Python ≥ 3.11. Tested with 3.13 on Linux; versions are pinned in
`requirements.txt`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## Usage

```bash
python -m pytest -m "not slow"           # fast test suite (python -m pytest for all)
python scripts/verify_frozen.py           # integrity of the archived evaluation
python scripts/reproduce.py --quick       # re-run 10 archived runs and compare exactly
python scripts/reproduce.py --analysis    # re-run the statistical analysis and compare
streamlit run dashboard/app.py            # research demonstrator
python scripts/run_experiments.py --stage development --tag mytest --scenarios S01 --reps 0-4
```

The full evaluation (`--stage evaluation`) only runs while the frozen inputs are
unchanged, and it never overwrites existing results.

## Repository map

| Path | Content |
|---|---|
| `src/bordercare/` | model: `scenarios`, `demand`, `entities`, `resources`, `simulation`, `policies`, `optimization`, `forecasting`, `metrics`, `experiments`, `analysis`, `seeds`, `benchmark` |
| `configs/` | baseline parameters, scenarios, policies, sensitivity variants |
| `scripts/` | experiment runner, analysis, freeze/verify/reproduce tools, development scripts, benchmark |
| `results/frozen/` | raw results, analysis tables, logs, metadata, `FREEZE.json`, `MANIFEST.sha256` |
| `results/sensitivity/` | exploratory sensitivity analyses (separate seeds) |
| `results/development_summary/` | development-stage summaries (not evidence) |
| `figures/` | figures generated from the frozen results |
| `dashboard/` | Streamlit app |
| `tests/` | unit, integration, optimisation, analysis and dashboard tests |

## Documentation

| Document | Content |
|---|---|
| [`docs/research_report.md`](docs/research_report.md) | Final research report |
| [`docs/literature_review.md`](docs/literature_review.md), [`docs/source_register.md`](docs/source_register.md), [`docs/literature_to_design.md`](docs/literature_to_design.md) | Literature review, verified sources, design mapping |
| [`docs/research_questions.md`](docs/research_questions.md) | RQ1–RQ7, hypotheses, decision rules |
| [`docs/conceptual_model.md`](docs/conceptual_model.md) | Model content, assumptions, information model |
| [`docs/mathematical_formulation.md`](docs/mathematical_formulation.md) | P0–P3 formulations and implementation notes |
| [`docs/experiment_protocol.md`](docs/experiment_protocol.md) | Frozen protocol |
| [`docs/development_report.md`](docs/development_report.md) | Development experiments (warm-up, calibration, runtime, precision) |
| [`docs/verification_and_validation.md`](docs/verification_and_validation.md) | V&V report |
| [`docs/stress_des_checklist.md`](docs/stress_des_checklist.md) | STRESS-DES reporting checklist |
| [`docs/OWNER_LEARNING_GUIDE.md`](docs/OWNER_LEARNING_GUIDE.md) | Learning guide, exercises, self-assessment |
| [`docs/AI_ASSISTANCE.md`](docs/AI_ASSISTANCE.md) | Record of AI assistance |
| [`docs/milestone_0_report.md`](docs/milestone_0_report.md), [`docs/preliminary_experimental_design.md`](docs/preliminary_experimental_design.md) | Milestone 0 (historical) |

## Status

| Milestone | Status |
|---|---|
| M0 Research design | done (not reviewed by the owner) |
| M1 Core simulation + P0 | done |
| M2 P1/P2/P3 + optimisation verification | done |
| M3 Development experiments + freeze | done (protocol not reviewed by the owner before freezing) |
| M4 Frozen evaluation | STATUS_M4 |
| M5 Dashboard + report | STATUS_M5 |
| M6 Final review | STATUS_M6 |

## Licence

**Not yet chosen.** The project specification requires the owner to confirm
the licence before one is added. Until then, no licence is granted.

## AI assistance

Substantial parts of this repository were generated with an AI coding
assistant. See [`docs/AI_ASSISTANCE.md`](docs/AI_ASSISTANCE.md). No owner
mastery or independent implementation is claimed.
