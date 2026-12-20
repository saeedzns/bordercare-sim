# Mathematical Formulation of the Allocation Policies

Status: **implemented and verified (Milestone 2).** This formulation was
proposed at Milestone 0 and checked against exhaustive enumeration on the
worked example in §8 (`scripts/m0_worked_example.py`). §9 records how it is
implemented (`src/bordercare/optimization.py`) and verified
(`tests/test_optimization.py`). The owner has not reviewed it.

Notation follows `docs/conceptual_model.md`. Time is in hours unless stated.

---

## 1. Sets and data at decision epoch t

| Symbol | Definition |
|---|---|
| `R = {NL, DE}` | regions |
| `H`, `A` | hospitals and aftercare facilities; `reg(k) ∈ R` for each facility k |
| `W_t` | waiting patients (arrived, not yet assigned) |
| `B_t` | blocking patients (discharge-ready, need aftercare, still occupying a bed) |
| `r_i` | home region of patient i |
| `h(j)` | hospital currently occupied by blocking patient j |
| `c_i ∈ {U, S}` | synthetic priority class (urgent or standard) |
| `ω_i = t − t_i^{arr}` | time waited so far by `i ∈ W_t` (hours) |
| `e_i^H, e_j^A ∈ {0,1}` | eligibility for a non-home hospital or a non-home aftercare facility |
| `κ_k` | staffed capacity of facility k at t |
| `o_k, ρ_k` | occupied and reserved (incoming) places at k |
| `f_k^+ = max(0, κ_k − o_k − ρ_k)` | free capacity |
| `v_k = max(0, o_k + ρ_k − κ_k)` | overflow after a temporary capacity reduction (≥ 0) |
| `τ̄_e` | nominal travel minutes on edge e (integer) |
| `χ ∈ {0,1}` | 1 if the policy allows cross-border allocation (P0: 0; P1–P3: 1) |

**Feasible edges** (eligibility by construction: ineligible variables do not exist)

- `E_i^H = {h ∈ H : reg(h) = r_i} ∪ {h ∈ H : reg(h) ≠ r_i, χ = 1, e_i^H = 1}`
- `E_j^A = {a ∈ A : reg(a) = r_j} ∪ {a ∈ A : reg(a) ≠ r_j, χ = 1, e_j^A = 1}`

A **non-home allocation** is an assignment to a facility outside the patient's
home region. This is the operational definition of a cross-border allocation
used in every policy and metric.

## 2. Decision variables

- `x_ih ∈ {0,1}`: waiting patient i is assigned to hospital `h ∈ E_i^H` at this epoch.
- `y_ja ∈ {0,1}`: blocking patient j is assigned to aftercare facility `a ∈ E_j^A`.
- `d_i, z_j ∈ {0,1}`: explicit defer variables (patient stays in its current state until a later epoch).
- `α_h ∈ {0,1}`: indicator "hospital h admits at least one patient". It is
  only needed when `v_h > 0` (see C3b).

## 3. Constraints (P2)

**C1 — at most one assignment (or defer) per patient per epoch**

  `Σ_{h∈E_i^H} x_ih + d_i = 1   ∀ i ∈ W_t`
  `Σ_{a∈E_j^A} y_ja + z_j = 1   ∀ j ∈ B_t`

**C2 — aftercare capacity (respects existing reservations)**

  `Σ_{j: a∈E_j^A} y_ja ≤ f_a^+   ∀ a ∈ A`

**C3 — hospital capacity with same-epoch reuse of beds freed by aftercare departures.**
Let `D_h = Σ_{j∈B_t: h(j)=h} Σ_a y_ja` be the number of departures from h.

