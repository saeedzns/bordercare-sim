"""Analytical queueing benchmark (Sargent's "comparison to other models").

Under the configuration produced by :func:`mmc_config` the network reduces to
two *independent* M/M/c queues (P0 forbids cross-border allocation; no
aftercare; homogeneous Poisson arrivals; exponential LOS). Simulated waiting
times and utilisation are compared with Erlang-C results. This validates the
arrival / queueing / bed-accounting mechanism only, not the full model.

Decision epochs add a small, known distortion: an arriving patient waits on
average about ``epoch/2`` for the next epoch even when a bed is free, and a
released bed stays idle until the next epoch. With ``epoch << 1/mu`` the
second effect is negligible; the first is added to the analytic value.
"""

from __future__ import annotations

from .scenarios import ModelConfig, custom_config


def erlang_c(c: int, offered_load: float) -> float:
    """Probability of waiting in M/M/c (offered load a = lambda/mu < c)."""
    a = offered_load
    if a >= c:
        raise ValueError("unstable queue: offered load >= servers")
    term = 1.0
    s = 1.0  # sum_{k=0}^{c-1} a^k/k!
    for k in range(1, c):
        term *= a / k
        s += term
    last = term * a / c  # a^c / c!
    top = last * c / (c - a)
    return top / (s + top)


def mmc_wq(lam: float, mu: float, c: int) -> float:
    """Mean waiting time in queue (FCFS) for M/M/c."""
    return erlang_c(c, lam / mu) / (c * mu - lam)


def mmc_priority_wq(lam: tuple[float, float], mu: float, c: int) -> tuple[float, float]:
    """Mean queueing delays of a 2-class non-preemptive priority M/M/c queue with
    identical exponential service (class 0 = high priority). Standard result
    W_k = (C(c,a)/(c mu)) / ((1 - s_{k-1})(1 - s_k)), s_k = sum_{i<=k} lam_i/(c mu)."""
    lam_tot = sum(lam)
    base = erlang_c(c, lam_tot / mu) / (c * mu)
    s1 = lam[0] / (c * mu)
    s2 = lam_tot / (c * mu)
    return base / (1 - s1), base / ((1 - s1) * (1 - s2))


def mmc_config(
    c: int = 10,
    rho: float = 0.8,
    mean_los_days: float = 2.0,
    p_urgent: float = 0.0,
    epoch_h: float = 0.1,
    warmup_days: float = 60,
    observation_days: float = 600,
    followup_days: float = 5,
) -> ModelConfig:
    """Configuration that reduces each region to an M/M/c queue."""
    mu_per_day = 1.0 / mean_los_days
    lam_per_day = rho * c * mu_per_day
    return custom_config(
        {
            "run": {
                "warmup_days": warmup_days,
                "observation_days": observation_days,
                "followup_days": followup_days,
            },
            "decision": {"epoch_hours": epoch_h},
            "network": {
                "hospitals": {
                    "H_NL": {"region": "NL", "capacity": c},
                    "H_DE": {"region": "DE", "capacity": c},
                },
            },
            "demand": {
                "base_rate_per_day": {"NL": lam_per_day, "DE": lam_per_day},
                "rate_multiplier": {"NL": 1.0, "DE": 1.0},
                "diurnal_amplitude": 0.0,
                "daily_sigma": 0.0,
                "surges": [],
            },
            "patients": {
                "p_urgent": p_urgent,
                "p_aftercare": 0.0,
                "hospital_los": {"dist": "exponential", "mean_days": mean_los_days},
            },
            "capacity_changes": [],
        }
    )


def analytic_targets(cfg: ModelConfig, region: str = "NL") -> dict[str, float]:
    """Analytic mean queueing delay (hours, incl. +epoch/2 correction) and utilisation."""
    lam = cfg.base_rate_per_h[region] * cfg.rate_multiplier[region]
    mu = 1.0 / cfg.hospital_los.mean_h
    c = cfg.facility(cfg.hospital_of(region)).capacity
    out = {
        "wq_h": mmc_wq(lam, mu, c) + cfg.epoch_h / 2,
        "p_wait": erlang_c(c, lam / mu),
        "utilisation": lam / (c * mu),
    }
    if cfg.p_urgent > 0:
        w_u, w_s = mmc_priority_wq((lam * cfg.p_urgent, lam * (1 - cfg.p_urgent)), mu, c)
        out["wq_urgent_h"] = w_u + cfg.epoch_h / 2
        out["wq_standard_h"] = w_s + cfg.epoch_h / 2
    return out
