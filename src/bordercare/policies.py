"""Allocation policies P0 (independent) and P1 (collaborative greedy), and the
policy factory. P2/P3 live in :mod:`bordercare.optimization`.

Policies see only a :class:`~bordercare.entities.Snapshot` and must not
import :mod:`bordercare.demand` (information model, conceptual_model.md §5).
"""

from __future__ import annotations

from .entities import Decision, Snapshot


class Policy:
    """Interface for allocation policies."""

    name: str = "policy"
    cross_border: bool = False
    needs_history: bool = False

    def reset(self) -> None:  # called at the start of every run
        pass

    def decide(self, snap: Snapshot) -> Decision:  # pragma: no cover - interface
        raise NotImplementedError

    def diagnostics(self) -> dict:
        return {}


def greedy_decision(snap: Snapshot, cross_border: bool) -> Decision:
    """Deterministic two-pass greedy rule (docs/mathematical_formulation.md §6).

    1. Aftercare pass, blocking patients by (readiness time, pid): home-region
       facility first, then (if allowed and eligible) the other facility.
       Each placement frees one bed in the patient's hospital.
    2. Admission pass, waiting patients by (urgent first, arrival time, pid):
       home hospital first, then (if allowed and eligible) the other hospital.

    ``avail`` = free capacity minus overflow; it may be negative after a
    capacity reduction, in which case departures first absorb the overflow.
    """
    fac = snap.facilities
    avail = {n: s.free - s.overflow for n, s in fac.items()}
    dec = Decision()
    regions = {s.region for s in fac.values()}
    # facilities in preference order (home region first, then by name), per home region
    ac_pref = {r: sorted(snap.aftercare(), key=lambda a: (fac[a].region != r, a)) for r in regions}
    h_pref = {r: sorted(snap.hospitals(), key=lambda h: (fac[h].region != r, h)) for r in regions}
    for bp in sorted(snap.blocking, key=lambda b: (b.t_ready, b.pid)):
        for a in ac_pref[bp.region]:
            home = fac[a].region == bp.region
            if not home and not (cross_border and bp.elig_cross):
                continue
            if avail[a] >= 1:
                dec.placements.append((bp.pid, a))
                avail[a] -= 1
                avail[bp.hospital] += 1
                break
    for wp in sorted(snap.waiting, key=lambda w: (not w.urgent, w.t_arr, w.pid)):
        for h in h_pref[wp.region]:
            home = fac[h].region == wp.region
            if not home and not (cross_border and wp.elig_cross):
                continue
            if avail[h] >= 1:
                dec.admissions.append((wp.pid, h))
                avail[h] -= 1
                break
    return dec


class GreedyPolicy(Policy):
    """P0 (``cross_border=False``) or P1 (``cross_border=True``)."""

    def __init__(self, name: str, cross_border: bool):
        self.name = name
        self.cross_border = cross_border

    def decide(self, snap: Snapshot) -> Decision:
        return greedy_decision(snap, self.cross_border)


def make_policy(name: str, spec: dict) -> Policy:
    """Build a policy from its configs/policies.yaml entry."""
    kind = spec["kind"]
    if kind == "greedy":
        return GreedyPolicy(name, bool(spec["cross_border"]))
    if kind == "milp":
        from .optimization import MilpPolicy

        return MilpPolicy(name, spec)
    raise ValueError(f"unknown policy kind {kind!r}")


def load_policies(config_dir=None) -> dict[str, dict]:
    from .scenarios import CONFIG_DIR, load_yaml

    return load_yaml((config_dir or CONFIG_DIR) / "policies.yaml")
