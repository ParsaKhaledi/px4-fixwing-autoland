"""e2e_runner MODEL_SCALE selects baked params and √S touchdown tolerances."""

from __future__ import annotations

import math

import pytest

from scripts.e2e_runner import apply_model_scale_flight_env

pytestmark = pytest.mark.unit


def test_stock_scale_leaves_params_and_tolerances_alone():
    env = {"MODEL_SCALE": "1", "E2E_TOUCHDOWN_ALONG_M": "60"}
    apply_model_scale_flight_env(env, mode="short")
    assert "PX4_PARAMS_NAME" not in env
    assert env["E2E_TOUCHDOWN_ALONG_M"] == "60"


def test_scaled_short_uses_baked_params_and_sqrt_s_along_tol():
    env = {"MODEL_SCALE": "5.0"}
    apply_model_scale_flight_env(env, mode="short")
    assert env["PX4_PARAMS_NAME"] == "baked/s5.params"
    expect = f"{60.0 * math.sqrt(5.0):.6g}"
    assert env["E2E_TOUCHDOWN_ALONG_M"] == expect
    assert env["E2E_TOUCHDOWN_TOTAL_M"] == expect
    assert env["E2E_TOUCHDOWN_CROSS_M"] == "30"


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
        touchdown_from_caller=frozenset(
            {"E2E_TOUCHDOWN_ALONG_M", "E2E_TOUCHDOWN_TOTAL_M"}
        ),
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
