# Milestone 0 Report — Research Design

Date: 2026-12-18. Status: **submitted for owner review. Implementation has not started.**

## 1. What was done

- **Literature verification.**
  - All 40 registered DOIs were checked against Crossref and OpenAlex (title,
    authors, venue, volume, pages, year). Every DOI resolved to the expected work.
  - The full texts of S1 and S2 were read (PMC, CC BY 4.0).
  - For S3, the journal version was not accessible. The related WSC 2011
    version was read in full, and the 2013 article is cited at abstract level only.
  - For S4, the official STRESS-DES v1.1 checklist was read in full. The
    paper itself is cited at abstract level only.
  - Dijkstra et al. (2023): selected sections. All other sources: abstract only.
- **Design documents.**
  - Research questions and hypotheses, each with a mechanism, comparison,
    outcome, relevance threshold and non-support conditions.
  - Conceptual model: pathway, state machine, stochastic inputs, event
    ordering and information model, CRN stream design, accounting
    invariants, and an assumption register.
  - MILP formulation for P2, with exact constraints including a
    capacity-reduction overflow case. P0/P1 rules and the P3 proposal.
  - Preliminary experimental design: stages, seed isolation, scenario matrix
    S01–S10, metric definitions, statistical plan, failure handling.
- **Prototype check.** `scripts/m0_worked_example.py` solves the hand-worked
  instance:
  - by enumeration (7 feasible solutions, unique optimum);
  - by the P0/P1 rules; and
  - by sequential lexicographic MILP (SciPy 1.18.1 with HiGHS).

  The MILP and the enumeration agree. The example shows a concrete mechanism
  by which P2 can beat P1: eligibility-aware matching gives 2 admissions
  versus 1.

## 2. What was verified, and what was not

| Item | Verified? |
|---|---|
| DOI metadata of all registered sources | Yes (automated) |
| Content claims from S1, S2, Sargent 2011, STRESS-DES v1.1 | Read in full by the AI. **Not yet checked by the owner** |
| Content claims from abstract-only sources | Limited to abstract statements |
| P2 formulation on the worked example | Yes (enumeration = MILP) |
| P2 formulation in general, C3b overflow constraint, P3 constraint | **No**: Milestone 2 tests (random small-instance enumeration) |
| Any simulation behaviour | **No**: nothing has been implemented |

## 3. What failed or is incomplete

- The publisher site `tandfonline.com` refused automated access, so the full
  texts of Sargent (2013) and the STRESS paper (2019) were not read.
- No peer-reviewed quantification of routine Netherlands–Germany inpatient
  flows was found. The cross-border context rests mainly on pandemic-era
  Euregio studies.
- The search was targeted, not systematic. **No novelty claim is made.**

## 4. Assumptions introduced

See `docs/conceptual_model.md` §9 (A1–A9) and
`docs/literature_to_design.md` (class A rows). The most consequential are:
- A1: no reneging;
- A2: LOS independent of the treating hospital;
- A4: urgent patients ineligible for cross-border admission;
- A5: hourly decision epochs; and
- all numerical parameters.

## 5. Decisions needed from the owner

1. **Approve or revise the research questions and hypotheses**, in particular:
   - the primary outcome: share of the cohort with admission delay above θ = 4 h,
     travel time included;
   - the relevance threshold δ = 2 percentage points; and
   - the confirmatory family of 30 comparisons with Holm adjustment.
2. **Objective hierarchy for P2.** L1 (number admitted) ranks above L4
   (non-home allocations). Under this order the optimiser accepts more
   transfers to admit more patients (see the worked example). Is this the
   intended value ordering?
3. **Assumption A4** (urgent patients never transferred cross-border for
   admission): keep it, or make urgent patients eligible with some probability?
4. **P3 scope.** Implement P3 as proposed, or drop it and report RQ7 as not
   addressed?
5. **Licence.** For example MIT or BSD-3-Clause for code, and CC BY 4.0 for documentation.
6. **Repository.**
   - The GitHub repository `saeedzns/bordercare-sim` already exists and is
     empty.
   - This session can push only to branch `claude/dreamy-goodall-fljvk6`.
     Creating `main` as the default branch needs your permission (or you can
     merge the branch yourself).
   - Repository visibility will not be changed without your approval.
7. **Environment.** A personal cloud environment `bordercare-sim` was created
   (with your approval) to allow access to the PMC, publisher and STRESS hosts.

## 6. What you should review independently

- Read S1 §3–4 and S2 §3–4, and check the notes in `source_register.md`.
- Check the worked example by hand (`mathematical_formulation.md` §8).
- Check that the scenario matrix contains conditions unfavourable to
  collaboration (S04, S08, S09, S10). It is meant to.
- Check the information model (`conceptual_model.md` §5). It is the main
  safeguard against future-information leakage.

## 7. Files changed

New: `README.md`, `.gitignore`, `docs/source_register.md`,
`docs/literature_review.md`, `docs/literature_to_design.md`,
`docs/research_questions.md`, `docs/conceptual_model.md`,
`docs/mathematical_formulation.md`, `docs/preliminary_experimental_design.md`,
`docs/AI_ASSISTANCE.md`, `docs/milestone_0_report.md`,
`scripts/m0_worked_example.py`.

## 8. Scientific conclusions supported at this stage

None about healthcare or policy performance. Only the design is proposed.
