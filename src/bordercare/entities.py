"""Entities exchanged between the simulator and the policies.

The :class:`Snapshot` is the *only* information a policy receives at a
decision epoch. It deliberately contains no lengths of stay, no remaining
stay, no realised travel/administrative delays and no future arrivals
(docs/conceptual_model.md §5). Policies must not import :mod:`bordercare.demand`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum

import numpy as np


class State(IntEnum):
    NOT_ARRIVED = 0
    WAITING = 1
    IN_TRANSIT_TO_HOSP = 2
    IN_TREATMENT = 3
    BLOCKING = 4
    IN_TRANSIT_TO_AFTERCARE = 5
    IN_AFTERCARE = 6
    DISCHARGED = 7


#: Allowed state transitions (from -> set of to).
ALLOWED_TRANSITIONS: dict[State, frozenset[State]] = {
    State.NOT_ARRIVED: frozenset({State.WAITING}),
    State.WAITING: frozenset({State.IN_TRANSIT_TO_HOSP}),
    State.IN_TRANSIT_TO_HOSP: frozenset({State.IN_TREATMENT}),
    State.IN_TREATMENT: frozenset({State.DISCHARGED, State.BLOCKING}),
    State.BLOCKING: frozenset({State.IN_TRANSIT_TO_AFTERCARE}),
    State.IN_TRANSIT_TO_AFTERCARE: frozenset({State.IN_AFTERCARE}),
    State.IN_AFTERCARE: frozenset({State.DISCHARGED}),
    State.DISCHARGED: frozenset(),
}


@dataclass(frozen=True)
class WaitingPatient:
    pid: int
    region: str
    urgent: bool
    elig_cross: bool  # eligible for admission outside the home region
    t_arr: float


@dataclass(frozen=True)
class BlockingPatient:
    pid: int
    region: str  # home region
    hospital: str  # hospital whose bed the patient occupies
    elig_cross: bool  # eligible for aftercare outside the home region
    t_ready: float


@dataclass(frozen=True)
class FacilityState:
    name: str
    kind: str
    region: str
    capacity: int  # staffed capacity at the epoch
    occupied: int
    reserved: int

    @property
    def free(self) -> int:
        """f+ = max(0, capacity - occupied - reserved)."""
        return max(0, self.capacity - self.occupied - self.reserved)

    @property
    def overflow(self) -> int:
        """v = max(0, occupied + reserved - capacity) (after a capacity reduction)."""
        return max(0, self.occupied + self.reserved - self.capacity)


@dataclass(frozen=True)
class History:
    """Observed past (read-only views up to the current hour)."""

    local_only_arrivals: dict[str, np.ndarray]  # per region, hourly counts of arrivals
    # that are NOT eligible for cross-border admission (observable at arrival)
    hospital_releases: dict[str, np.ndarray]  # per hospital, hourly bed releases


@dataclass(frozen=True)
class Snapshot:
    """State information available to every policy at a decision epoch."""

    t: float
    facilities: dict[str, FacilityState]
    waiting: tuple[WaitingPatient, ...]
    blocking: tuple[BlockingPatient, ...]
    nominal_minutes: dict[tuple[str, str], float]  # (origin, destination) -> minutes
    nominal_admin_h: float
    history: History | None = None

    def region_of(self, facility: str) -> str:
        return self.facilities[facility].region

    def hospitals(self) -> list[str]:
        return sorted(f for f, s in self.facilities.items() if s.kind == "hospital")

    def aftercare(self) -> list[str]:
        return sorted(f for f, s in self.facilities.items() if s.kind == "aftercare")


@dataclass
class Decision:
    """Assignments made at one epoch. Unlisted patients are deferred."""

    admissions: list[tuple[int, str]] = field(default_factory=list)  # (pid, hospital)
    placements: list[tuple[int, str]] = field(default_factory=list)  # (pid, aftercare)
    info: dict = field(default_factory=dict)  # diagnostics (solver status etc.)


class PolicyError(RuntimeError):
    """A policy returned an infeasible or invalid decision."""
