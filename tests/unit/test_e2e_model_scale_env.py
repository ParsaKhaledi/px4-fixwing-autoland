"""e2e_runner MODEL_SCALE selects baked params and √S touchdown tolerances."""

from __future__ import annotations

import math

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


def test_scaled_short_uses_baked_params_and_sqrt_s_along_tol():
    env = {"MODEL_SCALE": "5.0"}
    apply_model_scale_flight_env(env, mode="short")
    assert env["PX4_PARAMS_NAME"] == "baked/s5.params"
    expect = f"{60.0 * math.sqrt(5.0):.6g}"
    assert env["E2E_TOUCHDOWN_ALONG_M"] == expect
    assert env["E2E_TOUCHDOWN_TOTAL_M"] == expect
    assert env["E2E_TOUCHDOWN_CROSS_M"] == "30"
    # Stock eas_min 12 ×√5 ≈ 26.83 ≥ FW_AIRSPD_MIN (10×√5 ≈ 22.36).
    assert env["MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MIN_MPS"] == f"{12.0 * math.sqrt(5.0):.6g}"
    assert env["MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MAX_MPS"] == f"{20.0 * math.sqrt(5.0):.6g}"


def test_scaled_eas_min_meets_fw_airspd_min_envelope():
    """Mission eas_min must stay ≥ stock FW_AIRSPD_MIN ×√S (consistency_problems)."""
    for scale in (2.0, 3.0, 5.0):
        env = {"MODEL_SCALE": str(scale)}
        apply_model_scale_flight_env(env, mode="short")
        eas_min = float(env["MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MIN_MPS"])
        fw_min = 10.0 * math.sqrt(scale)
        assert eas_min >= fw_min


def test_invalid_model_scale_raises():
    with pytest.raises(ScaleError, match="exceeds 5 m"):
        _model_scale_from_env({"MODEL_SCALE": "6"})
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
    expect = f"{60.0 * math.sqrt(5.0):.6g}"
    assert env["E2E_TOUCHDOWN_ALONG_M"] == expect
    assert env["E2E_TOUCHDOWN_TOTAL_M"] == expect
