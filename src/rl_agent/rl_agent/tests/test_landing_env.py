"""Synthetic-telemetry checks for LandingEnv.

These tests do not fly an aircraft. The numbers they expect are the
archive's reward weights and the line-through-origin glide path.
"""

import math

import numpy as np

from rl_agent.config import RLConfig
from rl_agent.landing_env import LandingEnv


def create_test_data():
    """Create a valid synthetic aircraft observation."""

    return {
        "runway_along_m": 1000.0,
        "runway_cross_m": 50.0,
        "height_above_touchdown_m": 120.0,
        "distance_to_touchdown_m": 1002.0,
        "roll_rad": 0.05,
        "pitch_rad": -0.03,
        "yaw_rad": 0.2,
        "course_rad": 0.18,
        "angular_velocity_frd_rps": [
            0.01,
            0.02,
            0.01,
        ],
        "groundspeed_mps": 18.0,
        "airspeed_eas_mps": 19.0,
        "wind_ne_mps": [
            3.0,
            2.0,
        ],
        "runway_heading_rad": 0.0,
        "gate_along_m": 400.0,
        "gate_height_m": 35.0,
        "position_valid": True,
    }


def create_gate_data():
    """Create an observation exactly at the approach gate."""

    data = create_test_data()

    data.update(
        {
            "runway_along_m": 400.0,
            "runway_cross_m": 5.0,
            "height_above_touchdown_m": 35.0,
            "distance_to_touchdown_m": 400.0,
            "roll_rad": 0.0,
            "pitch_rad": 0.0,
            "yaw_rad": 0.0,
            "course_rad": 0.0,
            "angular_velocity_frd_rps": [
                0.0,
                0.0,
                0.0,
            ],
            "groundspeed_mps": 16.0,
            "airspeed_eas_mps": 16.0,
            "wind_ne_mps": [
                0.0,
                0.0,
            ],
        }
    )

    return data


def run_test(name, test_function):
    print(f"\n{name}")

    test_function()

    print("PASSED")


# =========================================================
# Test 1: Configuration
# =========================================================


def test_config():
    config = RLConfig()

    assert config.OBSERVATION_DIM == 18
    assert config.ACTION_DIM == 4

    assert len(config.OBSERVATION_KEYS) == 18
    assert len(config.OBSERVATION_SCALES) == 18

    assert config.MIN_AIRSPEED_MPS == 12.0
    assert config.MAX_AIRSPEED_MPS == 20.0

    print("Observation dimension:", config.OBSERVATION_DIM)
    print("Action dimension:", config.ACTION_DIM)


# =========================================================
# Test 2: Observation
# =========================================================


def test_observation():
    env = LandingEnv()

    data = create_test_data()

    observation = env.build_observation(data)

    assert observation.shape == (18,)
    assert observation.dtype == np.float32

    assert np.all(np.isfinite(observation))

    assert np.all(observation >= -1.0)
    assert np.all(observation <= 1.0)

    print("Observation shape:", observation.shape)
    print("Observation:", observation)


# =========================================================
# Test 3: Action mapping
# =========================================================


def test_action_mapping():
    env = LandingEnv()

    data = create_test_data()

    action = np.array(
        [0.5, 0.0, -0.5, 0.0],
        dtype=np.float32,
    )

    command = env.map_action(action, data)

    assert math.isfinite(command["course_rad"])
    assert math.isfinite(command["altitude_m"])
    assert math.isfinite(command["equivalent_airspeed_mps"])

    # 0.5 * 30 degrees = 15 degrees
    assert math.isclose(
        command["course_rad"],
        math.radians(15.0),
        abs_tol=1e-5,
    )

    # Zero altitude correction must follow nominal glide height.
    # At along=1000 and gate=(400, 35):
    # nominal height = 35 / 400 * 1000 = 87.5 m
    assert math.isclose(
        command["altitude_m"],
        87.5,
        abs_tol=1e-4,
    )

    # Action -0.5 maps to EAS 14 m/s.
    assert math.isclose(
        command["equivalent_airspeed_mps"],
        14.0,
        abs_tol=1e-4,
    )

    assert math.isnan(command["airspeed_direction_rad"])
    assert math.isnan(command["lateral_accel_mps2"])
    assert math.isnan(command["height_rate_mps"])

    print("Mapped command:")
    for key, value in command.items():
        print(f"  {key}: {value}")


