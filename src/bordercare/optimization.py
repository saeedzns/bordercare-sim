"""P2/P3: epoch-wise collaborative allocation by mixed-integer linear programming.

Formulation: docs/mathematical_formulation.md. Solver: ``scipy.optimize.milp``
(HiGHS). The model only uses the :class:`~bordercare.entities.Snapshot`.

Implementation notes (all verified in ``tests/test_optimization.py``):

* **Candidate truncation (exact).** Waiting patients are grouped by (home
  region, priority class, effective cross-border eligibility); members of a
  group have identical feasible edges and identical L1/L3/L4/L5 coefficients
  and differ only in their L2 score, which is non-increasing in arrival
  order. By an exchange argument some lexicographically optimal solution only
  uses the ``K_g`` earliest arrivals of each group, where ``K_g`` is an upper
  bound on the beds the group could possibly obtain. Blocking patients are
  grouped by (hospital, home region, eligibility); members are identical in
  every level. Truncation keeps the MILP small even with long queues.
* **Canonical assignment.** Within a group the solver may pick any of several
  equivalent patients; decisions are canonicalised so that the earliest
  arrivals (or earliest discharge-ready patients) are assigned, home
  facility first. This does not change any objective level.
* **Lexicographic optimisation** by five sequential solves; each level is
  fixed (integer tolerance 0.5) before optimising the next.
* **Shortcuts (exact).** If no candidate edge has capacity the decision is
  "defer all". If the home-only greedy rule assigns *every* waiting and
  blocking patient, that assignment is the unique lexicographic optimum
  (L1-L3 at their maxima, L4 = 0 forces home edges, which are unique per patient).
* **Fallback.** Any non-optimal solver status (time limit, failure) at any
  level reverts that epoch to the P1 greedy rule; this is counted.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .entities import BlockingPatient, Decision, Snapshot, WaitingPatient
from .policies import Policy, greedy_decision

LEVEL_NAMES = ("L1_admissions", "L2_priority", "L3_aftercare", "L4_non_home", "L5_minutes")


@dataclass
class Problem:
    """One epoch's allocation instance (after truncation)."""

    hospitals: list[str]
    aftercare: list[str]
    region: dict[str, str]
    free: dict[str, int]
    overflow: dict[str, int]
    waiting: list[WaitingPatient]  # candidates
    blocking: list[BlockingPatient]  # candidates
    q: list[int]  # L2 score per waiting candidate
    x_edges: list[tuple[int, str]]  # (index into waiting, hospital)
    y_edges: list[tuple[int, str]]  # (index into blocking, aftercare)
    x_minutes: list[float]
    y_minutes: list[float]
    x_nonhome: list[int]
    y_nonhome: list[int]
    protection: dict[str, int] = field(default_factory=dict)  # P3: pi_h
    n_waiting_total: int = 0
    n_blocking_total: int = 0

    # ---- level values of an explicit solution (used by enumeration tests) ----
    def levels(self, xs: set[int], ys: set[int]) -> tuple[int, int, int, int, int]:
        """(L1, L2, L3, L4, L5) for sets of chosen x/y edge indices."""
        return (
            len(xs),
            sum(self.q[self.x_edges[e][0]] for e in xs),
            len(ys),
            sum(self.x_nonhome[e] for e in xs) + sum(self.y_nonhome[e] for e in ys),
            int(round(sum(self.x_minutes[e] for e in xs) + sum(self.y_minutes[e] for e in ys))),
        )

    def feasible(self, xs: set[int], ys: set[int]) -> bool:
        """Direct (non-matrix) feasibility check of constraints C1-C3 and C7."""
        wi = [self.x_edges[e][0] for e in xs]
        bj = [self.y_edges[e][0] for e in ys]
        if len(set(wi)) < len(wi) or len(set(bj)) < len(bj):
            return False
        for a in self.aftercare:
            if sum(1 for e in ys if self.y_edges[e][1] == a) > self.free[a]:
                return False
        for h in self.hospitals:
            dep = sum(1 for e in ys if self.blocking[self.y_edges[e][0]].hospital == h)
            adm = [e for e in xs if self.x_edges[e][1] == h]
            if adm and len(adm) > self.free[h] - self.overflow[h] + dep:
                return False
            pi = self.protection.get(h, 0)
            cross = [e for e in adm if self.x_nonhome[e]]
            if pi > 0 and cross:
                if self.free[h] - self.overflow[h] + dep - len(adm) < pi:
                    return False
        return True


