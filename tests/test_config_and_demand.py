import numpy as np
import pytest

from bordercare.demand import generate_patients
from bordercare.scenarios import ConfigError, custom_config, load_scenarios, scenario_config


def test_all_scenarios_load_and_hash_differs():
    hashes = set()
    for sid in load_scenarios():
        cfg = scenario_config(sid)
        assert cfg.horizon_h == 210 * 24
        hashes.add(cfg.config_hash())
    assert len(hashes) == len(load_scenarios())


def test_invalid_configs_rejected():
    with pytest.raises(ConfigError):
        custom_config({"patients": {"p_urgent": 1.5}})
    with pytest.raises(ConfigError):
        custom_config({"decision": {"epoch_hours": 0}})
    with pytest.raises(ConfigError):
        custom_config(
            {"capacity_changes": [{"facility": "X", "start_day": 0, "end_day": 1, "factor": 0.5}]}
        )


def test_capacity_window_and_rounding():
    cfg = scenario_config("S06")
    a = cfg.warmup_h
    assert cfg.capacity_at("H_NL", a + 19 * 24) == 60
    assert cfg.capacity_at("H_NL", a + 20 * 24) == 48
    assert cfg.capacity_at("H_NL", a + 50 * 24) == 60
    assert scenario_config("S07").capacity_at("AC_NL", 0.0) == 26  # 34*0.75=25.5 -> 26


def test_patient_table_deterministic_and_seed_sensitive():
    cfg = scenario_config("S01")
    t1, t2 = generate_patients(cfg, 11, 3), generate_patients(cfg, 11, 3)
    assert t1.fingerprint() == t2.fingerprint()
    assert generate_patients(cfg, 11, 4).fingerprint() != t1.fingerprint()
    assert generate_patients(cfg, 12, 3).fingerprint() != t1.fingerprint()
    assert np.all(np.diff(t1.t_arr) >= 0)


def test_region_streams_independent():
    """Changing NL demand must not change DE patients (keyed streams)."""
    cfg_a = scenario_config("S01")
    cfg_b = scenario_config("S05")  # NL x1.25, DE x0.90 -> DE changes, so compare S03
    cfg_c = scenario_config("S03")  # surge NL only
    ta, tc = generate_patients(cfg_a, 5, 0), generate_patients(cfg_c, 5, 0)
    de_a, de_c = ta.region == 1, tc.region == 1
    np.testing.assert_array_equal(ta.t_arr[de_a], tc.t_arr[de_c])
    np.testing.assert_array_equal(ta.los_h[de_a], tc.los_h[de_c])
    # NL patients before the surge window are unaffected, too
    pre = cfg_c.warmup_h + 20 * 24
    na, nc = (ta.region == 0) & (ta.t_arr < pre), (tc.region == 0) & (tc.t_arr < pre)
    np.testing.assert_array_equal(ta.t_arr[na], tc.t_arr[nc])
    assert cfg_b.scenario_id == "S05"


def test_input_distributions_match_specification():
    cfg = scenario_config("S01")
    tabs = [generate_patients(cfg, 99, r) for r in range(20)]
    los = np.concatenate([t.los_h for t in tabs]) / 24
    ac = np.concatenate([t.los_ac for t in tabs]) / 24
    urg = np.concatenate([t.urgent for t in tabs])
    need = np.concatenate([t.needs_ac for t in tabs])
    n_nl = np.mean([np.sum(t.region == 0) for t in tabs]) / (cfg.horizon_h / 24)
    assert abs(los.mean() - 5.0) < 0.15 and abs(los.std() / los.mean() - 0.9) < 0.08
    assert abs(ac.mean() - 12.0) < 0.4
    assert abs(urg.mean() - 0.30) < 0.02 and abs(need.mean() - 0.25) < 0.02
    assert abs(n_nl - 10.2) < 0.4
    elig = np.concatenate([t.elig_h for t in tabs])
    assert not np.any(elig & urg)  # urgent never eligible (assumption A4)
