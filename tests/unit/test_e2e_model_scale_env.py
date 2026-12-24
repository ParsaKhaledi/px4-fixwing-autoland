"""e2e_runner MODEL_SCALE selects baked params and stock×S grade bounds."""

from __future__ import annotations

import math
import struct

import pytest

from scripts.e2e_runner import _model_scale_from_env, apply_model_scale_flight_env
from scripts.model_scale.contract import ScaleError

pytestmark = pytest.mark.unit


def test_stock_scale_leaves_params_and_tolerances_alone():
    env = {"MODEL_SCALE": "1", "E2E_TOUCHDOWN_ALONG_M": "60"}
    apply_model_scale_flight_env(env, mode="short")
    assert "PX4_PARAMS_NAME" not in env
    assert env["E2E_TOUCHDOWN_ALONG_M"] == "60"
    assert "MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MIN_MPS" not in env


def test_scaled_short_uses_baked_params_and_stock_times_s_gates():
    env = {"MODEL_SCALE": "5.0"}
    apply_model_scale_flight_env(env, mode="short")
    assert env["PX4_PARAMS_NAME"] == "baked/s5.params"
    assert env["E2E_TOUCHDOWN_ALONG_M"] == "300"
    assert env["E2E_TOUCHDOWN_TOTAL_M"] == "300"
    assert env["E2E_TOUCHDOWN_CROSS_M"] == "150"
    assert env["E2E_WAYPOINT_POS_M"] == "150"
    s10 = {"MODEL_SCALE": "10.0"}
    apply_model_scale_flight_env(s10, mode="short")
    assert s10["PX4_PARAMS_NAME"] == "baked/s10.params"
    assert s10["E2E_TOUCHDOWN_ALONG_M"] == "600"
    assert s10["E2E_TOUCHDOWN_TOTAL_M"] == "600"
    assert s10["E2E_TOUCHDOWN_CROSS_M"] == "300"
    assert s10["E2E_WAYPOINT_POS_M"] == "300"
    # Stock eas_min 12 ×√5 ≥ FW_AIRSPD_MIN (10×√5); eas_max ≤ float32 FW_MAX.
    eas_min = float(env["MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MIN_MPS"])
    eas_max = float(env["MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MAX_MPS"])
    assert eas_min >= 10.0 * math.sqrt(5.0)
    assert eas_max <= struct.unpack("f", struct.pack("f", 20.0 * math.sqrt(5.0)))[0]


def test_scaled_eas_limits_fit_fw_airspd_float32_envelope():
    """Mission EAS box must satisfy consistency_problems vs float32 FW_AIRSPD_*."""
    for scale in (2.0, 3.0, 5.0, 10.0):
        env = {"MODEL_SCALE": str(scale)}
        apply_model_scale_flight_env(env, mode="short")
        speed = math.sqrt(scale)
        fw_min = struct.unpack("f", struct.pack("f", 10.0 * speed))[0]
        fw_max = struct.unpack("f", struct.pack("f", 20.0 * speed))[0]
        eas_min = float(env["MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MIN_MPS"])
        eas_max = float(env["MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MAX_MPS"])
        assert eas_min >= fw_min
        assert eas_max <= fw_max


def test_invalid_model_scale_raises():
    with pytest.raises(ScaleError, match="exceeds 10 m"):
        _model_scale_from_env({"MODEL_SCALE": "11"})
    with pytest.raises(ScaleError, match="positive"):
        _model_scale_from_env({"MODEL_SCALE": "-1"})
    with pytest.raises(ValueError):
        _model_scale_from_env({"MODEL_SCALE": "not-a-number"})


def test_rl_land_keeps_its_params_file():
    env = {"MODEL_SCALE": "3", "PX4_PARAMS_NAME": "gps_only_fw_rl_land.params"}
    apply_model_scale_flight_env(env, mode="rl_land")
    assert env["PX4_PARAMS_NAME"] == "gps_only_fw_rl_land.params"


def test_explicit_touchdown_env_is_not_overwritten():
    env = {
        "MODEL_SCALE": "4",
        "E2E_TOUCHDOWN_ALONG_M": "200",
        "E2E_TOUCHDOWN_TOTAL_M": "200",
    }
    apply_model_scale_flight_env(
        env,
        mode="short",
        touchdown_from_caller=frozenset({"E2E_TOUCHDOWN_ALONG_M", "E2E_TOUCHDOWN_TOTAL_M"}),
    )
    assert env["E2E_TOUCHDOWN_ALONG_M"] == "200"
    assert env["PX4_PARAMS_NAME"] == "baked/s4.params"


def test_stock_temporary_sixty_is_replaced_when_scaled():
    env = {
        "MODEL_SCALE": "5",
        "E2E_TOUCHDOWN_ALONG_M": "60",
        "E2E_TOUCHDOWN_TOTAL_M": "60",
    }
    apply_model_scale_flight_env(env, mode="short", touchdown_from_caller=frozenset())
    assert env["E2E_TOUCHDOWN_ALONG_M"] == "300"
    assert env["E2E_TOUCHDOWN_TOTAL_M"] == "300"
    assert env["E2E_TOUCHDOWN_CROSS_M"] == "150"
    assert env["E2E_WAYPOINT_POS_M"] == "150"