def build_problem(
    snap: Snapshot,
    cross_border: bool,
    priority_base: int = 1000,
    protection: dict[str, int] | None = None,
    truncate: bool = True,
) -> Problem:
    fac = snap.facilities
    hospitals, aftercare = snap.hospitals(), snap.aftercare()
    region = {n: s.region for n, s in fac.items()}
    free = {n: s.free for n, s in fac.items()}
    overflow = {n: s.overflow for n, s in fac.items()}
    free_ac_total = sum(free[a] for a in aftercare)
    n_block_in = {h: sum(1 for b in snap.blocking if b.hospital == h) for h in hospitals}
    upper = {
        h: max(0, free[h] - overflow[h] + min(n_block_in[h], free_ac_total)) for h in hospitals
    }

    def h_edges(w: WaitingPatient) -> list[str]:
        return [h for h in hospitals if region[h] == w.region or (cross_border and w.elig_cross)]

    def a_edges(b: BlockingPatient) -> list[str]:
        return [a for a in aftercare if region[a] == b.region or (cross_border and b.elig_cross)]

    # group + truncate waiting patients
    groups: dict[tuple, list[WaitingPatient]] = {}
    for w in sorted(snap.waiting, key=lambda w: (w.t_arr, w.pid)):
        groups.setdefault((w.region, w.urgent, cross_border and w.elig_cross), []).append(w)
    waiting: list[WaitingPatient] = []
    for members in groups.values():
        k = sum(upper[h] for h in h_edges(members[0])) if truncate else len(members)
        waiting.extend(members[:k])
    bgroups: dict[tuple, list[BlockingPatient]] = {}
    for b in sorted(snap.blocking, key=lambda b: (b.t_ready, b.pid)):
        bgroups.setdefault((b.hospital, b.region, cross_border and b.elig_cross), []).append(b)
    blocking: list[BlockingPatient] = []
    for members in bgroups.values():
        k = sum(free[a] for a in a_edges(members[0])) if truncate else len(members)
        blocking.extend(members[:k])

    q = [
        priority_base * int(w.urgent) + min(int(math.floor(snap.t - w.t_arr)), priority_base - 1)
        for w in waiting
    ]
    x_edges, x_min, x_nh = [], [], []
    for i, w in enumerate(waiting):
        for h in h_edges(w):
            x_edges.append((i, h))
            x_min.append(snap.nominal_minutes[(w.region, h)])
            x_nh.append(int(region[h] != w.region))
    y_edges, y_min, y_nh = [], [], []
    for j, b in enumerate(blocking):
        for a in a_edges(b):
            y_edges.append((j, a))
            y_min.append(snap.nominal_minutes[(b.hospital, a)])
            y_nh.append(int(region[a] != b.region))
    return Problem(
        hospitals, aftercare, region, free, overflow, waiting, blocking, q,
        x_edges, y_edges, x_min, y_min, x_nh, y_nh, dict(protection or {}),
        len(snap.waiting), len(snap.blocking),
    )  # fmt: skip


@dataclass
class SolveResult:
    ok: bool
    status: int
    message: str
    levels: tuple[int, ...]
    x: np.ndarray
    y: np.ndarray
    runtime_s: float
    n_solves: int
    max_gap: float


