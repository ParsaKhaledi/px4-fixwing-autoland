"""Mission YAML loading, env overrides and fail-fast validation."""

import copy

import pytest
import yaml

from mission_service.config import ConfigError, apply_env_overrides, config_from_dict, load_config

pytestmark = pytest.mark.unit


@pytest.fixture
def raw(root):
    return yaml.safe_load((root / "src/mission_service/config/mission.yaml").read_text())


def test_shipped_config_is_valid(cfg):
    assert cfg.profile == "short"
    assert cfg.loiter.radius_m == 120.0
    assert cfg.landing_target.final_mode == "px4_mission_landing"
    assert cfg.landing_target.gate_height_m == pytest.approx(400 * 0.08748866, rel=1e-4)


def test_demo_and_rl_profiles_parse(raw):
    raw["profile"] = "demo"
    assert config_from_dict(raw).profile == "demo"
    raw["profile"] = "rl"
    assert config_from_dict(raw).profile == "rl"


def test_enabled_alias_selects_demo_when_profile_unset(root):
    cfg = load_config(
        root / "src/mission_service/config/mission.yaml",
        env={"MISSION_CFG__PX4_LAND__ENABLED": "true"},
    )
    assert cfg.profile == "demo"


def test_profile_and_alias_must_agree(root):
    path = root / "src/mission_service/config/mission.yaml"
    with pytest.raises(ConfigError, match="disagrees"):
        load_config(path, env={"MISSION_CFG__PROFILE": "short", "MISSION_CFG__PX4_LAND__ENABLED": "true"})
    with pytest.raises(ConfigError, match="disagrees"):
        load_config(path, env={"MISSION_CFG__PROFILE": "demo", "MISSION_CFG__PX4_LAND__ENABLED": "false"})


def test_env_override_types(root):
    env = {
        "MISSION_CFG__LOITER__RADIUS_M": "150",
        "MISSION_CFG__PREFLIGHT__REQUIRE_PARAM_READBACK": "false",
        "MISSION_CFG__RL_INTERFACE__WARMUP_COMMANDS": "5",
        "MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MAX_MPS": "19.5",
    }
    cfg = load_config(root / "src/mission_service/config/mission.yaml", env=env)
    assert cfg.loiter.radius_m == 150.0
    assert cfg.preflight.require_param_readback is False
    assert cfg.rl_interface.warmup_commands == 5
    assert cfg.rl_interface.limits.eas_max_mps == 19.5


def test_env_override_unknown_key_fails(raw):
    with pytest.raises(ConfigError, match="unknown key"):
        apply_env_overrides(raw, {"MISSION_CFG__LOITER__RADIUS": "1"})
    with pytest.raises(ConfigError, match="unknown section"):
        apply_env_overrides(raw, {"MISSION_CFG__NOPE__X": "1"})


def test_env_override_bad_bool(raw):
    with pytest.raises(ConfigError, match="boolean"):
        apply_env_overrides(raw, {"MISSION_CFG__PREFLIGHT__REQUIRE_PARAM_READBACK": "maybe"})


def test_env_override_null(raw):
    apply_env_overrides(raw, {"MISSION_CFG__LANDING_TARGET__ALT_AMSL_M": "520.5"})
    assert raw["landing_target"]["alt_amsl_m"] == 520.5
    apply_env_overrides(raw, {"MISSION_CFG__LANDING_TARGET__ALT_AMSL_M": "null"})
    assert raw["landing_target"]["alt_amsl_m"] is None


def test_all_errors_reported_at_once(raw):
    bad = copy.deepcopy(raw)
    bad["loiter"]["radius_m"] = 5
    bad["landing_target"]["final_mode"] = "crash"
    bad["failsafe"]["final_action"] = "explode"
    with pytest.raises(ConfigError) as exc:
        config_from_dict(bad)
    text = str(exc.value)
    assert "loiter.radius_m" in text and "final_mode" in text and "final_action" in text