- (C3a) if `v_h = 0`:  `Σ_i x_ih ≤ f_h^+ + D_h`
- (C3b) if `v_h > 0` (capacity was reduced below current commitments):
  `Σ_i x_ih ≤ N_h α_h` and `o_h + ρ_h − D_h + Σ_i x_ih ≤ κ_h + v_h (1 − α_h)`,
  where `N_h = |W_t|`. When `α_h = 0`, no admission is made and the second
  inequality holds trivially, because `κ_h + v_h = o_h + ρ_h`. When `α_h = 1`,
  admissions are allowed only while commitments after departures stay within
  the reduced capacity. Departures therefore first absorb the overflow and
  only then free beds. This rules out over-allocation without making the
  model infeasible.

**C4 — eligibility.** Enforced by the edge sets: no variable exists for an
ineligible or (under P0) cross-border edge.

**C5 — existing occupants.** Patients in treatment or in transit are not
decision objects. Their beds and places enter only through `o_k` and `ρ_k`, so
no constraint can release them. A blocking patient's bed is released only via
`y_ja = 1` (a legitimate transfer).

**C6 — flow conservation.** By C1 every patient in `W_t ∪ B_t` leaves the
epoch in exactly one state (assigned to one facility, or deferred). The
simulator applies the assignment and checks the global conservation identity
in `docs/conceptual_model.md` §7.

All constraints are hard. The objective never trades a constraint violation
for value.

## 4. Objective (P2): lexicographic, five integer-valued levels

All levels are integer-valued, which makes sequential lexicographic
optimisation exact up to a 0.5 tolerance.

| Level | Term | Direction | Unit | Interpretation |
|---|---|---|---|---|
| L1 | `Σ_i Σ_h x_ih` | max | patients | **timely access**: number of waiting patients admitted now |
| L2 | `Σ_i q_i Σ_h x_ih`, with `q_i = Q·1{c_i = U} + min(⌊ω_i⌋, Q−1)`, Q = 1000 | max | score points | **priority handling**: urgent before standard, then longer-waited first (whole hours) |
| L3 | `Σ_j Σ_a y_ja` | max | patients | **bed-blocking reduction**: aftercare placements beyond those already needed for L1 |
| L4 | `Σ_{(i,h): reg(h)≠r_i} x_ih + Σ_{(j,a): reg(a)≠r_j} y_ja` | min | allocations | **avoid unnecessary non-home allocations** |
| L5 | `Σ τ̄_{r_i,h} x_ih + Σ τ̄_{h(j),a} y_ja` | min | nominal minutes | **illustrative operational cost** (travel-time proxy) |

**Sequential procedure.** For k = 1..5, solve: optimise `L_k` subject to C1–C5
and `L_l ≥ L_l^* − 0.5` (or `≤ L_l^* + 0.5` for minimised levels) for all
`l < k`. Because each level is constrained to its optimum before the next
level is optimised, no lower-priority level can degrade a higher one.
A property test in Milestone 2 checks this on random small instances against
enumeration.

**Why these levels and this order.** The order follows the priorities in the
project specification. L1 before L2 means the number admitted is never reduced
to admit a higher-priority patient instead. Consider the pure admission
subproblem, with aftercare decisions fixed. There, the sets of patients that
can be admitted simultaneously form a transversal matroid. So any admissible
urgent patient belongs to some maximum-cardinality admission set, and the L2
optimisation over maximum sets reaches it. This is a standard matroid
property. It is stated here for the fixed-y subproblem only, and is not
claimed for the coupled problem.

**Weighted alternative and sensitivity.** A single weighted objective
`max Σ_k w_k s_k L_k` (with `s_k = ±1`) is equivalent to the lexicographic
order when every weight exceeds the maximum possible range of all
lower-priority terms combined. Pre-emptive weights become very large (about
10^9 or more), which raises numerical-tolerance concerns in floating-point
solvers. The **sequential** form is therefore the reference implementation.
The sensitivity analysis (exploratory, RQ2) uses *non-dominant* weights, for
example a non-home allocation penalty comparable to the value of one
admission. This lets the optimiser decline a cross-border admission, and
tests whether conclusions depend on the strict hierarchy.