# =========================================================
# Test 4: Altitude correction
# =========================================================


def test_altitude_correction():
    env = LandingEnv()

    data = create_test_data()

    nominal_action = np.array(
        [0.0, 0.0, 0.0, 0.0],
        dtype=np.float32,
    )

    positive_action = np.array(
        [0.0, 1.0, 0.0, 0.0],
        dtype=np.float32,
    )

    negative_action = np.array(
        [0.0, -1.0, 0.0, 0.0],
        dtype=np.float32,
    )

    nominal = env.map_action(
        nominal_action,
        data,
    )["altitude_m"]

    higher = env.map_action(
        positive_action,
        data,
    )["altitude_m"]

    lower = env.map_action(
        negative_action,
        data,
    )["altitude_m"]

    assert math.isclose(nominal, 87.5, abs_tol=1e-4)
    assert math.isclose(higher, 102.5, abs_tol=1e-4)
    assert math.isclose(lower, 72.5, abs_tol=1e-4)

    print("Nominal altitude:", nominal)
    print("Higher altitude:", higher)
    print("Lower altitude:", lower)


# =========================================================
# Test 5: Reward
# =========================================================


def test_reward():
    env = LandingEnv()

    current_data = create_test_data()

    next_data = create_test_data()

    next_data.update(
        {
            "runway_along_m": 900.0,
            "runway_cross_m": 20.0,
            "height_above_touchdown_m": 80.0,
            "distance_to_touchdown_m": 902.0,
            "yaw_rad": 0.05,
            "course_rad": 0.05,
            "groundspeed_mps": 17.0,
            "airspeed_eas_mps": 17.0,
        }
    )

    action = np.array(
        [0.5, 0.0, -0.5, 0.0],
        dtype=np.float32,
    )

    command = env.map_action(
        action,
        current_data,
    )

    reward = env.calculate_reward(
        current_data,
        next_data,
        command,
    )

    assert math.isfinite(reward)

    # 1.375 is the archive guidance reward. The pitch step is extra: action 0
    # asks for the middle of the global box, and the rate limit has not
    # caught up, so the request itself is penalised.
    pitch_cost = env.config.PITCH_STEP_WEIGHT * abs(command["pitch_requested_rad"] - command["pitch_previous_rad"])
    assert math.isclose(
        reward,
        1.375 - pitch_cost,
        abs_tol=1e-4,
    )

    print("Reward:", reward)


# =========================================================
# Test 6: Normal termination check
# =========================================================


def test_normal_termination():
    env = LandingEnv()

    data = create_test_data()

    terminated, success, reason = env.check_termination(data)

    assert terminated is False
    assert success is False
    assert reason == "running"

    print("Terminated:", terminated)
    print("Success:", success)
    print("Reason:", reason)


# =========================================================
# Test 7: Successful approach gate
# =========================================================


def test_successful_gate():
    env = LandingEnv()

    data = create_gate_data()

    terminated, success, reason = env.check_termination(data)

    assert terminated is True
    assert success is True
    assert reason == "approach_gate_reached"

    print("Terminated:", terminated)
    print("Success:", success)
    print("Reason:", reason)


# =========================================================
# Test 8: Invalid EAS
# =========================================================


def test_invalid_eas():
    env = LandingEnv()

    data = create_test_data()

    data["airspeed_eas_mps"] = math.nan

    try:
        env.build_observation(data)

    except ValueError:
        print("Invalid EAS correctly rejected")
        return

    raise AssertionError("Invalid EAS should have raised ValueError")