@pytest.mark.parametrize(
    "mutate,needle",
    [
        (lambda d: d.pop("timeouts"), "missing section 'timeouts'"),
        (lambda d: d["loiter"].pop("radius_m"), "loiter.radius_m is missing"),
        (lambda d: d["loiter"].update(extra=1), "loiter.extra is not a known key"),
        (lambda d: d.update(schema_version=2), "schema_version"),
        (lambda d: d.update(bogus={}), "unknown top-level section"),
        (lambda d: d["takeoff"].update(alt_agl_m="high"), "finite number"),
        (lambda d: d["takeoff"].update(alt_agl_m=float("nan")), "finite number"),
        (lambda d: d["preflight"].update(require_param_readback="yes"), "true/false"),
        (lambda d: d["loiter"].update(alt_agl_m=20), "loiter.alt_agl_m must be >= takeoff"),
        (lambda d: d["loiter"].update(center_lat_deg=47.0), "both be set"),
        (lambda d: d["rl_interface"]["limits"].update(eas_min_mps=25), "eas_min_mps < eas_max_mps"),
        (lambda d: d["rl_interface"].update(max_command_age_s=2.0), "max_command_age_s"),
        (lambda d: d["rl_interface"].update(command_timeout_s=0.01), "command_timeout_s"),
        (lambda d: d["rl_interface"]["limits"].update(alt_min_m=90), "never reach the gate"),
        (lambda d: d["rl_interface"]["limits"].update(geofence_radius_m=100), "geofence"),
        (lambda d: d["landing_target"].update(runway_heading_deg=360), "runway_heading_deg"),
        (lambda d: d["timeouts"].update(arm_s=0), "timeouts.arm_s"),
        (lambda d: d["retries"].update(command_attempts=0), "command_attempts"),
    ],
)
def test_invalid_values_fail_fast(raw, mutate, needle):
    mutate(raw)
    with pytest.raises(ConfigError, match=needle):
        config_from_dict(raw)


def test_missing_file_and_bad_yaml(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.yaml", env={})
    f = tmp_path / "bad.yaml"
    f.write_text("a: [1, 2")
    with pytest.raises(ConfigError, match="not valid YAML"):
        load_config(f, env={})
    f.write_text("- just a list")
    with pytest.raises(ConfigError, match="mapping"):
        load_config(f, env={})


def test_absolute_loiter_center_accepted(raw):
    raw["loiter"]["center_lat_deg"] = 47.40
    raw["loiter"]["center_lon_deg"] = 8.55
    assert config_from_dict(raw).loiter.center_lat_deg == 47.40


def test_model_scale_scales_stock_eas_box(root):
    path = root / "src/mission_service/config/mission.yaml"
    stock = load_config(path, env={})
    assert stock.rl_interface.limits.eas_min_mps == 12.0
    scaled = load_config(path, env={"MODEL_SCALE": "5"})
    speed = 5.0**0.5
    assert scaled.rl_interface.limits.eas_min_mps == pytest.approx(12.0 * speed, rel=1e-6)
    assert scaled.rl_interface.limits.eas_max_mps <= 20.0 * speed
    # Already-scaled e2e_runner values are left alone.
    already = load_config(
        path,
        env={
            "MODEL_SCALE": "5",
            "MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MIN_MPS": "26.8",
            "MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MAX_MPS": "44.7",
        },
    )
    assert already.rl_interface.limits.eas_min_mps == pytest.approx(26.8)
    assert already.rl_interface.limits.eas_max_mps == pytest.approx(44.7)


def test_half_set_loiter_center_is_an_error_not_a_crash(raw):
    d = copy.deepcopy(raw)
    d["loiter"]["center_lat_deg"] = 47.4
    with pytest.raises(ConfigError, match="both be set"):
        config_from_dict(d)
    d["loiter"]["center_lat_deg"], d["loiter"]["center_lon_deg"] = None, 8.5
    with pytest.raises(ConfigError, match="both be set"):
        config_from_dict(d)