**Known limitation (myopia).** P2 optimises one epoch at a time with no model
of future arrivals or releases. Under strict L1 priority it will always fill
any free eligible bed. P3 (§5) tests whether forecasts change this behaviour
for the better.

## 5. P3 — forecast-aware protection of local capacity (proposal)

P3 equals P2 plus one hedging rule, which is only implemented after P0–P2 pass
verification.

1. **Forecast** (from observed history only, up to `t`):
   - `λ̂_r(t, t+H_f)`: expected arrivals from region r over the next `H_f` hours. It
     combines an exponentially smoothed daily level (Gardner 1985 `[L: Gardner1985]`)
     with a time-of-day profile estimated from past hourly counts (moving
     average over the previous days).
   - `p̂_r`: observed share of arrivals from r that are *not* cross-border eligible.
   - `μ̂_h`: hospital bed releases per hour at h, a moving average over the last 7 days.
2. **Protection level** for hospital h with `r = reg(h)`:
   `π_h = max(0, ⌈ λ̂_r(t, t+H_f) · p̂_r − μ̂_h · H_f ⌉)`. This is the forecast net
   demand from local patients who can *only* use h.
3. **Constraint C7 (hard, conditional).** Non-home admissions into h may not
   push free beds below `π_h`. With indicator `β_h ∈ {0,1}`:
   `Σ_{i: r_i≠reg(h)} x_ih ≤ N_h β_h`, and
   `f_h^+ + D_h − Σ_i x_ih ≥ π_h β_h`.
   Local admissions are never restricted by C7.
4. `H_f` is a policy parameter, preliminarily 12 h. It will be fixed during
   development using **development seeds only**, chosen on forecast accuracy
   and not on the evaluation outcome.

P3 is evaluated only against P2 (RQ7). The incremental value of forecasting is
measured with forecast-quality diagnostics (MAE of `λ̂`) recorded alongside.
This rule could reduce access if forecasts are poor or if protection leaves
beds idle. That outcome would be a legitimate negative finding.

## 6. P0 and P1 decision rules (heuristics)

Both rules run in two passes at each epoch, using the same snapshot as P2.

1. **Aftercare pass.** Blocking patients are taken in order of (readiness
   time, id). Each patient tries the home-region facility first, then (if
   `χ = 1` and `e_j^A = 1`) the other facility. The patient is placed in the
   first facility with `f_a^+ > 0`. Each placement frees one bed at `h(j)` for
   the admission pass (respecting C3b overflow).
2. **Admission pass.** Waiting patients are taken in order of (urgent first,
   arrival time, id). Each patient tries the home hospital first, then (if
   `χ = 1` and `e_i^H = 1`) the other hospital, and takes the first free bed.

The ordering is deterministic and identical across runs. P0 is this rule with
`χ = 0`, and P1 with `χ = 1`. The contrast P1 − P0 therefore isolates
*permission to collaborate*. The contrast P2 − P1 isolates the *decision
algorithm* at identical information.

**Where P2 can beat P1.** The greedy rule fills home capacity first, without
looking ahead. With heterogeneous eligibility, an eligible patient can take
the last home bed that an ineligible patient needed, while a bed across the
border stays idle (worked example below). Without eligibility heterogeneity
and without aftercare coupling, the greedy rule is often optimal or close to
it in this two-hospital network. **A small or negligible P2 − P1 difference is
therefore a plausible result.**

## 7. Solver handling and fallback

- Solver: `scipy.optimize.milp` (HiGHS backend; Huangfu & Hall 2018
  `[L: HuangfuHall2018]`; Virtanen et al. 2020 `[L: SciPy2020]`). There is a
  time limit per solve (preliminary: 2 s), with `mip_rel_gap = 0`.
- Recorded per run, aggregated over epochs (as implemented): epochs,
  shortcut epochs, solver calls, optimal solves, timeouts, failures,
  fallbacks, total, mean and maximum solve time, maximum MIP gap, maximum
  number of variables, and for P3 the protection activity and forecast MAE.
  Per-epoch objective levels are available in the decision info, but they are
  not archived.
