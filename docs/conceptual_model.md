# Conceptual Model — BorderCare-Sim

Status: **implemented (Milestones 1–2); not reviewed by the owner.** Changes made during development are listed in `docs/experiment_protocol.md` §10: warm-up 90 days, P3 α = 0.1. The code is in `src/bordercare/`.
Every numerical value here is an **illustrative assumption** (tag `[A]`) unless
it is tagged as a literature-informed choice (`[L: source id]`, see
`docs/source_register.md`). None of the parameters describe a real hospital,
region or health system. The network, the institutions and all patients are
fictional and synthetic.

Structure follows Robinson's (2008) definition of a conceptual model
(objectives, inputs, outputs, content, assumptions, simplifications) and the
STRESS-DES reporting items (Monks et al. 2019).

---

## 1. Purpose and scope

**Purpose.** To compare, under controlled synthetic conditions, how four
patient-allocation policies (P0–P3) affect timely hospital admission in a small
two-country network where hospital beds can be blocked by patients waiting
for aftercare.

**In scope**
- Admission to a general acute hospital bed: no ward or specialty detail.
- Discharge readiness, the need for aftercare, and bed-blocking while
  aftercare is unavailable.
- Aftercare stays (nursing or rehabilitation facility, modelled as one generic
  bed type).
- Cross-border admission and cross-border aftercare placement, with travel and
  administrative delays and eligibility restrictions.

**Out of scope** (deliberately, to keep the model explainable)
- Clinical outcomes: mortality, complications, health status, quality of care.
  Operational metrics are **not** proxies for these.
- Emergency department processes before the admission decision, ambulance
  logistics, and staffing or rostering (S1 models nurses; this model does not).
- Inter-hospital transfers of patients already in an acute bed. The
  specification forbids unnecessary transfers of patients under acute
  treatment, so the model never moves an admitted patient to another acute
  hospital.
- Reneging or diversion out of the network. Waiting patients wait until they
  are admitted. This is a conservative simplification: under overload, queues
  grow without bound within the finite horizon.
- Day-of-week effects, elective admissions, readmissions, and patient choice.
- Costs beyond a transparent illustrative proxy (travel minutes, placement counts).

## 2. Network (fictional)

| Identifier | Type | Region | Staffed capacity (preliminary) `[A]` |
|---|---|---|---|
| `H_NL` | acute hospital | NL (fictional Dutch region) | 60 beds |
| `H_DE` | acute hospital | DE (fictional German region) | 80 beds |
| `AC_NL` | aftercare facility | NL | 34 places |
| `AC_DE` | aftercare facility | DE | 45 places |

Two arrival streams: region NL and region DE. The country labels only set the
"cross-border" structure (two jurisdictions with administrative frictions).
They carry no empirical content. The capacity asymmetry is illustrative and
is varied in the scenario matrix.

Capacity rationale `[A]`: capacities are sized so that the baseline offered
load is about 0.85 of hospital beds before bed-blocking, and about 0.90 of
aftercare places. Under these loads aftercare is a plausible bottleneck and
the baseline sits in a moderately congested regime. Bagust et al. (1999) and
de Bruin et al. (2010) show that refusal risk rises steeply above about 85%
occupancy `[L: Bagust1999, deBruin2010]`. The final values are set in the
development stage by the pre-declared, policy-agnostic calibration rule in
`docs/preliminary_experimental_design.md` §4.

## 3. Patient pathway and states

```
             arrival (region r)
                   │
                   ▼
            ┌─────────────┐  decision epoch: assigned to hospital h
            │  WAITING    │──────────────────────────────┐
            └─────────────┘                              ▼
                                               ┌───────────────────┐
                                               │ IN_TRANSIT_TO_HOSP│ (bed at h reserved)
                                               └───────────────────┘
                                                         │ travel + admin delay elapses
                                                         ▼
                                               ┌───────────────────┐
                                               │   IN_TREATMENT    │ (bed at h occupied)
                                               └───────────────────┘
                                                         │ hospital LOS L_i elapses
                                 ┌───────────────────────┴──────────────────┐
                       b_i = 0   ▼                                 b_i = 1   ▼
                       ┌──────────────────┐                ┌──────────────────────────┐
                       │ DISCHARGED_HOME  │◄──┐            │ BLOCKING (ready, waiting │
                       └──────────────────┘   │            │ for aftercare; still     │
                                              │            │ occupies bed at h)       │
                                              │            └──────────────────────────┘
                                              │                        │ decision epoch: assigned aftercare a
                                              │                        ▼   (bed at h released NOW, place at a reserved)
                                              │            ┌──────────────────────────┐
                                              │            │ IN_TRANSIT_TO_AFTERCARE  │
                                              │            └──────────────────────────┘
                                              │                        │ travel delay elapses
                                              │                        ▼
                                              │            ┌──────────────────────────┐
                                              │            │      IN_AFTERCARE        │ (place at a occupied)
                                              │            └──────────────────────────┘
                                              │                        │ aftercare LOS M_i elapses
                                              └────────────────────────┘ (final discharge; place released)
```