def _matrices(p: Problem):
    """Constraint matrix rows (A, lb, ub) and variable layout."""
    nx, ny = len(p.x_edges), len(p.y_edges)
    over_h = [h for h in p.hospitals if p.overflow[h] > 0]
    prot_h = [
        h
        for h in p.hospitals
        if p.protection.get(h, 0) > 0
        and any(p.x_nonhome[e] and p.x_edges[e][1] == h for e in range(nx))
    ]
    n_alpha, n_beta = len(over_h), len(prot_h)
    n = nx + ny + n_alpha + n_beta
    rows, lb, ub = [], [], []

    def row() -> np.ndarray:
        return np.zeros(n)

    for i in range(len(p.waiting)):  # C1
        r = row()
        for e, (wi, _) in enumerate(p.x_edges):
            if wi == i:
                r[e] = 1
        rows.append(r), lb.append(-np.inf), ub.append(1)
    for j in range(len(p.blocking)):
        r = row()
        for e, (bj, _) in enumerate(p.y_edges):
            if bj == j:
                r[nx + e] = 1
        rows.append(r), lb.append(-np.inf), ub.append(1)
    for a in p.aftercare:  # C2
        r = row()
        for e, (_, aa) in enumerate(p.y_edges):
            if aa == a:
                r[nx + e] = 1
        rows.append(r), lb.append(-np.inf), ub.append(p.free[a])

    def adm_dep(h: str) -> np.ndarray:
        r = row()
        for e, (_, hh) in enumerate(p.x_edges):
            if hh == h:
                r[e] = 1
        for e, (bj, _) in enumerate(p.y_edges):
            if p.blocking[bj].hospital == h:
                r[nx + e] = -1
        return r  # sum x_ih - D_h

    n_w = max(len(p.waiting), 1)
    for h in p.hospitals:  # C3
        r = adm_dep(h)
        if p.overflow[h] == 0:
            rows.append(r), lb.append(-np.inf), ub.append(p.free[h])
        else:
            k = nx + ny + over_h.index(h)
            r1 = row()
            r1[:nx] = [1 if hh == h else 0 for (_, hh) in p.x_edges]
            r1[k] = -n_w
            rows.append(r1), lb.append(-np.inf), ub.append(0)  # sum x <= N alpha
            r2 = r.copy()
            r2[k] = p.overflow[h]
            rows.append(r2), lb.append(-np.inf), ub.append(0)  # sum x - D + v alpha <= 0
    for h in prot_h:  # C7 (P3)
        k = nx + ny + n_alpha + prot_h.index(h)
        pi, v = p.protection[h], p.overflow[h]
        big_m = v + n_w
        r1 = row()
        r1[:nx] = [1 if (hh == h and p.x_nonhome[e]) else 0 for e, (_, hh) in enumerate(p.x_edges)]
        r1[k] = -n_w
        rows.append(r1), lb.append(-np.inf), ub.append(0)
        r2 = adm_dep(h)
        r2[k] = pi + big_m
        rows.append(r2), lb.append(-np.inf), ub.append(p.free[h] - v + big_m)
    return rows, lb, ub, n, nx, ny


def level_vectors(p: Problem, n: int) -> list[np.ndarray]:
    """Objective vectors of L1..L5, each to be MAXIMISED (L4/L5 negated)."""
    nx, ny = len(p.x_edges), len(p.y_edges)
    vecs = [np.zeros(n) for _ in range(5)]
    vecs[0][:nx] = 1
    vecs[1][:nx] = [p.q[i] for i, _ in p.x_edges]
    vecs[2][nx : nx + ny] = 1
    vecs[3][:nx] = -np.asarray(p.x_nonhome, float)
    vecs[3][nx : nx + ny] = -np.asarray(p.y_nonhome, float)
    vecs[4][:nx] = -np.asarray(p.x_minutes, float)
    vecs[4][nx : nx + ny] = -np.asarray(p.y_minutes, float)
    return vecs