- **Fallback.** If any level returns anything other than "optimal" (timeout,
  numerical failure, infeasible), the epoch decision reverts to the P1 rule
  for that epoch. The fallback event and its cause are logged and counted.
  A P1 decision is always feasible, and so is defer-all. P2 with zero cross-border
  edges is never infeasible, because `d_i = z_j = 1` and `α = β = 0` is always
  a feasible solution.
- **Trivial-epoch shortcut (verified in M2, see §9.3).** If every
  waiting patient can be admitted at home and every blocking patient placed at
  home, then the all-home assignment attains the best possible L1, L2 and L3
  and the minimum L4 = 0 and L5. The solver call may then be skipped. This is
  provably optimal: all patients are assigned, and no non-home or travel cost
  is incurred beyond the fixed home-edge minutes. It will be checked against
  the solver and its frequency will be reported.

## 8. Hand-worked example

**Instance.** `H_NL` has 0 free beds and `H_DE` has 1. `AC_NL` has 0 free
places and `AC_DE` has 1. There is no overflow.

- R: blocking in `H_NL`, home NL, aftercare-eligible cross-border (`e^A = 1`).
- A: waiting, home NL, standard, cross-border eligible, waited 6.0 h → `q_A = 6`.
- B: waiting, home NL, standard, **not** eligible, waited 2.0 h → `q_B = 2`.

**Variables.** `x_{A,NL}, x_{A,DE}, x_{B,NL}` (`x_{B,DE}` does not exist: B is
ineligible), `y_{R,NL}, y_{R,DE}`.

**Constraints.**
- C1: `x_{A,NL} + x_{A,DE} ≤ 1`; `x_{B,NL} ≤ 1`; `y_{R,NL} + y_{R,DE} ≤ 1`.
- C2: `y_{R,NL} ≤ 0`; `y_{R,DE} ≤ 1`.
- C3a: `H_NL`: `x_{A,NL} + x_{B,NL} ≤ 0 + (y_{R,NL} + y_{R,DE})`;
  `H_DE`: `x_{A,DE} ≤ 1`.

**Enumeration.** There are 7 feasible solutions. Levels are shown as
(L1, L2, L3, L4, L5), with L4 and L5 as costs:

| # | x | y | L1 | L2 | L3 | L4 | L5 (min) |
|---|---|---|---|---|---|---|---|
| 1 | A→H_DE, B→H_NL | R→AC_DE | **2** | 8 | 1 | 2 | 180 |
| 2 | A→H_NL | R→AC_DE | 1 | 6 | 1 | 1 | 90 |
| 3 | A→H_DE | R→AC_DE | 1 | 6 | 1 | 2 | 180 |
| 4 | A→H_DE | — | 1 | 6 | 0 | 1 | 90 |
| 5 | B→H_NL | R→AC_DE | 1 | 2 | 1 | 1 | 90 |
| 6 | — | R→AC_DE | 0 | 0 | 1 | 1 | 90 |
| 7 | — | — | 0 | 0 | 0 | 0 | 0 |

**Results.**
- **P0** (`χ = 0`): R cannot be placed, so `H_NL` stays full and A and B wait.
  0 admissions (solution 7). The DE bed and the DE aftercare place stay idle.
- **P1** (greedy): R → `AC_DE` frees one `H_NL` bed. A (earlier arrival) takes
  it, and B (ineligible) waits. 1 admission (solution 2). The `H_DE` bed stays idle.
- **P2** (lexicographic MILP): solution 1 is the unique L1 optimum, with 2
  admissions. It requires two non-home allocations (R and A) and 180 nominal
  travel minutes. Optimisation trades higher transfer burden (L4, L5) for
  access (L1), exactly as the hierarchy prescribes. Whether that trade is
  desirable is a value judgement, tested in the weight-sensitivity analysis.

