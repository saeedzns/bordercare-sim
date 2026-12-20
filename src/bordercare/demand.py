"""Exogenous synthetic patient environment.

The complete patient table of a replication (arrival times and every random
attribute a patient could ever need, including potential transfer delays on
every edge) is generated **before** the simulation, from independently keyed
random streams. The simulation itself never draws random numbers, so the
policy cannot influence any draw (common random numbers across policies).

Stream keying: ``SeedSequence(master_seed, spawn_key=(replication, stream_id,
*sub_keys))`` with ``numpy.random.PCG64``. Arrival streams are keyed per
(region, day); attribute streams per (region, attribute) and consumed in
arrival order within the region.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .scenarios import HOURS_PER_DAY, REGIONS, LosSpec, ModelConfig

# Stream identifiers (stable integers; never renumber).
STREAM_DAILY = 1
STREAM_ARRIVALS = 2
STREAM_ATTR = 3
ATTRS = (
    "urgent",
    "elig_h",
    "needs_ac",
    "elig_ac",
    "los_h",
    "los_ac",
    "v_hosp_cross",
    "v_ac_same",
    "v_ac_cross",
    "admin_h",
    "admin_ac",
)
REGION_ID = {r: i for i, r in enumerate(REGIONS)}


def rng_for(master_seed: int, replication: int, *key: int) -> np.random.Generator:
    """Independent generator for (master seed, replication, stream key...)."""
    ss = np.random.SeedSequence(entropy=int(master_seed), spawn_key=(int(replication), *key))
    return np.random.Generator(np.random.PCG64(ss))


@dataclass(frozen=True)
class PatientTable:
    """Column arrays, one row per patient, sorted by arrival time.

    Times in hours. ``pid`` equals the row index.
    """

    region: np.ndarray  # int: 0 = NL, 1 = DE
    t_arr: np.ndarray
    urgent: np.ndarray  # bool
    elig_h: np.ndarray  # bool: eligible for non-home hospital admission
    needs_ac: np.ndarray  # bool
    elig_ac: np.ndarray  # bool: eligible for non-home aftercare
    los_h: np.ndarray  # hospital LOS (bed arrival -> discharge readiness), hours
    los_ac: np.ndarray  # aftercare LOS, hours
    v_hosp_cross: np.ndarray  # travel multipliers (mean 1)
    v_ac_same: np.ndarray
    v_ac_cross: np.ndarray
    admin_h: np.ndarray  # admin delay if admitted to a non-home hospital, hours
    admin_ac: np.ndarray  # admin delay if placed in non-home aftercare, hours
    daily_multiplier: np.ndarray  # shape (n_days, 2) realised M_r(d), for diagnostics

    def __len__(self) -> int:
        return int(self.t_arr.shape[0])

    def fingerprint(self) -> str:
        """Hash of all columns (used to prove identical environments across policies)."""
        import hashlib

        h = hashlib.sha256()
        for name in self.__dataclass_fields__:
            h.update(np.ascontiguousarray(getattr(self, name)).tobytes())
        return h.hexdigest()


def diurnal(cfg: ModelConfig, t_h: np.ndarray | float) -> np.ndarray | float:
    """Time-of-day profile s(t), mean 1 over a day."""
    phase = 2 * np.pi * (np.mod(t_h, HOURS_PER_DAY) - (cfg.diurnal_peak_hour - 6.0)) / 24.0
    return 1.0 + cfg.diurnal_amplitude * np.sin(phase)


def daily_multipliers(cfg: ModelConfig, master_seed: int, rep: int, n_days: int) -> np.ndarray:
    """Mean-one lognormal day-level multipliers with AR(1) persistence and
    cross-regional correlation ``rho``. Returns shape (n_days, 2)."""
    rng = rng_for(master_seed, rep, STREAM_DAILY)
    rho, phi, sig = cfg.regional_correlation, cfg.daily_ar_phi, cfg.daily_sigma
    chol = np.linalg.cholesky(np.array([[1.0, rho], [rho, 1.0]]) + 1e-12 * np.eye(2))
    z = rng.standard_normal((n_days, 2)) @ chol.T
    eps = np.empty((n_days, 2))
    eps[0] = z[0]
    for d in range(1, n_days):
        eps[d] = phi * eps[d - 1] + np.sqrt(1 - phi**2) * z[d]
    return np.exp(sig * eps - 0.5 * sig**2)


def _arrivals_region(cfg: ModelConfig, master_seed: int, rep: int, region: str, mult: np.ndarray):
    """NHPP arrivals for one region by day-wise thinning."""
    r_id = REGION_ID[region]
    n_days = mult.shape[0]
    amp = cfg.diurnal_amplitude
    base = cfg.base_rate_per_h[region] * cfg.rate_multiplier[region] * HOURS_PER_DAY
    out = []
    for d in range(n_days):
        t0 = d * HOURS_PER_DAY
        surge = cfg.surge_factor(region, t0 + 0.5)  # windows are day-aligned
        lam_max_day = base * (1 + amp) * mult[d, r_id] * surge  # expected candidates per day
        rng = rng_for(master_seed, rep, STREAM_ARRIVALS, r_id, d)
        n = rng.poisson(lam_max_day)
        if n == 0:
            continue
        t = t0 + np.sort(rng.uniform(0.0, HOURS_PER_DAY, n))
        accept = rng.uniform(0.0, 1.0, n) < diurnal(cfg, t) / (1 + amp)
        out.append(t[accept])
    times = np.concatenate(out) if out else np.empty(0)
    return times[times < cfg.horizon_h]


def _los(rng: np.random.Generator, spec: LosSpec, n: int) -> np.ndarray:
    if spec.dist == "lognormal":
        s2 = np.log(1 + spec.cv**2)
        return rng.lognormal(np.log(spec.mean_h) - s2 / 2, np.sqrt(s2), n)
    if spec.dist == "gamma":
        return rng.gamma(spec.shape, spec.mean_h / spec.shape, n)
    if spec.dist == "exponential":
        return rng.exponential(spec.mean_h, n)
    raise ValueError(spec.dist)


def _unit_lognormal(rng: np.random.Generator, cv: float, n: int) -> np.ndarray:
    if cv == 0:
        return np.ones(n)
    s2 = np.log(1 + cv**2)
    return rng.lognormal(-s2 / 2, np.sqrt(s2), n)


def _attributes(cfg: ModelConfig, master_seed: int, rep: int, region: str, n: int) -> dict:
    r_id = REGION_ID[region]

    def g(attr: str) -> np.random.Generator:
        return rng_for(master_seed, rep, STREAM_ATTR, r_id, ATTRS.index(attr))

    urgent = g("urgent").uniform(size=n) < cfg.p_urgent
    u_elig = g("elig_h").uniform(size=n)
    elig_h = np.where(
        urgent, u_elig < cfg.p_elig_hospital["urgent"], u_elig < cfg.p_elig_hospital["standard"]
    )
    admin = cfg.admin_mean_h
    return {
        "urgent": urgent,
        "elig_h": elig_h,
        "needs_ac": g("needs_ac").uniform(size=n) < cfg.p_aftercare,
        "elig_ac": g("elig_ac").uniform(size=n) < cfg.p_elig_aftercare,
        "los_h": _los(g("los_h"), cfg.hospital_los, n),
        "los_ac": _los(g("los_ac"), cfg.aftercare_los, n),
        "v_hosp_cross": _unit_lognormal(g("v_hosp_cross"), cfg.travel_cv, n),
        "v_ac_same": _unit_lognormal(g("v_ac_same"), cfg.travel_cv, n),
        "v_ac_cross": _unit_lognormal(g("v_ac_cross"), cfg.travel_cv, n),
        "admin_h": g("admin_h").exponential(admin, n) if admin > 0 else np.zeros(n),
        "admin_ac": g("admin_ac").exponential(admin, n) if admin > 0 else np.zeros(n),
    }


def generate_patients(cfg: ModelConfig, master_seed: int, replication: int) -> PatientTable:
    """Generate the full exogenous patient table for one replication."""
    n_days = int(np.ceil(cfg.horizon_h / HOURS_PER_DAY))
    mult = daily_multipliers(cfg, master_seed, replication, n_days)
    cols: dict[str, list] = {k: [] for k in ("region", "t_arr", *ATTRS)}
    for region in REGIONS:
        t = _arrivals_region(cfg, master_seed, replication, region, mult)
        attrs = _attributes(cfg, master_seed, replication, region, t.shape[0])
        cols["region"].append(np.full(t.shape[0], REGION_ID[region], dtype=np.int8))
        cols["t_arr"].append(t)
        for k in ATTRS:
            cols[k].append(attrs[k])
    arrays = {k: np.concatenate(v) for k, v in cols.items()}
    order = np.lexsort((arrays["region"], arrays["t_arr"]))  # time, then region
    return PatientTable(**{k: v[order] for k, v in arrays.items()}, daily_multiplier=mult)
