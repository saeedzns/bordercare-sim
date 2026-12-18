"""Milestone-0 worked example for docs/mathematical_formulation.md.

Solves the hand-worked allocation instance three ways:
  1. P0 and P1 decision rules (as specified in docs/conceptual_model.md),
  2. exhaustive enumeration of all feasible P2 assignments with lexicographic
     comparison of the five objective levels,
  3. sequential lexicographic MILP with scipy.optimize.milp (HiGHS).

This is a prototype check of the *proposed* formulation, not the production
implementation (which is scheduled for Milestone 2).
"""

from __future__ import annotations

import itertools

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

Q = 1000  # priority-score base (docs/mathematical_formulation.md, eq. L2)

# ---- instance -------------------------------------------------------------
REG = {"H_NL": "NL", "H_DE": "DE", "AC_NL": "NL", "AC_DE": "DE"}
free_beds = {"H_NL": 0, "H_DE": 1}  # f_h^+ (staffed - occupied - reserved)
free_ac = {"AC_NL": 0, "AC_DE": 1}  # g_a^+
travel_min = {  # nominal travel minutes, (origin region, destination)
    ("NL", "H_NL"): 0,
    ("NL", "H_DE"): 90,
    ("H_NL", "AC_NL"): 30,
    ("H_NL", "AC_DE"): 90,
}
# waiting patients: id -> (home region, urgent?, cross-border eligible?, waited hours)
waiting = {"A": ("NL", False, True, 6.0), "B": ("NL", False, False, 2.0)}
# aftercare-ready (bed-blocking) patients: id -> (home region, hospital, eligible?)
blocked = {"R": ("NL", "H_NL", True)}

x_edges = [
    (i, h) for i, (r, _, e, _) in waiting.items() for h in free_beds if REG[h] == r or e
]
y_edges = [
    (j, a) for j, (r, _, e) in blocked.items() for a in free_ac if REG[a] == r or e
]


def q(i: str) -> int:
    _, urgent, _, w = waiting[i]
    return Q * int(urgent) + min(int(w), Q - 1)


def levels(xs: set, ys: set) -> tuple[int, int, int, int, int]:
    """(L1, L2, L3, -L4, -L5): larger is better in every component."""
    L1 = len(xs)
    L2 = sum(q(i) for i, _ in xs)
    L3 = len(ys)
    L4 = sum(REG[h] != waiting[i][0] for i, h in xs) + sum(
        REG[a] != blocked[j][0] for j, a in ys
    )
    L5 = sum(travel_min[(waiting[i][0], h)] for i, h in xs) + sum(
        travel_min[(blocked[j][1], a)] for j, a in ys
    )
    return L1, L2, L3, -L4, -L5


def feasible(xs: set, ys: set) -> bool:
    if len({i for i, _ in xs}) < len(xs) or len({j for j, _ in ys}) < len(ys):
        return False  # at most one assignment per patient
    for a, g in free_ac.items():
        if sum(1 for _, b in ys if b == a) > g:
            return False
    for h, f in free_beds.items():
        dep = sum(1 for j, _ in ys if blocked[j][1] == h)
        if sum(1 for _, b in xs if b == h) > f + dep:
            return False
    return True


def subsets(edges):
    for k in range(len(edges) + 1):
        yield from (set(c) for c in itertools.combinations(edges, k))


def enumerate_all():
    sols = [
        (levels(xs, ys), xs, ys)
        for xs in subsets(x_edges)
        for ys in subsets(y_edges)
        if feasible(xs, ys)
    ]
    sols.sort(key=lambda s: s[0], reverse=True)
    return sols


def greedy(cross_border: bool):
    fb, fa = dict(free_beds), dict(free_ac)
    ys, xs = set(), set()
    for j, (r, h_j, e) in sorted(blocked.items()):  # readiness order = id here
        for a in sorted(fa, key=lambda a: REG[a] != r):  # home first
            if fa[a] > 0 and (REG[a] == r or (e and cross_border)):
                ys.add((j, a))
                fa[a] -= 1
                fb[h_j] += 1
                break
    order = sorted(waiting, key=lambda i: (not waiting[i][1], -waiting[i][3], i))
    for i in order:
        r, _, e, _ = waiting[i]
        for h in sorted(fb, key=lambda h: REG[h] != r):
            if fb[h] > 0 and (REG[h] == r or (e and cross_border)):
                xs.add((i, h))
                fb[h] -= 1
                break
    return xs, ys


def milp_lexicographic():
    n = len(x_edges) + len(y_edges)
    A, lb, ub = [], [], []
    for i in waiting:  # one assignment per patient (defer = slack)
        A.append([int(e[0] == i) for e in x_edges] + [0] * len(y_edges))
        lb.append(0)
        ub.append(1)
    for j in blocked:
        A.append([0] * len(x_edges) + [int(e[0] == j) for e in y_edges])
        lb.append(0)
        ub.append(1)
    for a, g in free_ac.items():
        A.append([0] * len(x_edges) + [int(e[1] == a) for e in y_edges])
        lb.append(-np.inf)
        ub.append(g)
    for h, f in free_beds.items():  # sum x_ih - departures_h <= f_h
        A.append(
            [int(e[1] == h) for e in x_edges]
            + [-int(blocked[e[0]][1] == h) for e in y_edges]
        )
        lb.append(-np.inf)
        ub.append(f)
    c_levels = [  # coefficients of each level, all to be MAXIMISED
        [1] * len(x_edges) + [0] * len(y_edges),
        [q(i) for i, _ in x_edges] + [0] * len(y_edges),
        [0] * len(x_edges) + [1] * len(y_edges),
        [-int(REG[h] != waiting[i][0]) for i, h in x_edges]
        + [-int(REG[a] != blocked[j][0]) for j, a in y_edges],
        [-travel_min[(waiting[i][0], h)] for i, h in x_edges]
        + [-travel_min[(blocked[j][1], a)] for j, a in y_edges],
    ]
    optimum = []
    for c in c_levels:
        res = milp(
            -np.array(c, float),
            integrality=np.ones(n),
            bounds=Bounds(0, 1),
            constraints=LinearConstraint(np.array(A, float), lb, ub),
        )
        assert res.status == 0, res.message
        val = round(-res.fun)
        optimum.append(val)
        A.append(c)
        lb.append(val - 0.5)
        ub.append(np.inf)  # fix level (integer-valued)
    xs = {e for e, v in zip(x_edges, res.x) if v > 0.5}
    ys = {e for e, v in zip(y_edges, res.x[len(x_edges) :]) if v > 0.5}
    return tuple(optimum), xs, ys


if __name__ == "__main__":
    print("x edges:", x_edges)
    print("y edges:", y_edges)
    sols = enumerate_all()
    print(f"\n{len(sols)} feasible solutions (levels = L1, L2, L3, -L4, -L5):")
    for lv, xs, ys in sols:
        print(f"  {lv}  x={sorted(xs)}  y={sorted(ys)}")
    for name, cb in (("P0", False), ("P1", True)):
        xs, ys = greedy(cb)
        print(f"\n{name}: x={sorted(xs)} y={sorted(ys)} levels={levels(xs, ys)}")
    opt, xs, ys = milp_lexicographic()
    print(
        f"\nP2 MILP (sequential lexicographic): x={sorted(xs)} y={sorted(ys)} levels={opt}"
    )
    assert opt == sols[0][0], "MILP optimum differs from enumeration"
    assert sum(1 for s in sols if s[0] == sols[0][0]) == 1, "optimum not unique"
    print("MILP optimum equals unique enumeration optimum: OK")