`scripts/m0_worked_example.py` reproduces this table by enumeration. It also
solves the sequential MILP with HiGHS and asserts that the two optima agree.

## 9. Implementation notes (Milestone 2)

These notes record how `src/bordercare/optimization.py` implements §3–§5.
Each item is verified by a test in `tests/test_optimization.py`.

1. **Exact candidate truncation.** Waiting patients are grouped by (home region,
   priority class, effective cross-border eligibility). Members of a group have
   the same feasible edges and the same L1, L3, L4 and L5 coefficients. Their L2
   score does not increase with arrival order. An exchange argument shows that
   some lexicographic optimum only assigns the `K_g` earliest members of each
   group, where `K_g = Σ_{h reachable} max(0, f_h^+ − v_h + min(|B_h|, Σ_a g_a^+))`
   is an upper bound on the beds the group can obtain. Blocking patients are
   grouped by (hospital, home region, eligibility) and truncated to the free
   aftercare places they can reach. Equality of all five optimal levels with and
   without truncation is tested on 40 random instances (`test_truncation_is_exact`).
2. **Canonical assignment.** Within a group the solver may choose any of several
   equivalent patients. The implementation assigns the earliest arrivals (or
   earliest discharge-ready patients) and fills home facilities first. This
   leaves every objective level unchanged and makes decisions deterministic.
3. **Exact shortcuts.**
   - If no candidate edge exists, the decision is "defer all".
   - If the home-only greedy rule already assigns every waiting and every
     blocking patient, that assignment is the unique lexicographic optimum:
     L1 and L3 are at their upper bounds and L4 = 0 forces home edges, which are
     unique per patient. The same holds under P3, because C7 never restricts
     local admissions.
   - Equivalence of simulations with and without shortcuts is tested for P2
     and P3 (`test_shortcuts_are_exact`).
4. **C7 with overflow.** For consistency with C3b, the free capacity in C7 is
   measured as `f_h^+ − v_h`, which equals `f_h^+` whenever `v_h = 0`. The form
   used is `Σ_i x_ih − D_h + (π_h + M) β_h ≤ f_h^+ − v_h + M` with
   `M = v_h + |W_t|`.
5. **Validation against enumeration.** The full MILP (all five sequential levels,
   C3b with overflow, and C7 in one third of the instances) is compared with
   exhaustive enumeration on 60 random instances (`test_milp_matches_enumeration`).
6. **Fallback.** If any level returns a non-optimal status (time limit 2 s per
   level, or solver failure), that epoch uses the P1 rule. The fallback is
   counted in the diagnostics (`test_solver_failure_falls_back_to_p1`).
7. **Forecast (P3).** The level is simple exponential smoothing of daily
   local-only arrival counts (completed days only). The hour-of-day profile
   comes from the last 28 completed days, and releases are averaged over the
   last 7 days. Protection is `π_h = max(0, ⌈λ̂_r(t, t+H_f) − μ̂_h H_f⌉)`, where
   `λ̂_r` already counts only local-only arrivals, so the factor `p̂_r` of §5 is
   implicit. The forecast MAE is evaluated after the fact and reported.
8. **Merged and skipped stages (exact).** Levels (L1, L2) and (L4, L5) are
   each optimised in one solve using exact integer weights, with
   `W1 = Σq + 1 > range(L2)` and `W4 = Σ minutes + 1 > range(L5)`. Nominal
   minutes are integers. After each stage every level is fixed separately. A
   stage is skipped if the incumbent already attains a proven bound:
   - L3 equals `min(#blocking candidates, Σ free aftercare)`; or
   - L4 = 0 and L5 = `L1·min x-minutes + L3·min y-minutes`.

   The skipped levels are still fixed. Equality of all five optimal levels
   with the five-stage procedure is tested on 40 random instances
   (`test_merged_stages_equal_five_stage_procedure`), and with enumeration on
   60 instances.
