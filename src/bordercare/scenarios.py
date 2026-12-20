"""Model configuration: loading, validation and scenario overrides.

All configuration lives in ``configs/*.yaml``. This module converts it into
immutable dataclasses with explicit units. Internally the simulation clock is
in **hours**; fields named ``*_days`` / ``*_minutes`` are converted here.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "configs"
REGIONS: tuple[str, str] = ("NL", "DE")
HOURS_PER_DAY = 24.0


class ConfigError(ValueError):
    """Raised for an invalid or inconsistent configuration."""


@dataclass(frozen=True)
class FacilitySpec:
    name: str
    kind: str  # "hospital" | "aftercare"
    region: str
    capacity: int  # staffed beds / places (base value)


@dataclass(frozen=True)
class Window:
    """A multiplicative modifier active on [start_h, end_h) (hours, absolute)."""

    target: str  # region (surges) or facility name (capacity changes)
    start_h: float
    end_h: float
    factor: float


@dataclass(frozen=True)
class LosSpec:
    dist: str  # "lognormal" | "gamma" | "exponential"
    mean_h: float
    cv: float | None = None  # lognormal
    shape: float | None = None  # gamma


@dataclass(frozen=True)
class ModelConfig:
    """Complete, validated configuration of one scenario."""

    scenario_id: str
    scenario_name: str
    warmup_h: float
    observation_h: float
    followup_h: float
    epoch_h: float
    facilities: tuple[FacilitySpec, ...]
    base_rate_per_h: dict[str, float]
    rate_multiplier: dict[str, float]
    diurnal_amplitude: float
    diurnal_peak_hour: float
    daily_sigma: float
    daily_ar_phi: float
    regional_correlation: float
    surges: tuple[Window, ...]
    p_urgent: float
    p_elig_hospital: dict[str, float]  # keys "urgent", "standard"
    p_aftercare: float
    p_elig_aftercare: float
    hospital_los: LosSpec
    aftercare_los: LosSpec
    hosp_cross_min: float
    ac_same_min: float
    ac_cross_min: float
    travel_cv: float
    admin_mean_h: float
    capacity_changes: tuple[Window, ...]
    raw: dict[str, Any] = field(repr=False, compare=False, hash=False, default_factory=dict)

    # ---- derived helpers -------------------------------------------------
    @property
    def horizon_h(self) -> float:
        return self.warmup_h + self.observation_h + self.followup_h

    @property
    def cohort_window(self) -> tuple[float, float]:
        return (self.warmup_h, self.warmup_h + self.observation_h)

    @property
    def hospitals(self) -> tuple[FacilitySpec, ...]:
        return tuple(f for f in self.facilities if f.kind == "hospital")

    @property
    def aftercare(self) -> tuple[FacilitySpec, ...]:
        return tuple(f for f in self.facilities if f.kind == "aftercare")

    def facility(self, name: str) -> FacilitySpec:
        for f in self.facilities:
            if f.name == name:
                return f
        raise KeyError(name)

    def hospital_of(self, region: str) -> str:
        return next(f.name for f in self.hospitals if f.region == region)

    def aftercare_of(self, region: str) -> str:
        return next(f.name for f in self.aftercare if f.region == region)

    def capacity_at(self, name: str, t_h: float) -> int:
        """Staffed capacity of facility ``name`` at time ``t_h`` (hours).

        Multiplicative windows are applied to the base capacity and rounded
        half-up: ``floor(base * prod(factors) + 0.5)``.
        """
        base = self.facility(name).capacity
        factor = 1.0
        for w in self.capacity_changes:
            if w.target == name and w.start_h <= t_h < w.end_h:
                factor *= w.factor
        return int(math.floor(base * factor + 0.5))

    def surge_factor(self, region: str, t_h: float) -> float:
        f = 1.0
        for w in self.surges:
            if w.target == region and w.start_h <= t_h < w.end_h:
                f *= w.factor
        return f

    def config_hash(self) -> str:
        """SHA-256 of the canonical JSON of the raw configuration."""
        blob = json.dumps(self.raw, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(blob).hexdigest()


# ---------------------------------------------------------------------------
def deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge ``override`` into a copy of ``base`` (lists replaced)."""
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_yaml(path: Path | str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _window(raw: dict, key: str, warmup_h: float, horizon_h: float) -> Window:
    s, e = raw.get("start_day"), raw.get("end_day")
    start_h = 0.0 if s is None else warmup_h + float(s) * HOURS_PER_DAY
    end_h = horizon_h if e is None else warmup_h + float(e) * HOURS_PER_DAY
    if not end_h > start_h:
        raise ConfigError(f"window {raw} has end <= start")
    if raw["factor"] <= 0:
        raise ConfigError(f"window factor must be > 0: {raw}")
    return Window(target=raw[key], start_h=start_h, end_h=end_h, factor=float(raw["factor"]))


def _los(raw: dict) -> LosSpec:
    dist = raw["dist"]
    mean_h = float(raw["mean_days"]) * HOURS_PER_DAY
    if mean_h <= 0:
        raise ConfigError("LOS mean must be positive")
    if dist == "lognormal":
        return LosSpec(dist, mean_h, cv=float(raw["cv"]))
    if dist == "gamma":
        return LosSpec(dist, mean_h, shape=float(raw["shape"]))
    if dist == "exponential":
        return LosSpec(dist, mean_h)
    raise ConfigError(f"unknown LOS distribution {dist!r}")


def _prob(name: str, p: float) -> float:
    if not 0.0 <= p <= 1.0:
        raise ConfigError(f"{name} must be a probability, got {p}")
    return float(p)


def build_config(raw: dict, scenario_id: str = "custom", scenario_name: str = "") -> ModelConfig:
    """Validate a raw (merged) configuration dict and build a ModelConfig."""
    run, dem, pat, trf = raw["run"], raw["demand"], raw["patients"], raw["transfers"]
    warmup_h = float(run["warmup_days"]) * HOURS_PER_DAY
    obs_h = float(run["observation_days"]) * HOURS_PER_DAY
    fu_h = float(run["followup_days"]) * HOURS_PER_DAY
    horizon_h = warmup_h + obs_h + fu_h
    if obs_h <= 0 or warmup_h < 0 or fu_h < 0:
        raise ConfigError("run lengths must be non-negative and observation > 0")
    epoch_h = float(raw["decision"]["epoch_hours"])
    if epoch_h <= 0:
        raise ConfigError("epoch_hours must be > 0")

    facs = []
    for kind, key in (("hospital", "hospitals"), ("aftercare", "aftercare")):
        for name, spec in raw["network"][key].items():
            if spec["region"] not in REGIONS:
                raise ConfigError(f"unknown region for {name}")
            if int(spec["capacity"]) < 0:
                raise ConfigError(f"negative capacity for {name}")
            facs.append(FacilitySpec(name, kind, spec["region"], int(spec["capacity"])))
    for kind in ("hospital", "aftercare"):
        regs = sorted(f.region for f in facs if f.kind == kind)
        if regs != sorted(REGIONS):
            raise ConfigError(f"need exactly one {kind} per region, got {regs}")
    names = {f.name for f in facs}

    rates = {r: float(dem["base_rate_per_day"][r]) / HOURS_PER_DAY for r in REGIONS}
    mult = {r: float(dem.get("rate_multiplier", {}).get(r, 1.0)) for r in REGIONS}
    if any(v < 0 for v in rates.values()) or any(v < 0 for v in mult.values()):
        raise ConfigError("arrival rates must be non-negative")
    amp = float(dem["diurnal_amplitude"])
    if not 0 <= amp < 1:
        raise ConfigError("diurnal_amplitude must be in [0, 1)")
    rho = float(dem["regional_correlation"])
    phi = float(dem["daily_ar_phi"])
    if not -1 <= rho <= 1 or not -1 < phi < 1:
        raise ConfigError("invalid correlation or AR coefficient")

    surges = tuple(_window(w, "region", warmup_h, horizon_h) for w in dem.get("surges") or [])
    caps = tuple(
        _window(w, "facility", warmup_h, horizon_h) for w in raw.get("capacity_changes") or []
    )
    for w in caps:
        if w.target not in names:
            raise ConfigError(f"capacity change for unknown facility {w.target}")
    for w in surges:
        if w.target not in REGIONS:
            raise ConfigError(f"surge for unknown region {w.target}")

    return ModelConfig(
        scenario_id=scenario_id,
        scenario_name=scenario_name,
        warmup_h=warmup_h,
        observation_h=obs_h,
        followup_h=fu_h,
        epoch_h=epoch_h,
        facilities=tuple(facs),
        base_rate_per_h=rates,
        rate_multiplier=mult,
        diurnal_amplitude=amp,
        diurnal_peak_hour=float(dem["diurnal_peak_hour"]),
        daily_sigma=float(dem["daily_sigma"]),
        daily_ar_phi=phi,
        regional_correlation=rho,
        surges=surges,
        p_urgent=_prob("p_urgent", pat["p_urgent"]),
        p_elig_hospital={
            "urgent": _prob("p_elig_hospital.urgent", pat["p_elig_hospital"]["urgent"]),
            "standard": _prob("p_elig_hospital.standard", pat["p_elig_hospital"]["standard"]),
        },
        p_aftercare=_prob("p_aftercare", pat["p_aftercare"]),
        p_elig_aftercare=_prob("p_elig_aftercare", pat["p_elig_aftercare"]),
        hospital_los=_los(pat["hospital_los"]),
        aftercare_los=_los(pat["aftercare_los"]),
        hosp_cross_min=float(trf["hospital_cross_border_minutes"]),
        ac_same_min=float(trf["aftercare_same_country_minutes"]),
        ac_cross_min=float(trf["aftercare_cross_country_minutes"]),
        travel_cv=float(trf["travel_cv"]),
        admin_mean_h=float(trf["admin_delay_mean_hours"]),
        capacity_changes=caps,
        raw=raw,
    )


def load_baseline(config_dir: Path | str = CONFIG_DIR) -> dict:
    return load_yaml(Path(config_dir) / "baseline.yaml")


def load_scenarios(config_dir: Path | str = CONFIG_DIR) -> dict[str, dict]:
    return load_yaml(Path(config_dir) / "scenarios.yaml")


def scenario_config(
    scenario_id: str,
    config_dir: Path | str = CONFIG_DIR,
    extra_overrides: dict | None = None,
) -> ModelConfig:
    """Baseline merged with the named scenario's overrides (and optional extras)."""
    scen = load_scenarios(config_dir)
    if scenario_id not in scen:
        raise ConfigError(f"unknown scenario {scenario_id!r}; known: {sorted(scen)}")
    raw = deep_merge(load_baseline(config_dir), scen[scenario_id].get("overrides") or {})
    if extra_overrides:
        raw = deep_merge(raw, extra_overrides)
    return build_config(raw, scenario_id, scen[scenario_id].get("name", ""))


def custom_config(
    overrides: dict | None = None, config_dir: Path | str = CONFIG_DIR
) -> ModelConfig:
    """Baseline with arbitrary overrides (tests, dashboard laboratory)."""
    raw = deep_merge(load_baseline(config_dir), overrides or {})
    return build_config(raw, "custom", "custom")
