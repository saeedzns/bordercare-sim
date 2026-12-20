"""Explicit capacity accounting for staffed beds and aftercare places.

SimPy provides event scheduling and process interaction. Bed accounting is
implemented explicitly (rather than with ``simpy.Resource``) because
allocation is decided by the policy at decision epochs, with reservations
held during transit, and because capacity can be reduced temporarily
without evicting patients.
"""

from __future__ import annotations

from collections.abc import Callable


class CapacityError(RuntimeError):
    """Violation of a resource-accounting invariant."""


class TimeWeighted:
    """Time-weighted integral of a piecewise-constant quantity, restricted to a window."""

    def __init__(self, window: tuple[float, float], t0: float = 0.0, value: float = 0.0):
        self.a, self.b = window
        self.t_last = t0
        self.value = value
        self.integral = 0.0

    def update(self, t: float, new_value: float) -> None:
        lo, hi = max(self.t_last, self.a), min(t, self.b)
        if hi > lo:
            self.integral += self.value * (hi - lo)
        self.t_last = t
        self.value = new_value

    def close(self, t_end: float) -> float:
        self.update(t_end, self.value)
        return self.integral


class Facility:
    """A staffed facility with occupancy and reservation counters."""

    def __init__(
        self,
        name: str,
        kind: str,
        region: str,
        capacity_fn: Callable[[float], int],
        window: tuple[float, float],
    ):
        self.name, self.kind, self.region = name, kind, region
        self.capacity_fn = capacity_fn
        self.occupied = 0
        self.reserved = 0
        self.tw_occupied = TimeWeighted(window)
        self.tw_capacity_window = window

    def capacity(self, t: float) -> int:
        return self.capacity_fn(t)

    def can_commit(self, t: float) -> bool:
        return self.occupied + self.reserved < self.capacity(t)

    def reserve(self, t: float) -> None:
        if not self.can_commit(t):
            raise CapacityError(
                f"{self.name}: over-allocation at t={t:.3f} "
                f"(occ={self.occupied}, res={self.reserved}, cap={self.capacity(t)})"
            )
        self.reserved += 1

    def occupy_reserved(self, t: float) -> None:
        if self.reserved <= 0:
            raise CapacityError(f"{self.name}: occupy without reservation at t={t:.3f}")
        self.reserved -= 1
        self.occupied += 1
        self.tw_occupied.update(t, self.occupied)

    def release(self, t: float) -> None:
        if self.occupied <= 0:
            raise CapacityError(f"{self.name}: negative occupancy at t={t:.3f}")
        self.occupied -= 1
        self.tw_occupied.update(t, self.occupied)