Allowed transitions (anything else is a model error and must fail a test):

| From | To | Trigger | Resource effect |
|---|---|---|---|
| — | WAITING | arrival event | none |
| WAITING | IN_TRANSIT_TO_HOSP | policy assignment at epoch | reserve 1 bed at h |
| IN_TRANSIT_TO_HOSP | IN_TREATMENT | delay elapses | reservation → occupancy (no net change in committed beds) |
| IN_TREATMENT | DISCHARGED_HOME | LOS elapses and b_i = 0 | release bed at h |
| IN_TREATMENT | BLOCKING | LOS elapses and b_i = 1 | none (bed stays occupied) |
| BLOCKING | IN_TRANSIT_TO_AFTERCARE | policy assignment at epoch | release bed at h; reserve place at a |
| IN_TRANSIT_TO_AFTERCARE | IN_AFTERCARE | delay elapses | reservation → occupancy |
| IN_AFTERCARE | DISCHARGED_HOME | aftercare LOS elapses | release place at a |

Bed-blocking time for patient i: `B_i = t_i^{leave hosp} − t_i^{ready}` for
patients with `b_i = 1`, and 0 otherwise. Hospital beds are released only at
discharge home or at departure to aftercare. A blocking patient never releases
a bed early.

Simplification `[A]`: the hospital bed is released when the patient leaves for
aftercare, and the aftercare place is reserved from that moment. During the
aftercare transfer the place is therefore committed but empty, and no
capacity is double-counted.

## 4. Stochastic inputs (exogenous patient environment)

All exogenous quantities are sampled **before** the simulation starts, from
independently keyed random streams (§6). They do not depend on the policy.

| Symbol | Meaning | Preliminary distribution / value `[A]` | Justification |
|---|---|---|---|
| `λ_r(t)` | arrival intensity, region r (patients/day) | `λ̄_r · s(t) · M_r(d(t)) · S_r(t)` | NHPP, consistent with hospital-arrival evidence `[L: KimWhitt2014]` |
| `λ̄_r` | base rate | NL 10.2/day, DE 13.6/day | sized for about 0.85 offered bed load |
| `s(t)` | time-of-day profile | `1 + 0.5 sin(2π(t − 10 h)/24 h)`, mean 1 | transparent diurnal pattern |
| `M_r(d)` | daily demand multiplier | `exp(σ_d ε_r(d) − σ_d²/2)`, `ε_r` AR(1) with φ = 0.5, `corr(ε_NL, ε_DE) = ρ`; σ_d = 0.10, ρ = 0.3 | mean-1 lognormal noise; ρ controls regional correlation (RQ4) |
| `S_r(t)` | deterministic surge multiplier | 1 except in surge scenarios | interpretable scenario lever |
| `c_i` | priority class | urgent with p = 0.30, else standard | synthetic categories, not triage levels |
| `e_i^H` | eligible for cross-border admission | urgent: 0; standard: Bernoulli(0.7) | urgent patients are assumed to need the nearest hospital |
| `L_i` | hospital LOS (from bed arrival to discharge readiness) | lognormal, mean 5.0 d, CV 0.9 | lognormal and gamma/Weibull families fit LOS well `[L: Marazzi1998]` |
| `b_i` | needs aftercare | Bernoulli(0.25) | — |
| `M_i` | aftercare LOS | gamma, mean 12 d, shape 2 (CV 0.71) | right-skewed, positive |
| `e_i^A` | eligible for non-home aftercare | Bernoulli(0.6) | — |
| `τ_i^{e}` | realised travel time on edge e | `τ̄_e · V_{i,e}`, `V` lognormal mean 1, CV 0.3; `τ̄`: home hospital 0, cross-border hospital 90 min, home aftercare 30 min, cross-border aftercare 90 min | per-patient, per-edge draw, so routing choice does not shift other draws |
| `δ_i` | administrative delay for cross-border moves | exponential, mean 1 h | scenario S08 raises it |

Capacity schedule `κ_k(t)` for each facility k: staffed capacity, which can be
reduced temporarily (scenarios S06/S07). A reduction never evicts patients. It
only blocks new admissions until occupancy plus reservations fall below the
reduced capacity.

Hospital LOS does not depend on which hospital treats the patient `[A]`. This
is a strong simplification: it isolates allocation effects from differences
in treatment practice. Mesotten et al. (2022) report large practice
differences across one Euregio, which is a reason to state this assumption
explicitly `[L: Mesotten2022]`.

## 5. Decision timing and event ordering

- **Decision epochs** occur at `t_k = kΔ`, with `Δ = 1 h` (preliminary; finalised
  by runtime and sensitivity checks in Milestone 3). **All policies** decide
  only at epochs, see the same state snapshot, and use the same eligibility
  rules. Because no policy has a timing advantage, this keeps the comparison
  fair.
