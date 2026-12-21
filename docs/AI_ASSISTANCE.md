# AI Assistance Record

This project was developed with substantial assistance from an AI coding
assistant (Claude Code). This file separates the owner's contributions from
AI-generated work. It is updated at every milestone.

| Milestone | Owner contribution (confirmed) | AI-generated work | Owner review status |
|---|---|---|---|
| M0 | Project specification, research questions, scope, scientific-integrity requirements, choice of the primary sources S1–S4 | Literature search and metadata verification; source register; literature review and design mapping; hypotheses; conceptual model; MILP formulation; worked example and enumeration script; preliminary experimental design | Not reviewed. The owner replied "go ahead and finish the whole project" without answering the open decisions |
| M1 | — | SimPy model, synthetic demand generator, greedy policies P0/P1, metrics, M/M/c benchmark, tests | Not reviewed |
| M2 | — | MILP policies P2/P3 (truncation, merged and skipped stages, shortcuts, fallback), forecaster, optimisation verification tests | Not reviewed |
| M3 | — | Development experiments; calibration check; warm-up choice; α choice; experiment runner; seed governance; analysis code; freeze, verify and reproduce tools; experiment protocol; protocol freeze | **Protocol frozen without owner review** (see `docs/experiment_protocol.md`) |
| M4 | — | Execution of the frozen evaluation; statistical analysis; figures; SHA-256 manifests; sensitivity analyses; detection and versioned correction of an analysis defect (C1, `docs/corrections.md`) | Not reviewed |
| M5 | — | Dashboard; research report; V&V report; STRESS-DES checklist; learning guide | Not reviewed |
| M6 | — | Final review (clean install, tests, reproduction, integrity, dashboard smoke test, link, claim and citation audit; `docs/verification_and_validation.md` §6) | Not reviewed |

## Decisions the AI assistant took on the owner's behalf

These follow the owner's instruction to finish the project, using the defaults
recommended at Milestone 0:
- primary outcome Y (θ = 4 h, δ = 2 pp);
- strict lexicographic objective, with weight sensitivity;
- assumption A4 kept, with a sensitivity variant;
- P3 implemented;
- all decisions taken in M3 (`docs/experiment_protocol.md` §10).

The evaluation ran without the owner approving the frozen protocol, although
the project specification asked for that approval. Readers should take this
into account.

## Items left for the owner

- Choose a licence. No licence has been added.
- Create the `main` default branch. All work is on a development branch.
- Decide on repository visibility. Nothing has been made public.
- Review the research design, protocol and report.
- Complete the learning exercises. None is recorded as completed.

## Notes

- The AI assistant's literature notes are based on the access levels
  recorded in `docs/source_register.md`. The owner has not independently read
  the sources.
- No owner mastery or independent implementation is claimed anywhere in this
  repository. `docs/OWNER_LEARNING_GUIDE.md` §4 records exercises completed by
  the owner (none so far).
- The AI assistant found defect C1 (a non-deterministic bootstrap seed in the
  frozen analysis script) through its own reproduction check. It corrected the
  defect under the correction procedure in `docs/corrections.md`. The owner
  was not consulted.
- The AI assistant wrote the interpretation of the results (research report
  §§8–10, README summary). That includes how the S03 result against
  hypothesis H1 is framed. The owner should check it independently.
- During the evaluation, CI failed on the commits made before the results
  existed (step "Frozen results integrity"). That was expected, because the
  manifest did not exist yet. CI passes from commit 5cb35d4 onwards.
- Model identifiers of the AI system are deliberately not recorded in the
  repository.
