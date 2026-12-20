"""Process-based discrete-event simulation of the cross-border network (SimPy).

Event ordering (docs/conceptual_model.md §5): decision epochs occur at
``t_k = k * epoch_h``. At an epoch the decision process yields one extra
zero-delay timeout, so that every event already scheduled for ``t_k``
(arrivals, discharge readiness, releases, transit completions) is processed
*before* the policy sees the state.

The simulation draws **no** random numbers: every stochastic quantity comes
from the pre-generated :class:`~bordercare.demand.PatientTable`.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np
import simpy

from .demand import PatientTable
from .entities import (
    ALLOWED_TRANSITIONS,
    BlockingPatient,
    Decision,
    FacilityState,
    History,
    PolicyError,
    Snapshot,
    State,
    WaitingPatient,
)
from .resources import Facility, TimeWeighted
from .scenarios import HOURS_PER_DAY, REGIONS, ModelConfig

NAN = float("nan")


@dataclass
class SimResult:
    """Raw output of one simulation run (patient-level arrays + aggregates)."""

    cfg: ModelConfig
    policy_name: str
    facility_names: list[str]
    state: np.ndarray
    t_assign: np.ndarray
    t_bed: np.ndarray
    hosp: np.ndarray  # facility index or -1
    t_ready: np.ndarray
    t_leave_hosp: np.ndarray
    t_ac_assign: np.ndarray
    ac: np.ndarray  # facility index or -1
    t_ac_arr: np.ndarray
    t_final: np.ndarray
    hosp_delay_h: np.ndarray  # realised travel + admin to hospital
    ac_delay_h: np.ndarray  # realised travel + admin to aftercare
    occupied_integral: dict[str, float]  # bed-hours occupied within observation window
    capacity_integral: dict[str, float]  # staffed bed-hours within observation window
    blocking_integral: dict[str, float]  # blocking bed-hours per hospital in window
    waiting_integral: dict[str, float]  # patient-hours waiting per region in window
    daily: dict[str, np.ndarray]  # day-boundary snapshots (warm-up analysis)
    final_discharges: np.ndarray  # times of final discharges (home or from aftercare)
    policy_diag: dict
    n_epochs: int
    wall_time_s: float
    decision_log: list[tuple] = field(default_factory=list)


class Simulation:
    """One replication of one policy on one exogenous patient table."""

    def __init__(
        self,
        cfg: ModelConfig,
        table: PatientTable,
        policy,
        *,
        record_decisions: bool = False,
        check_invariants: bool = True,
    ):
        self.cfg, self.table, self.policy = cfg, table, policy
        self.record = record_decisions
        self.check = check_invariants
        self.env = simpy.Environment()
        win = cfg.cohort_window
        self.fnames = [f.name for f in cfg.facilities]
        self.fidx = {n: i for i, n in enumerate(self.fnames)}
        self.fac: dict[str, Facility] = {
            f.name: Facility(
                f.name, f.kind, f.region, (lambda t, n=f.name: cfg.capacity_at(n, t)), win
            )
            for f in cfg.facilities
        }
        n = len(table)
        self.n = n
        self.state = np.full(n, State.NOT_ARRIVED, dtype=np.int8)
        nan = np.full(n, NAN)
        self.t_assign, self.t_bed, self.t_ready = nan.copy(), nan.copy(), nan.copy()
        self.t_leave_hosp, self.t_ac_assign = nan.copy(), nan.copy()
        self.t_ac_arr, self.t_final = nan.copy(), nan.copy()
        self.hosp_delay, self.ac_delay = nan.copy(), nan.copy()
        self.hosp = np.full(n, -1, dtype=np.int16)
        self.ac = np.full(n, -1, dtype=np.int16)
        self.region_name = [REGIONS[r] for r in table.region]
        self.waiting: dict[int, WaitingPatient] = {}
        self.blocking: dict[int, BlockingPatient] = {}
        self.final_discharges: list[float] = []
        self.decision_log: list[tuple] = []
        # observed history (hourly counts)
        n_hours = int(math.ceil(cfg.horizon_h)) + 2
        self.hist_arr = {r: np.zeros(n_hours) for r in REGIONS}
        self.hist_rel = {h.name: np.zeros(n_hours) for h in cfg.hospitals}
        # time-weighted trackers
        self.tw_wait = {r: TimeWeighted(win) for r in REGIONS}
        self.n_wait = dict.fromkeys(REGIONS, 0)
        self.tw_block = {h.name: TimeWeighted(win) for h in cfg.hospitals}
        self.n_block = {h.name: 0 for h in cfg.hospitals}
        self.daily: dict[str, list] = {}
        self.n_epochs = 0
        # nominal transfer times visible to policies
        nm: dict[tuple[str, str], float] = {}
        for r in REGIONS:
            for h in cfg.hospitals:
                nm[(r, h.name)] = 0.0 if h.region == r else cfg.hosp_cross_min
        for h in cfg.hospitals:
            for a in cfg.aftercare:
                nm[(h.name, a.name)] = cfg.ac_same_min if h.region == a.region else cfg.ac_cross_min
        self.nominal_minutes = nm

    # ------------------------------------------------------------------ state
    def _set_state(self, pid: int, new: State) -> None:
        old = State(self.state[pid])
        if new not in ALLOWED_TRANSITIONS[old]:
            raise PolicyError(f"illegal transition {old.name}->{new.name} for patient {pid}")
        self.state[pid] = new

    def _wait_change(self, region: str, delta: int) -> None:
        self.n_wait[region] += delta
        self.tw_wait[region].update(self.env.now, self.n_wait[region])

    def _block_change(self, hosp: str, delta: int) -> None:
        self.n_block[hosp] += delta
        self.tw_block[hosp].update(self.env.now, self.n_block[hosp])

    # -------------------------------------------------------------- processes
    def _arrivals(self):
        tb = self.table
        for pid in range(self.n):
            t = float(tb.t_arr[pid])
            if t > self.env.now:
                yield self.env.timeout(t - self.env.now)
            region = self.region_name[pid]
            self._set_state(pid, State.WAITING)
            self.waiting[pid] = WaitingPatient(
                pid, region, bool(tb.urgent[pid]), bool(tb.elig_h[pid]), t
            )
            self._wait_change(region, +1)
            if not tb.elig_h[pid]:
                self.hist_arr[region][int(t)] += 1

    def _hospital_stay(self, pid: int, hosp: str, delay: float):
        if delay > 0:
            yield self.env.timeout(delay)
        fac = self.fac[hosp]
        fac.occupy_reserved(self.env.now)
        self._set_state(pid, State.IN_TREATMENT)
        self.t_bed[pid] = self.env.now
        yield self.env.timeout(float(self.table.los_h[pid]))
        self.t_ready[pid] = self.env.now
        if self.table.needs_ac[pid]:
            self._set_state(pid, State.BLOCKING)
            self.blocking[pid] = BlockingPatient(
                pid, self.region_name[pid], hosp, bool(self.table.elig_ac[pid]), self.env.now
            )
            self._block_change(hosp, +1)
        else:
            fac.release(self.env.now)
            self.hist_rel[hosp][int(self.env.now)] += 1
            self.t_leave_hosp[pid] = self.env.now
            self._set_state(pid, State.DISCHARGED)
            self.t_final[pid] = self.env.now
            self.final_discharges.append(self.env.now)

    def _aftercare_stay(self, pid: int, ac: str, delay: float):
        if delay > 0:
            yield self.env.timeout(delay)
        fac = self.fac[ac]
        fac.occupy_reserved(self.env.now)
        self._set_state(pid, State.IN_AFTERCARE)
        self.t_ac_arr[pid] = self.env.now
        yield self.env.timeout(float(self.table.los_ac[pid]))
        fac.release(self.env.now)
        self._set_state(pid, State.DISCHARGED)
        self.t_final[pid] = self.env.now
        self.final_discharges.append(self.env.now)

    def _daily_monitor(self):
        d = 0
        while True:
            for name, f in self.fac.items():
                self.daily.setdefault(f"occ_{name}", []).append(f.occupied)
            for r in REGIONS:
                self.daily.setdefault(f"wait_{r}", []).append(self.n_wait[r])
            for h in self.n_block:
                self.daily.setdefault(f"block_{h}", []).append(self.n_block[h])
            d += 1
            t_next = d * HOURS_PER_DAY
            if t_next >= self.cfg.horizon_h:
                return
            yield self.env.timeout(t_next - self.env.now)

    def _epochs(self):
        k = 1
        dt = self.cfg.epoch_h
        while True:
            t_next = k * dt
            if t_next >= self.cfg.horizon_h:
                return
            yield self.env.timeout(t_next - self.env.now)
            yield self.env.timeout(0)  # after all events already scheduled at t_k
            self._decide()
            k += 1

    # --------------------------------------------------------------- decisions
    def _snapshot(self) -> Snapshot:
        t = self.env.now
        fs = {
            n: FacilityState(n, f.kind, f.region, f.capacity(t), f.occupied, f.reserved)
            for n, f in self.fac.items()
        }
        hist = None
        if getattr(self.policy, "needs_history", False):
            k = int(math.floor(t + 1e-9))

            def ro(a: np.ndarray) -> np.ndarray:
                v = a[:k]
                v = v.view()
                v.setflags(write=False)
                return v

            hist = History(
                {r: ro(a) for r, a in self.hist_arr.items()},
                {h: ro(a) for h, a in self.hist_rel.items()},
            )
        return Snapshot(
            t=t,
            facilities=fs,
            waiting=tuple(self.waiting.values()),
            blocking=tuple(self.blocking.values()),
            nominal_minutes=self.nominal_minutes,
            nominal_admin_h=self.cfg.admin_mean_h,
            history=hist,
        )

    def _decide(self) -> None:
        self.n_epochs += 1
        snap = self._snapshot()
        dec: Decision = self.policy.decide(snap)
        self._apply(dec)
        if self.check:
            self.check_invariants()

    def _apply(self, dec: Decision) -> None:
        t = self.env.now
        cfg, tb = self.cfg, self.table
        cross_ok = bool(getattr(self.policy, "cross_border", False))
        seen: set[int] = set()
        # 1) aftercare placements first: they release hospital beds now
        for pid, ac in dec.placements:
            if pid in seen or pid not in self.blocking:
                raise PolicyError(f"placement of non-blocking or duplicate patient {pid}")
            seen.add(pid)
            bp = self.blocking[pid]
            fac_a = self.fac.get(ac)
            if fac_a is None or fac_a.kind != "aftercare":
                raise PolicyError(f"unknown aftercare facility {ac}")
            home = fac_a.region == bp.region
            if not home and not (cross_ok and bp.elig_cross):
                raise PolicyError(f"ineligible aftercare placement {pid}->{ac}")
            h = bp.hospital
            fac_a.reserve(t)  # raises CapacityError if no place
            self.fac[h].release(t)
            self.hist_rel[h][int(t)] += 1
            del self.blocking[pid]
            self._block_change(h, -1)
            self._set_state(pid, State.IN_TRANSIT_TO_AFTERCARE)
            self.t_leave_hosp[pid] = t
            self.t_ac_assign[pid] = t
            self.ac[pid] = self.fidx[ac]
            same_country = self.fac[h].region == fac_a.region
            travel = (
                cfg.ac_same_min / 60 * tb.v_ac_same[pid]
                if same_country
                else cfg.ac_cross_min / 60 * tb.v_ac_cross[pid]
            )
            delay = float(travel + (0.0 if home else tb.admin_ac[pid]))
            self.ac_delay[pid] = delay
            self.env.process(self._aftercare_stay(pid, ac, delay))
            if self.record:
                self.decision_log.append((t, "place", pid, ac))
        # 2) admissions
        for pid, hosp in dec.admissions:
            if pid in seen or pid not in self.waiting:
                raise PolicyError(f"admission of non-waiting or duplicate patient {pid}")
            seen.add(pid)
            wp = self.waiting[pid]
            fac_h = self.fac.get(hosp)
            if fac_h is None or fac_h.kind != "hospital":
                raise PolicyError(f"unknown hospital {hosp}")
            home = fac_h.region == wp.region
            if not home and not (cross_ok and wp.elig_cross):
                raise PolicyError(f"ineligible admission {pid}->{hosp}")
            fac_h.reserve(t)
            del self.waiting[pid]
            self._wait_change(wp.region, -1)
            self._set_state(pid, State.IN_TRANSIT_TO_HOSP)
            self.t_assign[pid] = t
            self.hosp[pid] = self.fidx[hosp]
            delay = (
                0.0
                if home
                else float(cfg.hosp_cross_min / 60 * tb.v_hosp_cross[pid] + tb.admin_h[pid])
            )
            self.hosp_delay[pid] = delay
            self.env.process(self._hospital_stay(pid, hosp, delay))
            if self.record:
                self.decision_log.append((t, "admit", pid, hosp))

    # -------------------------------------------------------------- invariants
    def check_invariants(self) -> None:
        """Conservation and resource-accounting checks (raise AssertionError)."""
        st = self.state
        counts = np.bincount(st, minlength=len(State))
        arrived = int(np.sum(self.table.t_arr <= self.env.now))
        assert self.n - counts[State.NOT_ARRIVED] <= arrived, "patient appeared before arrival"
        assert counts[State.WAITING] == len(self.waiting), "waiting set mismatch"
        assert counts[State.BLOCKING] == len(self.blocking), "blocking set mismatch"
        nf = len(self.fnames)
        in_h = np.isin(st, (State.IN_TREATMENT, State.BLOCKING))
        occ_h = np.bincount(self.hosp[in_h], minlength=nf)
        res_h = np.bincount(self.hosp[st == State.IN_TRANSIT_TO_HOSP], minlength=nf)
        occ_a = np.bincount(self.ac[st == State.IN_AFTERCARE], minlength=nf)
        res_a = np.bincount(self.ac[st == State.IN_TRANSIT_TO_AFTERCARE], minlength=nf)
        for i, name in enumerate(self.fnames):
            f = self.fac[name]
            occ, res = (occ_h[i], res_h[i]) if f.kind == "hospital" else (occ_a[i], res_a[i])
            assert f.occupied == occ, f"{name}: occupied {f.occupied} != patients {occ}"
            assert f.reserved == res, f"{name}: reserved {f.reserved} != in transit {res}"
            assert f.occupied >= 0 and f.reserved >= 0, f"{name}: negative counter"

    # ---------------------------------------------------------------------- run
    def run(self) -> SimResult:
        t0 = time.perf_counter()
        env = self.env
        env.process(self._arrivals())
        env.process(self._epochs())
        env.process(self._daily_monitor())
        if hasattr(self.policy, "reset"):
            self.policy.reset()
        env.run(until=self.cfg.horizon_h)
        if self.check:
            self.check_invariants()
        T = self.cfg.horizon_h
        a, b = self.cfg.cohort_window
        occ_int, cap_int = {}, {}
        for n, f in self.fac.items():
            occ_int[n] = f.tw_occupied.close(T)
            cap_int[n] = _capacity_integral(self.cfg, n, a, b)
        return SimResult(
            cfg=self.cfg,
            policy_name=getattr(self.policy, "name", type(self.policy).__name__),
            facility_names=self.fnames,
            state=self.state.copy(),
            t_assign=self.t_assign,
            t_bed=self.t_bed,
            hosp=self.hosp,
            t_ready=self.t_ready,
            t_leave_hosp=self.t_leave_hosp,
            t_ac_assign=self.t_ac_assign,
            ac=self.ac,
            t_ac_arr=self.t_ac_arr,
            t_final=self.t_final,
            hosp_delay_h=self.hosp_delay,
            ac_delay_h=self.ac_delay,
            occupied_integral=occ_int,
            capacity_integral=cap_int,
            blocking_integral={h: tw.close(T) for h, tw in self.tw_block.items()},
            waiting_integral={r: tw.close(T) for r, tw in self.tw_wait.items()},
            daily={k: np.asarray(v) for k, v in self.daily.items()},
            final_discharges=np.asarray(self.final_discharges),
            policy_diag=self.policy.diagnostics() if hasattr(self.policy, "diagnostics") else {},
            n_epochs=self.n_epochs,
            wall_time_s=time.perf_counter() - t0,
            decision_log=self.decision_log,
        )


def _capacity_integral(cfg: ModelConfig, name: str, a: float, b: float) -> float:
    """Staffed bed-hours of ``name`` over [a, b) (capacity is piecewise constant)."""
    cuts = {a, b}
    for w in cfg.capacity_changes:
        if w.target == name:
            cuts.update(x for x in (w.start_h, w.end_h) if a < x < b)
    pts = sorted(cuts)
    pairs = zip(pts[:-1], pts[1:], strict=True)
    return float(sum(cfg.capacity_at(name, lo) * (hi - lo) for lo, hi in pairs))


def simulate(cfg: ModelConfig, table: PatientTable, policy, **kw) -> SimResult:
    """Convenience wrapper: run one simulation and return its result."""
    return Simulation(cfg, table, policy, **kw).run()
