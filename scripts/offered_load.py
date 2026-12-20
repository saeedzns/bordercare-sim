"""Analytical offered load per facility and scenario (input-only; no simulation output).

Offered load = mean arrival rate x mean length of stay, averaged over the
observation window (surges and capacity changes included), divided by the staffed
capacity averaged over the same window. Home-region routing is assumed (as under
P0); rho > 1 means the facility cannot keep up in the long run without help.
"""

from __future__ import annotations

import numpy as np

from bordercare.scenarios import REGIONS, load_scenarios, scenario_config


def main() -> None:
    print("| Scenario | ρ H_NL | ρ H_DE | ρ AC_NL | ρ AC_DE | ρ AC total |")
    print("|---|---|---|---|---|---|")
    for sid in load_scenarios():
        c = scenario_config(sid)
        a, b = c.cohort_window
        ts = np.arange(a, b, 1.0)
        out = []
        load_ac_total = cap_ac_total = 0.0
        for kind in ("hospital", "aftercare"):
            for r in REGIONS:
                fac = c.hospital_of(r) if kind == "hospital" else c.aftercare_of(r)
                lam = np.mean([c.base_rate_per_h[r] * c.rate_multiplier[r] * c.surge_factor(r, t)
                               for t in ts])  # fmt: skip
                if kind == "hospital":
                    load = lam * c.hospital_los.mean_h
                else:
                    load = lam * c.p_aftercare * c.aftercare_los.mean_h
                cap = np.mean([c.capacity_at(fac, t) for t in ts])
                if kind == "aftercare":
                    load_ac_total += load
                    cap_ac_total += cap
                out.append(load / cap)
        out.append(load_ac_total / cap_ac_total)
        print(f"| {sid} | " + " | ".join(f"{v:.2f}" for v in out) + " |")


if __name__ == "__main__":
    main()