- **Event ordering at equal timestamps.** Events are processed in this priority order:
  1. releases: discharge home, aftercare completion, hospital-bed release;
  2. completions of transit (reservation becomes occupancy; LOS clock starts);
  3. arrivals of new patients and transitions to BLOCKING (discharge readiness);
  4. the decision epoch, which therefore sees every state change with timestamp ≤ `t_k`.
  Ties within a class are broken by patient id. Continuous distributions make
  exact ties improbable, except with epochs and in deterministic tests.
- **Information available at epoch t_k** (the *decision snapshot*), identical across policies:
  - for every facility: staffed capacity `κ_k(t_k)`, occupancy and reservations;
  - waiting patients: id, home region, priority class, cross-border
    eligibility, arrival time (and hence waited time);
  - blocking patients: id, home region, current hospital, eligibility, readiness time;
  - nominal travel times `τ̄_e` (not the realised `τ_i^e`), and nominal
    administrative delay;
  - (P3 only) the observed history of arrivals and releases up to `t_k`.
- **Never available**: future arrivals, realised LOS or remaining LOS of any
  patient, realised travel or administrative delays, future capacity changes.
  The snapshot object physically omits these fields. A test checks that no
  policy can reach the pre-generated patient table.
- **Execution.** Assignments are committed at once: a reservation is made at
  `t_k`, a hospital bed is released at `t_k` for aftercare departures, and the
  patient's transit process starts. Within one epoch, beds freed by aftercare
  departures may be used for admissions in the same epoch (in all policies).

## 6. Randomness and common random numbers

- A master seed `s` and a replication index `n` define
  `SeedSequence(s, spawn_key=(n, stream_id))` for each named stream (numpy
  `Generator(PCG64)`).
- Streams `[A]`: one per (region, purpose). Purposes are: arrival times, daily
  multipliers, priority class, eligibility (hospital), eligibility (aftercare),
  hospital LOS, aftercare need, aftercare LOS, travel variability per edge
  type, and administrative delay. Patient attributes are drawn from their own
  stream, in arrival order within a region. Changing the arrival rate in a
  scenario therefore changes which patients exist, but not the stream that
  generates, say, LOS draws.
- The full patient table (all attributes, including the potential delays on
  every edge) is generated once per (scenario, replication) and shared by
  every policy. **Policy-dependent event ordering cannot affect any random
  draw**, because the simulation itself draws nothing at run time.
- Consequence: P0–P3 comparisons within a scenario are fully paired (common
  random numbers) `[L: GlassermanYao1992]`. CRN is expected, but not
  guaranteed, to reduce the variance of differences. Glasserman & Yao give
  monotonicity conditions for CRN, and those may not hold under
  optimisation-based routing. The realised variance reduction will be
  reported, not assumed.

## 7. Resource accounting invariants

These are checked at every event in debug mode and in tests:

1. `occupied_k(t) + reserved_k(t) ≥ 0`, and new commitments never exceed staffed capacity:
   a commitment at k is only allowed if `occupied_k + reserved_k < κ_k(t)`.
2. Each patient id is in exactly one state at all times. No duplicates and no disappearance.
3. Conservation: `arrivals(t) = waiting + in_transit + in_treatment + blocking + in_aftercare + discharged` for every t.
4. A reservation is consumed by exactly one patient arrival (no double booking).
5. P0 never assigns a patient to a facility outside their home region.
6. No assignment on an edge for which the patient is ineligible.
7. A hospital bed is released only on discharge home or departure to aftercare.

## 8. Outputs (patient level, then aggregated per replication)

Per patient: arrival time, region, class, eligibility; the time of assignment,
destination hospital and arrival at the bed; readiness time; time of leaving
the hospital; aftercare facility, aftercare arrival and final discharge; and
the final state at the end of the run. Aggregation and outcome definitions are
in `docs/preliminary_experimental_design.md` §5. They are frozen in
`docs/experiment_protocol.md` at Milestone 3.

## 9. Assumption register (summary)

| # | Assumption | Type | Effect if wrong |
|---|---|---|---|
| A1 | No reneging or diversion out of the network | simplification | overstates queue growth under overload; all policies are affected equally |
| A2 | LOS independent of treating hospital | simplification | ignores practice variation across borders |
| A3 | Single generic bed type per facility | simplification | ignores specialty mismatch and pooling limits `[L: Bekker2017]` |
| A4 | Urgent patients ineligible for cross-border admission | illustrative | if false, collaboration could help urgent patients directly |
| A5 | Decisions only at hourly epochs | modelling choice | adds ≤ Δ wait to all policies equally |
| A6 | Bed released at departure to aftercare; aftercare place reserved during transit | modelling choice | — |
| A7 | No capacity eviction under temporary capacity reductions | modelling choice | — |
| A8 | Nominal travel times known; realised times unknown to policies | information model | — |
| A9 | All parameters synthetic | scope | results do not generalise to any real system |