# =========================================================
# Test 9: Invalid action
# =========================================================


def test_invalid_action():
    env = LandingEnv()

    data = create_test_data()

    action = np.array(
        [0.0, math.nan, 0.0, 0.0],
        dtype=np.float32,
    )

    try:
        env.map_action(action, data)

    except ValueError:
        print("Invalid action correctly rejected")
        return

    raise AssertionError("Invalid action should have raised ValueError")


# =========================================================
# Test 10: Process transition
# =========================================================


def test_process_transition():
    env = LandingEnv()

    current_data = create_test_data()

    next_data = create_test_data()

    next_data.update(
        {
            "runway_along_m": 900.0,
            "runway_cross_m": 20.0,
            "height_above_touchdown_m": 80.0,
            "distance_to_touchdown_m": 902.0,
            "yaw_rad": 0.05,
            "course_rad": 0.05,
            "groundspeed_mps": 17.0,
            "airspeed_eas_mps": 17.0,
        }
    )

    action = np.array(
        [0.5, 0.0, -0.5, 0.0],
        dtype=np.float32,
    )

    result = env.process_transition(
        current_data,
        action,
        next_data,
    )

    observation, command, reward, terminated, truncated, info = result

    assert observation.shape == (18,)
    assert np.all(np.isfinite(observation))

    assert math.isfinite(command["course_rad"])
    assert math.isfinite(command["altitude_m"])
    assert math.isfinite(command["equivalent_airspeed_mps"])

    assert math.isfinite(reward)

    assert terminated is False
    assert truncated is False

    assert info["success"] is False
    assert info["termination_reason"] == "running"

    assert info["episode_steps"] == 1

    print("Observation shape:", observation.shape)
    print("Reward:", reward)
    print("Terminated:", terminated)
    print("Truncated:", truncated)
    print("Info:", info)


# =========================================================
# Test 11: Successful transition reward
# =========================================================


def test_successful_transition():
    env = LandingEnv()

    current_data = create_gate_data()
    next_data = create_gate_data()

    action = np.array(
        [0.0, 0.0, 0.0, 0.0],
        dtype=np.float32,
    )

    result = env.process_transition(
        current_data,
        action,
        next_data,
    )

    observation, command, reward, terminated, truncated, info = result

    assert terminated is True
    assert truncated is False

    assert info["success"] is True
    assert info["termination_reason"] == "approach_gate_reached"

    # Use the command process_transition already mapped. Mapping again would
    # advance the pitch step limit and change the reward.
    expected_base_reward = env.calculate_reward(
        current_data,
        next_data,
        command,
    )
    expected_reward = expected_base_reward + env.config.SUCCESS_REWARD
    assert math.isclose(reward, expected_reward, rel_tol=1e-7, abs_tol=1e-7)

    print("Successful transition reward (one terminal bonus):", reward)
    print("Termination reason:", info["termination_reason"])


# =========================================================
# Main
# =========================================================

if __name__ == "__main__":
    print("=" * 55)
    print("       LANDING ENVIRONMENT TESTS")
    print("=" * 55)

    tests = [
        ("TEST 1: Configuration", test_config),
        ("TEST 2: Observation", test_observation),
        ("TEST 3: Action mapping", test_action_mapping),
        ("TEST 4: Altitude correction", test_altitude_correction),
        ("TEST 5: Reward", test_reward),
        ("TEST 6: Normal termination", test_normal_termination),
        ("TEST 7: Successful approach gate", test_successful_gate),
        ("TEST 8: Invalid EAS", test_invalid_eas),
        ("TEST 9: Invalid action", test_invalid_action),
        ("TEST 10: Process transition", test_process_transition),
        ("TEST 11: Successful transition", test_successful_transition),
    ]

    for name, test_function in tests:
        run_test(name, test_function)

    print("\n" + "=" * 55)
    print("       ALL TESTS COMPLETED SUCCESSFULLY")
    print("=" * 55)