def solve_lexicographic(p: Problem, time_limit_s: float = 2.0, merged: bool = True) -> SolveResult:
    """Sequential lexicographic optimisation of L1..L5.

    With ``merged=True`` adjacent levels are combined with exact integer weights:
    (L1, L2) as ``W1*L1 + L2`` with ``W1 = sum(q) + 1`` (> range of L2), and
    (L4, L5) as ``W4*L4 + L5`` with ``W4 = sum(minutes) + 1`` (> range of L5,
    requires integer nominal minutes). This is equivalent to the 5-stage
    procedure (same optimal levels) but needs 3 solver calls instead of 5.
    After each stage every level of that stage is fixed separately.
    """
    rows, lb, ub, n, nx, ny = _matrices(p)
    t0 = time.perf_counter()
    if nx + ny == 0:  # nothing can be assigned
        return SolveResult(True, 0, "empty", (0, 0, 0, 0, 0), np.zeros(0, int),
                           np.zeros(0, int), 0.0, 0, 0.0)  # fmt: skip
    vecs = level_vectors(p, n)  # all to be maximised
    minutes_int = all(float(m).is_integer() for m in p.x_minutes + p.y_minutes)
    if merged and minutes_int:
        w1 = float(sum(p.q[i] for i, _ in p.x_edges) + 1)
        w4 = float(sum(p.x_minutes) + sum(p.y_minutes) + 1)
        stages = [((0, 1), w1 * vecs[0] + vecs[1]), ((2,), vecs[2]),
                  ((3, 4), w4 * vecs[3] + vecs[4])]  # fmt: skip
    else:
        stages = [((k,), vecs[k]) for k in range(5)]
    A = list(rows)
    lbs, ubs = list(lb), list(ub)
    best = [0] * 5
    res = None
    max_gap = 0.0
    # Proven bounds used to skip a stage when the incumbent already attains them:
    # L3 <= min(#blocking candidates with an edge, total free aftercare);
    # L4 >= 0 and L5 >= L1 * min x-minutes + L3 * min y-minutes.
    n_blk = len({j for j, _ in p.y_edges})
    ub3 = min(n_blk, sum(p.free[a] for a in p.aftercare))
    min_xm = min(p.x_minutes) if p.x_minutes else 0.0
    min_ym = min(p.y_minutes) if p.y_minutes else 0.0
    n_solves = 0
    xr = None
    for k, (levels, c) in enumerate(stages):
        if xr is not None:
            l1 = float(vecs[0] @ xr)
            l3 = float(vecs[2] @ xr)
            if levels == (2,) and round(l3) == ub3:
                skip = True
            elif levels[0] == 3 and 2 not in levels and round(-float(vecs[3] @ xr)) == 0:
                skip = round(-float(vecs[4] @ xr)) == round(l1 * min_xm + l3 * min_ym)
            else:
                skip = False
            if skip:  # incumbent provably optimal for this stage's levels: fix them
                for lv in levels:
                    best[lv] = int(round(float(vecs[lv] @ xr)))
                    A.append(vecs[lv])
                    lbs.append(best[lv] - 0.5)
                    ubs.append(np.inf)
                continue
        n_solves += 1
        res = milp(
            -c,
            integrality=np.ones(n),
            bounds=Bounds(0, 1),
            constraints=LinearConstraint(np.vstack(A), lbs, ubs) if A else (),
            options={"time_limit": time_limit_s, "mip_rel_gap": 0.0, "disp": False},
        )
        gap = getattr(res, "mip_gap", None)
        if gap is not None and np.isfinite(gap):
            max_gap = max(max_gap, float(gap))
        if res.status != 0 or res.x is None:
            return SolveResult(
                False, int(res.status), f"stage {k + 1}: {res.message}", tuple(best),
                np.zeros(nx), np.zeros(ny), time.perf_counter() - t0, n_solves, max_gap,
            )  # fmt: skip
        xr = np.round(res.x)
        for lv in levels:  # fix each level of this stage at its attained value
            val = int(round(float(vecs[lv] @ xr)))
            best[lv] = val
            A.append(vecs[lv])
            lbs.append(val - 0.5)
            ubs.append(np.inf)
    res_x = xr
    x = res_x[:nx].astype(int)
    y = res_x[nx : nx + ny].astype(int)
    lv = (best[0], best[1], best[2], -best[3], -best[4])
    return SolveResult(True, 0, "optimal", lv, x, y, time.perf_counter() - t0, n_solves,
                       max_gap)  # fmt: skip


def solve_weighted(p: Problem, weights: dict[str, float], time_limit_s: float = 2.0):
    """Single weighted objective (sensitivity analysis; NOT the reference P2).

    maximise  w_adm*L1 + w_pri*L2 + w_blk*L3 - w_nh*L4 - w_min*L5
    """
    rows, lb, ub, n, nx, ny = _matrices(p)
    if nx + ny == 0:
        return SolveResult(True, 0, "empty", (), np.zeros(0, int), np.zeros(0, int), 0.0, 0, 0.0)
    v = level_vectors(p, n)
    c = (
        weights["admission"] * v[0]
        + weights["priority"] * v[1]
        + weights["aftercare"] * v[2]
        + weights["non_home"] * v[3]
        + weights["minutes"] * v[4]
    )
    t0 = time.perf_counter()
    res = milp(
        -c,
        integrality=np.ones(n),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(np.vstack(rows), lb, ub) if rows else (),
        options={"time_limit": time_limit_s, "mip_rel_gap": 0.0, "disp": False},
    )
    ok = res.status == 0 and res.x is not None
    x = np.round(res.x[:nx]).astype(int) if ok else np.zeros(nx, int)
    y = np.round(res.x[nx : nx + ny]).astype(int) if ok else np.zeros(ny, int)
    return SolveResult(ok, int(res.status), str(res.message), (), x, y,
                       time.perf_counter() - t0, 1, 0.0)  # fmt: skip


