# Research Questions and Hypotheses

Status: **Milestone 0 draft, for owner review.** The hypotheses are stated
before any experiment has been run. They are frozen, with any revisions made
at the review, in `docs/experiment_protocol.md` at Milestone 3, before final
evaluation seeds are used.

The hypotheses describe the *expected mechanism* from the model's structure
and from the literature. They do not fix the desired result. Each states the
conditions under which it would **not** be supported. A non-supported or
inconclusive result will be reported with the same prominence as a supported
one.

All findings concern a **synthetic** model. "Improves access" always means
"reduces the model's operational delay metric", never a clinical or real-world effect.

---

## Common definitions (preliminary; final in the protocol)

- **Cohort**: all patients arriving during the 90-day observation window that
  follows the warm-up (preliminary 30 days; frozen at **90 days**, see
  `docs/experiment_protocol.md`), pooled over both regions unless stated otherwise.
- **Primary outcome `Y`**: proportion of the cohort whose *admission delay*
  exceeds the illustrative threshold θ = 4 h. Admission delay is the time from
  arrival to physical arrival at a hospital bed, including travel and
  administrative delay. θ is **not a clinical standard**. Patients not admitted
  by `t_i^{arr} + θ` count as delayed, whether or not they are admitted later.
  Arrivals continue during a 30-day follow-up (with no new cohort entries),
  so `Y` is fully observed for every cohort member and is free of censoring.
- **Unit of analysis**: independent replication n = 1..N. Policies are compared
  by paired differences `Δ_n = Y_{P,n} − Y_{P',n}` under common random numbers.
- **Practical relevance threshold** for `Y`: δ = 2.0 percentage points
  (illustrative, chosen before any results). The reasoning is that, in this
  synthetic model, a difference smaller than one in fifty patients is not
  treated as operationally meaningful.
- **Classification of a paired comparison**, using the multiplicity-adjusted
  confidence interval `CI` for the mean of `Δ` (protocol §Statistics):
  - *practically relevant improvement*: `CI ⊂ (−∞, −δ)`;
  - *statistically detectable but below relevance*: `CI ⊂ (−δ, 0)`;
  - *practically negligible (equivalent)*: `CI ⊂ (−δ, +δ)`;
  - *practically relevant deterioration*: `CI ⊂ (+δ, ∞)`;
  - *inconclusive*: any other case (the CI straddles a boundary).

## Primary research question (RQ1)

*Under uncertain demand and constrained hospital and aftercare capacity, when
does coordinated cross-border patient allocation improve timely access to
care relative to independent local planning?*

**H1 (confirmatory).** P1 has lower `Y` than P0, by more than δ, in scenarios
where one region has excess demand while the other has spare capacity: S03
(NL surge), S05 (asymmetric demand) and S06 (NL capacity reduction).
In S01 (baseline), the effect is positive but may be below δ.
- *Mechanism*: pooling idle capacity across the border, both directly
  (cross-border admission) and indirectly (cross-border aftercare frees
  blocked beds).
- *Comparison*: P1 vs P0, all scenarios.
- *Not supported if*: in S03, S05 and S06 the CI is not wholly below −δ, or
  the effect is inconclusive or adverse.
- *Expected limits*: in S04 (correlated surge) both regions are congested
  simultaneously, so the benefit may be negligible. In S09 (restricted
  eligibility), the benefit is expected to shrink.

## Secondary research questions

**RQ2 — value of optimisation over a heuristic.**
H2 (confirmatory comparison P2 vs P1; *direction not presumed*): the
difference is expected to be **small**. It is most likely to exceed δ in
scenarios with heterogeneous eligibility and high load (S09, S10), via the
matching effect shown in `docs/mathematical_formulation.md` §8.
- *Not supported (in the sense of "optimisation helps") if*: every scenario
  is negligible or inconclusive. That result would be reported as "no
  detectable practical benefit of the MILP in this network".
- Exploratory: weight-sensitivity variants (non-dominant transfer penalties);
  runtime cost per decision.

**RQ3 — aftercare bottlenecks.**
H3 (exploratory): reducing aftercare capacity (S07) increases bed-blocking
hours and `Y` under every policy. Collaboration (P1, P2) mitigates part of the
increase, through cross-border aftercare placements.
- *Measures*: bed-blocking hours per 1000 cohort patients, `Y`, mean waiting
  time, hospital occupancy.
- *Not supported if*: S07 vs S01 shows no increase in bed-blocking (this
  would also indicate a model problem to investigate). Mitigation is not
  supported if the P1 − P0 difference in S07 is not larger than in S01.

**RQ4 — surges, shortages, correlation.**
H4 (exploratory): the absolute benefit of P1 over P0 is larger in asymmetric
stress (S03, S05, S06) than in correlated stress (S04), and smaller still
when combined stress (S10) saturates both regions.
- *Not supported if*: the benefit in S04 is equal to or larger than in S03.

**RQ5 — transfer delays, administrative restrictions, asymmetric capacity.**
H5 (exploratory): higher transfer and administrative delays (S08) reduce the
benefit of P1 over P0 on `Y`. Under the delay-inclusive definition of
admission delay, they may even turn it into a deterioration for transferred
patients. Restricting eligibility (S09) reduces the benefit.
- *Not supported if*: S08 or S09 benefits are equal to or larger than S01.

**RQ6 — distributional effects.**
H6 (exploratory, *no direction presumed*): aggregate improvements may conceal
a deterioration for one region or class. The prime candidate is the
receiving region's own patients when its capacity absorbs the other region's
surge (DE patients in S03).
- *Measures*: `Y` by region and by priority class; transfer burden (share of
  a region's patients admitted outside the home region, and travel minutes).
- *Reported as*: per-region paired differences with CIs, and the
  *concealment indicator*: the aggregate effect is an improvement while one
  subgroup's effect has a CI wholly above +δ/2 (an illustrative, pre-declared
  subgroup threshold).
- *Not supported if*: no subgroup worsens anywhere. That would also be reported.

**RQ7 — forecast-aware allocation.**
H7 (confirmatory comparison P3 vs P2; *direction not presumed*): forecast-based
protection of local capacity reduces delay for local-only (ineligible)
patients in the receiving region. The aggregate `Y` change is expected to be
negligible or slightly adverse, because protected beds can stay idle.
- *Not supported (in the sense of "forecasting helps") if*: the aggregate `Y`
  is not better than P2 by more than δ in any scenario.
- Reported alongside: forecast MAE, and how often protection prevented a
  non-home admission.
- RQ7 is only addressed if P3 passes verification. If P3 is dropped, this
  will be documented and RQ7 reported as not addressed.

## Confirmatory family (for multiplicity control)

Three comparisons on the primary outcome `Y` in each of the 10 scenarios:
P1−P0, P2−P1 and P3−P2. That gives 30 paired comparisons. Holm–Bonferroni
adjustment is applied over this family. The family shrinks to 20 if P3 is not
implemented. Everything else is exploratory and is labelled as such.

## What the study cannot answer

- Whether any real cross-border collaboration would improve access or patient
  outcomes (no empirical validation).
- Clinical safety of transfers. The real-world literature on transfer safety
  is mixed and context-specific. One example: in a Dutch national ICU cohort,
  transfer was not associated with 180-day mortality after adjustment, while
  transferred patients differed systematically from non-transferred ones
  (abstract-level reading) `[L: Wortel2022]`. It is outside the
  model's scope.
- Optimal capacity levels or staffing.
