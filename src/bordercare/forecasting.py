"""Forecasts used by P3 (docs/mathematical_formulation.md §5).

Only the observed :class:`~bordercare.entities.History` (hourly counts up to the
current hour) is used.

* Local-only arrivals per region (patients who are not cross-border eligible;
  eligibility is observable at arrival): an exponentially smoothed *daily
  level* (simple exponential smoothing, Gardner 1985) over completed days,
  multiplied by an hour-of-day profile estimated from the last
  ``profile_days`` completed days.
* Hospital bed releases per hour: moving average over the last
  ``release_window_days`` days.
* Protection level: ``pi_h = max(0, ceil(lam_r(t, t+H_f) - mu_h * H_f))``.

Forecast accuracy (MAE of the H_f-hour local-only arrival forecast) is
evaluated ex post from the same history, and reported as a diagnostic.
"""

from __future__ import annotations

import math

import numpy as np

from .entities import Snapshot

H_PER_DAY = 24


def smoothed_level(daily: np.ndarray, alpha: float) -> float:
    """Simple exponential smoothing; level initialised at the first observation."""
    level = float(daily[0])
    for v in daily[1:]:
        level = alpha * float(v) + (1.0 - alpha) * level
    return level


def hourly_profile(hourly: np.ndarray, n_days: int) -> np.ndarray:
    """Share of daily arrivals per hour of day, from the last ``n_days`` complete days.

    Falls back to a flat profile if there are no arrivals in the window.
    """
    n_full = len(hourly) // H_PER_DAY
    use = min(n_full, n_days)
    if use == 0:
        return np.full(H_PER_DAY, 1.0 / H_PER_DAY)
    block = hourly[(n_full - use) * H_PER_DAY : n_full * H_PER_DAY].reshape(use, H_PER_DAY)
    tot = block.sum()
    if tot <= 0:
        return np.full(H_PER_DAY, 1.0 / H_PER_DAY)
    return block.sum(axis=0) / tot


def arrival_forecast(hourly: np.ndarray, k: int, horizon: int, alpha: float, n_days: int) -> float:
    """Expected count in hours [k, k + horizon) from counts of hours [0, k)."""
    hourly = hourly[:k]
    n_full = len(hourly) // H_PER_DAY
    if n_full == 0:
        rate = float(hourly.mean()) if len(hourly) else 0.0
        return rate * horizon
    daily = hourly[: n_full * H_PER_DAY].reshape(n_full, H_PER_DAY).sum(axis=1)
    level = smoothed_level(daily, alpha)
    prof = hourly_profile(hourly, n_days)
    hours = (np.arange(k, k + horizon)) % H_PER_DAY
    return float(level * prof[hours].sum())


class ProtectionForecaster:
    def __init__(
        self,
        horizon_hours: int = 12,
        smoothing_alpha: float = 0.3,
        profile_days: int = 28,
        release_window_days: int = 7,
    ):
        self.horizon = int(horizon_hours)
        self.alpha = float(smoothing_alpha)
        self.profile_days = int(profile_days)
        self.release_window = int(release_window_days) * H_PER_DAY
        self.reset()

    def reset(self) -> None:
        self._pending: list[tuple[int, str, float]] = []  # (k_start, region, forecast)
        self._abs_err: list[float] = []
        self._actual: list[float] = []
        self._last_k: int | None = None
        self._last_pi: dict[str, int] = {}

    def protection(self, snap: Snapshot) -> dict[str, int]:
        hist = snap.history
        if hist is None:
            raise ValueError("P3 requires history in the snapshot")
        k = int(math.floor(snap.t + 1e-9))
        if self._last_k == k:  # several epochs within one hour (epoch < 1 h)
            return dict(self._last_pi)
        # ex-post accuracy of forecasts whose window is now fully observed
        still = []
        for k0, r, f in self._pending:
            arr = hist.local_only_arrivals[r]
            if len(arr) >= k0 + self.horizon:
                a = float(arr[k0 : k0 + self.horizon].sum())
                self._abs_err.append(abs(f - a))
                self._actual.append(a)
            else:
                still.append((k0, r, f))
        self._pending = still

        lam = {}
        for r, arr in hist.local_only_arrivals.items():
            lam[r] = arrival_forecast(arr, k, self.horizon, self.alpha, self.profile_days)
            self._pending.append((k, r, lam[r]))
        pi = {}
        for h, s in snap.facilities.items():
            if s.kind != "hospital":
                continue
            rel = hist.hospital_releases[h][:k]
            w = rel[-self.release_window :]
            mu = float(w.mean()) if len(w) else 0.0
            pi[h] = max(0, math.ceil(lam[s.region] - mu * self.horizon - 1e-9))
        self._last_k, self._last_pi = k, pi
        return dict(pi)

    def diagnostics(self) -> dict:
        n = len(self._abs_err)
        return {
            "forecast_n": n,
            "forecast_mae": float(np.mean(self._abs_err)) if n else float("nan"),
            "forecast_mean_actual": float(np.mean(self._actual)) if n else float("nan"),
        }