def to_decision(p: Problem, x: np.ndarray, y: np.ndarray) -> Decision:
    """Canonicalise a solution: earliest patients within each group are assigned
    (home facility first). Objective levels are unchanged (see module docstring)."""
    dec = Decision()
    # waiting: count per (group, hospital)
    count: dict[tuple, dict[str, int]] = {}
    members: dict[tuple, list[WaitingPatient]] = {}
    for w in p.waiting:
        members.setdefault((w.region, w.urgent, w.elig_cross), []).append(w)
    for e, val in enumerate(x):
        if val:
            w = p.waiting[p.x_edges[e][0]]
            g = (w.region, w.urgent, w.elig_cross)
            count.setdefault(g, {})
            count[g][p.x_edges[e][1]] = count[g].get(p.x_edges[e][1], 0) + 1
    for g, per_h in count.items():
        queue = iter(sorted(members[g], key=lambda w: (w.t_arr, w.pid)))
        for h in sorted(per_h, key=lambda h: (p.region[h] != g[0], h)):
            for _ in range(per_h[h]):
                dec.admissions.append((next(queue).pid, h))
    bcount: dict[tuple, dict[str, int]] = {}
    bmembers: dict[tuple, list[BlockingPatient]] = {}
    for b in p.blocking:
        bmembers.setdefault((b.hospital, b.region, b.elig_cross), []).append(b)
    for e, val in enumerate(y):
        if val:
            b = p.blocking[p.y_edges[e][0]]
            g = (b.hospital, b.region, b.elig_cross)
            bcount.setdefault(g, {})
            bcount[g][p.y_edges[e][1]] = bcount[g].get(p.y_edges[e][1], 0) + 1
    for g, per_a in bcount.items():
        queue = iter(sorted(bmembers[g], key=lambda b: (b.t_ready, b.pid)))
        for a in sorted(per_a, key=lambda a: (p.region[a] != g[1], a)):
            for _ in range(per_a[a]):
                dec.placements.append((next(queue).pid, a))
    return dec


class MilpPolicy(Policy):
    """P2 (myopic lexicographic MILP) and P3 (P2 + forecast-based protection)."""

    def __init__(self, name: str, spec: dict):
        from .forecasting import ProtectionForecaster

        self.name = name
        self.cross_border = bool(spec.get("cross_border", True))
        m = spec.get("milp", {})
        self.time_limit_s = float(m.get("time_limit_s", 2.0))
        self.priority_base = int(m.get("priority_base", 1000))
        self.weights = m.get("weights")  # None -> lexicographic reference
        fc = spec.get("forecast")
        self.forecaster = ProtectionForecaster(**fc) if fc else None
        self.needs_history = self.forecaster is not None
        self.force_solver = False  # tests: disable shortcuts
        self.reset()

    def reset(self) -> None:
        self.diag = {
            "epochs": 0,
            "shortcut_none": 0,
            "shortcut_home": 0,
            "solved": 0,
            "solver_calls": 0,
            "optimal": 0,
            "timeouts": 0,
            "failures": 0,
            "fallbacks": 0,
            "runtime_total_s": 0.0,
            "runtime_max_s": 0.0,
            "max_gap": 0.0,
            "max_vars": 0,
            "protection_epochs": 0,
            "protection_mean": 0.0,
        }
        self._prot_sum = 0.0
        if self.forecaster is not None:
            self.forecaster.reset()

    def decide(self, snap: Snapshot) -> Decision:
        d = self.diag
        d["epochs"] += 1
        prot = None
        if self.forecaster is not None:
            prot = self.forecaster.protection(snap)
            if any(v > 0 for v in prot.values()):
                d["protection_epochs"] += 1
            self._prot_sum += sum(prot.values())
        if not self.force_solver:
            home = greedy_decision(snap, cross_border=False)
            if len(home.admissions) == len(snap.waiting) and len(home.placements) == len(
                snap.blocking
            ):
                d["shortcut_home"] += 1
                return home
        p = build_problem(snap, self.cross_border, self.priority_base, prot)
        if not p.x_edges and not p.y_edges and not self.force_solver:
            d["shortcut_none"] += 1
            return Decision()
        d["solved"] += 1
        d["max_vars"] = max(d["max_vars"], len(p.x_edges) + len(p.y_edges))
        if self.weights is None:
            res = solve_lexicographic(p, self.time_limit_s)
        else:
            res = solve_weighted(p, self.weights, self.time_limit_s)
        d["solver_calls"] += res.n_solves
        d["runtime_total_s"] += res.runtime_s
        d["runtime_max_s"] = max(d["runtime_max_s"], res.runtime_s)
        d["max_gap"] = max(d["max_gap"], res.max_gap)
        if res.ok:
            d["optimal"] += 1
            dec = to_decision(p, res.x, res.y)
            dec.info = {"levels": res.levels}
            return dec
        if res.status == 1:
            d["timeouts"] += 1
        else:
            d["failures"] += 1
        d["fallbacks"] += 1
        dec = greedy_decision(snap, self.cross_border)
        dec.info = {"fallback": res.message}
        return dec

    def diagnostics(self) -> dict:
        out = dict(self.diag)
        out["protection_mean"] = self._prot_sum / max(out["epochs"], 1)
        out["runtime_mean_s"] = out["runtime_total_s"] / max(out["solved"], 1)
        if self.forecaster is not None:
            out.update(self.forecaster.diagnostics())
        return out
