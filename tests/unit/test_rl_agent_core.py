"""C1–C5 of the RL core. Synthetic telemetry only. Not a flight."""

import math
from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from rl_agent.config import RLConfig
from rl_agent.gym_landing_env import GymnasiumLandingEnv
from rl_agent.landing_env import LandingEnv
from rl_agent.touchdown_env import (
    OBSERVATION_NAMES,
    GymnasiumTouchdownEnv,
    TouchdownConfig,
    TouchdownEnv,
)

pytestmark = pytest.mark.unit


def _sample(**overrides):
    data = {
        "runway_along_m": 1000.0,
        "runway_cross_m": 0.0,
        "height_above_touchdown_m": 87.5,
        "distance_to_touchdown_m": 1000.0,
        "roll_rad": 0.0,
        "pitch_rad": 0.0,
        "yaw_rad": 0.0,
        "course_rad": 0.0,
        "angular_velocity_frd_rps": [0.0, 0.0, 0.0],
        "groundspeed_mps": 16.0,
        "airspeed_eas_mps": 16.0,
        "runway_heading_rad": 0.0,
        "gate_along_m": 400.0,
        "gate_height_m": 35.0,
        "position_valid": True,
    }
    data.update(overrides)
    return data


class _Backend:
    """Records commands. It does not model an aircraft."""

    def __init__(self) -> None:
        self.commands: list[dict] = []
        self.closed = False
        self._along = 700.0

    def reset(self, *, seed=None, options=None):
        self._along = 700.0
        return _sample(runway_along_m=self._along, height_above_touchdown_m=36.0)

    def step(self, command):
        self.commands.append(dict(command))
        self._along -= 10.0
        return _sample(runway_along_m=self._along, height_above_touchdown_m=36.0)

    def close(self) -> None:
        self.closed = True


def test_gym_wrapper_uses_the_given_config():
    # C1. The default constructor still builds RLConfig inside LandingEnv.
    backend = _Backend()
    default_env = GymnasiumLandingEnv(backend)
    assert default_env.core.config.MAX_ALTITUDE_OFFSET_M == RLConfig().MAX_ALTITUDE_OFFSET_M

    custom = RLConfig(MAX_ALTITUDE_OFFSET_M=1.0)
    env = GymnasiumLandingEnv(_Backend(), config=custom)
    assert env.core.config is custom
    assert env.config.MAX_ALTITUDE_OFFSET_M == 1.0


def test_origin_line_is_unchanged_without_path_fields():
    env = LandingEnv()
    data = _sample()
    command = env.map_action(np.array([0.0, 0.0, 0.0, 0.0], dtype=np.float32), data)
    # 35 / 400 * 1000 = 87.5, the archive's origin line.
    assert command["altitude_m"] == pytest.approx(87.5)


def test_reference_path_uses_the_two_endpoints():
    # C2. WP1 (700 m, 40 m) to WP2 (320 m, 30 m). Midpoint along is 510 m.
    env = LandingEnv()
    data = _sample(
        runway_along_m=510.0,
        path_start_along_m=700.0,
        path_start_height_m=40.0,
        path_end_along_m=320.0,
        path_end_height_m=30.0,
    )
    assert env.reference_path(data) == (700.0, 40.0, 320.0, 30.0)
    nominal = env.get_nominal_glide_height(510.0, 400.0, 35.0, env.reference_path(data))
    assert nominal == pytest.approx(35.0)
    # The origin line at this along-track would be 35/400*510, not 35.
    assert nominal != pytest.approx(35.0 / 400.0 * 510.0)
    command = env.map_action(np.zeros(4, dtype=np.float32), data)
    assert command["altitude_m"] == pytest.approx(35.0)


def test_explicit_path_can_command_below_the_old_altitude_floor():
    env = LandingEnv()
    data = _sample(
        runway_along_m=50.0,
        height_above_touchdown_m=3.5,
        path_start_along_m=320.0,
        path_start_height_m=30.0,
        path_end_along_m=50.0,
        path_end_height_m=3.5,
    )
    command = env.map_action(np.zeros(4, dtype=np.float32), data)
    # The old floor is 15 m. The path endpoint is 3.5 m and must survive.
    assert command["altitude_m"] == pytest.approx(3.5)
    assert command["altitude_m"] < env.config.MIN_ALTITUDE_M


def test_partial_path_is_rejected():
    env = LandingEnv()
    data = _sample(path_start_along_m=700.0, path_start_height_m=40.0)
    with pytest.raises(ValueError, match="together"):
        env.reference_path(data)


def test_gym_step_maps_each_action_once():
    # C3.
    backend = _Backend()
    env = GymnasiumLandingEnv(backend)
    env.reset(seed=1)
    calls = {"n": 0}
    original = env.core.map_action

    def _counted(action, current_data):
        calls["n"] += 1
        return original(action, current_data)

    env.core.map_action = _counted  # type: ignore[method-assign]
    _obs, _reward, _terminated, _truncated, info = env.step(np.zeros(4, dtype=np.float32))
    assert calls["n"] == 1
    assert len(backend.commands) == 1
    assert backend.commands[0]["course_rad"] == pytest.approx(info["command"]["course_rad"])
    assert backend.commands[0]["altitude_m"] == pytest.approx(info["command"]["altitude_m"])
    assert math.isfinite(info["command"]["equivalent_airspeed_mps"])


def _gate_sample():
    data = _sample()
    data.update(
        {
            "runway_along_m": 400.0,
            "runway_cross_m": 5.0,
            "height_above_touchdown_m": 35.0,
            "distance_to_touchdown_m": 400.0,
            "airspeed_eas_mps": 16.0,
        }
    )
    return data


def test_path_end_terminal_reaches_the_path_and_still_fails_past_touchdown():
    # C5. Default mode is unchanged: the gate sample is still the gate reason.
    assert LandingEnv().check_termination(_gate_sample())[2] == "approach_gate_reached"

    env = LandingEnv(config=RLConfig(TERMINAL_MODE="path_end"))
    terminated, success, reason = env.check_termination(_gate_sample())
    assert (terminated, success, reason) == (True, True, "path_end_reached")

    missed = _gate_sample()
    missed["runway_along_m"] = 10.0
    assert env.check_termination(missed)[2] == "path_end_missed"

    passed = _gate_sample()
    passed["runway_along_m"] = -0.5
    passed["distance_to_touchdown_m"] = 0.5
    assert env.check_termination(passed)[2] == "touchdown_point_passed"

    with pytest.raises(ValueError, match="TERMINAL_MODE"):
        RLConfig(TERMINAL_MODE="touchdown")


def _ground(**overrides):
    data = {
        "along_to_stop_m": 20.0,
        "cross_m": 0.0,
        "height_agl_m": 1.0,
        "vertical_speed_mps": -0.4,
        "groundspeed_mps": 8.0,
        "airspeed_eas_mps": 8.0,
        "pitch_rad": math.radians(5.0),
        "roll_rad": 0.0,
        "yaw_error_rad": 0.0,
        "pitch_rate_rps": 0.0,
        "roll_rate_rps": 0.0,
        "ground_contact": False,
        "phase": "flare",
        "dt_s": 0.1,
    }
    data.update(overrides)
    return data


def _quiet(**weights: Any) -> TouchdownConfig:
    """Every reward weight off, then the ones this test turns on."""
    base = TouchdownConfig(
        SINK_CONTACT_WEIGHT=0.0,
        PITCH_BAND_WEIGHT=0.0,
        BOUNCE_PENALTY=0.0,
        COAST_SPEED_WEIGHT=0.0,
        STOP_ERROR_WEIGHT=0.0,
        OVERRUN_WEIGHT=0.0,
        CROSS_TRACK_WEIGHT=0.0,
        THROTTLE_WEIGHT=0.0,
        PITCH_MARGIN_WEIGHT=0.0,
        PITCH_SATURATION_WEIGHT=0.0,
        PITCH_STEP_WEIGHT=0.0,
        THROTTLE_MISUSE_WEIGHT=0.0,
    )
    if not weights:
        return base
    return replace(base, **weights)


def test_touchdown_observation_is_the_listed_features():
    # The original feature list is 15. Three pitch-limit channels follow it.
    assert len(OBSERVATION_NAMES) == 18
    env = TouchdownEnv()
    assert env.config.OBSERVATION_DIM == 18
    obs = env.build_observation(_ground(phase="taxi", ground_contact=True))
    assert obs.shape == (18,)
    assert obs.dtype == np.float32
    assert np.all(obs >= -1.0) and np.all(obs <= 1.0)
    # phase one-hot sits just before the three limit channels. taxi -> [0, 0, 1].
    assert obs[-7] == pytest.approx(1.0)
    assert list(obs[-6:-3]) == pytest.approx([0.0, 0.0, 1.0])


def test_touchdown_action_endpoints():
    env = TouchdownEnv()
    low = env.map_action(np.array([-1.0, -1.0, -1.0], dtype=np.float32))
    # A second call on the same env is rate-limited, so the box check uses a fresh one.
    high_env = TouchdownEnv()
    high = high_env.map_action(np.array([1.0, 1.0, 1.0], dtype=np.float32))
    assert low["pitch_requested_rad"] == pytest.approx(math.radians(2.5))
    assert high["pitch_requested_rad"] == pytest.approx(math.radians(15.0))
    assert low["throttle"] == pytest.approx(0.0)
    assert high["throttle"] == pytest.approx(0.35)
    assert low["course_offset_rad"] == pytest.approx(math.radians(-10.0))
    assert high["course_offset_rad"] == pytest.approx(math.radians(10.0))


def _terms(env, current, nxt, action):
    command = env.map_action(action)
    first, bounce = env._update_contact(nxt)
    return env.reward_terms(current, nxt, command, first_contact=first, bounce_now=bounce)


def test_each_touchdown_reward_term():
    action = np.zeros(3, dtype=np.float32)  # throttle maps to 0.175

    coast = TouchdownEnv(_quiet(COAST_SPEED_WEIGHT=1.0, A_COAST_MPS2=2.0))
    # d = 8 -> v_ref = sqrt(32) ≈ 5.657. Speed 7.657 is 2 m/s off.
    current = _ground(along_to_stop_m=8.0, groundspeed_mps=7.656854249)
    nxt = _ground(along_to_stop_m=8.0, groundspeed_mps=7.656854249)
    terms = _terms(coast, current, nxt, action)
    assert terms["coast_speed"] == pytest.approx(-2.0, abs=1e-6)
    assert terms["cross_track"] == 0.0

    cross = TouchdownEnv(_quiet(CROSS_TRACK_WEIGHT=1.0))
    terms = _terms(cross, _ground(), _ground(cross_m=1.5), action)
    assert terms["cross_track"] == pytest.approx(-1.5)

    throttle = TouchdownEnv(_quiet(THROTTLE_WEIGHT=1.0))
    terms = _terms(throttle, _ground(), _ground(), np.array([0.0, 1.0, 0.0], dtype=np.float32))
    assert terms["throttle_use"] == pytest.approx(-0.35)

    pitch = TouchdownEnv(_quiet(PITCH_BAND_WEIGHT=1.0))
    # -4 deg is 6.5 deg below the +2.5 deg flare floor. This sample is not on the ground.
    low_pitch = math.radians(-4.0)
    terms = _terms(pitch, _ground(), _ground(pitch_rad=low_pitch, ground_contact=False, phase="flare"), action)
    assert terms["pitch_band"] == pytest.approx(-math.radians(6.5))

    sink = TouchdownEnv(_quiet(SINK_CONTACT_WEIGHT=10.0))
    terms = _terms(sink, _ground(ground_contact=False), _ground(ground_contact=True, vertical_speed_mps=-1.5), action)
    assert terms["sink_contact"] == pytest.approx(-15.0)

    bounce = TouchdownEnv(_quiet(BOUNCE_PENALTY=25.0))
    bounce.had_contact = True
    terms = _terms(bounce, _ground(), _ground(height_agl_m=0.6, ground_contact=True), action)
    assert terms["bounce"] == pytest.approx(-25.0)
    # The penalty is once. A second high sample does not pay it again.
    terms = _terms(bounce, _ground(), _ground(height_agl_m=0.7, ground_contact=True), action)
    assert terms["bounce"] == 0.0

    overrun = TouchdownEnv(_quiet(OVERRUN_WEIGHT=8.0))
    terms = _terms(overrun, _ground(), _ground(along_to_stop_m=-4.0), action)
    assert terms["overrun"] == pytest.approx(-32.0)


def test_touchdown_termination_reasons():
    action = np.zeros(3, dtype=np.float32)

    def once(env, **fields):
        current = _ground()
        nxt = _ground(**fields)
        return env.process_transition(current, action, nxt)

    hard = TouchdownEnv(_quiet())
    _obs, _cmd, _reward, terminated, _trunc, info = once(
        hard, ground_contact=True, vertical_speed_mps=-2.5, phase="flare"
    )
    assert terminated and info["termination_reason"] == "touchdown_sink"

    overrun = TouchdownEnv(_quiet())
    _obs, _cmd, _reward, _term, _trunc, info = once(overrun, along_to_stop_m=-11.0, groundspeed_mps=1.0)
    assert info["termination_reason"] == "overrun"

    wide = TouchdownEnv(_quiet())
    _obs, _cmd, _reward, _term, _trunc, info = once(wide, cross_m=16.0)
    assert info["termination_reason"] == "runway_excursion"

    nose = TouchdownEnv(_quiet())
    _obs, _cmd, _reward, _term, _trunc, info = once(
        nose, ground_contact=True, pitch_rad=math.radians(-4.0), vertical_speed_mps=-0.2, phase="ground"
    )
    assert info["termination_reason"] == "pitch_on_ground"

    bank = TouchdownEnv(_quiet())
    _obs, _cmd, _reward, _term, _trunc, info = once(bank, height_agl_m=1.0, roll_rad=math.radians(11.0))
    assert info["termination_reason"] == "roll_low"

    # Held slow, but 5 m short, so the stop is not a success. Terminal is -|e|.
    short = TouchdownEnv(_quiet(STOP_ERROR_WEIGHT=1.0))
    _obs, _cmd, reward, terminated, _trunc, info = once(
        short,
        along_to_stop_m=5.0,
        groundspeed_mps=0.1,
        ground_contact=True,
        vertical_speed_mps=-0.2,
        height_agl_m=0.2,
        phase="ground",
        dt_s=2.0,
    )
    assert terminated and info["termination_reason"] == "stop_outside_tolerance"
    assert reward == pytest.approx(-5.0)

    good = TouchdownEnv(_quiet(STOP_ERROR_WEIGHT=1.0))
    _obs, _cmd, reward, terminated, truncated, info = once(
        good,
        along_to_stop_m=1.0,
        cross_m=0.5,
        groundspeed_mps=0.1,
        ground_contact=True,
        vertical_speed_mps=-0.4,
        height_agl_m=0.2,
        pitch_rad=math.radians(5.0),
        roll_rad=0.0,
        phase="ground",
        dt_s=2.0,
    )
    assert (terminated, truncated, info["success"], info["termination_reason"]) == (True, False, True, "stopped")
    assert reward == pytest.approx(-1.0)
    assert info["touchdown_sink_mps"] == pytest.approx(0.4)

    # No contact: a halt is not a successful touchdown.
    airborne = TouchdownEnv(_quiet())
    _obs, _cmd, _reward, _term, _trunc, info = once(
        airborne, along_to_stop_m=0.0, groundspeed_mps=0.0, ground_contact=False, height_agl_m=3.0, dt_s=2.0
    )
    assert info["termination_reason"] == "stop_outside_tolerance"

    limited = TouchdownEnv(_quiet(MAX_EPISODE_STEPS=1))
    _obs, _cmd, _reward, terminated, truncated, info = once(limited, groundspeed_mps=8.0, dt_s=0.1)
    assert terminated is False and truncated is True and info["termination_reason"] == "time_limit"


def test_bounce_blocks_success():
    env = TouchdownEnv(_quiet())
    action = np.zeros(3, dtype=np.float32)
    env.process_transition(_ground(), action, _ground(ground_contact=True, vertical_speed_mps=-0.3, height_agl_m=0.2))
    env.process_transition(
        _ground(),
        action,
        _ground(ground_contact=True, height_agl_m=0.6, vertical_speed_mps=0.4, groundspeed_mps=2.0),
    )
    assert env.bounced is True
    _obs, _cmd, _reward, _term, _trunc, info = env.process_transition(
        _ground(),
        action,
        _ground(
            ground_contact=True,
            height_agl_m=0.2,
            groundspeed_mps=0.1,
            along_to_stop_m=0.0,
            vertical_speed_mps=0.0,
            dt_s=2.0,
            phase="ground",
        ),
    )
    assert info["termination_reason"] == "stop_outside_tolerance"


class _GroundBackend:
    def __init__(self) -> None:
        self.commands: list[dict] = []

    def reset(self, *, seed=None, options=None):
        return _ground()

    def step(self, command):
        self.commands.append(dict(command))
        return _ground(along_to_stop_m=19.0)

    def close(self) -> None:
        return None


def test_touchdown_gym_maps_once_and_takes_config():
    backend = _GroundBackend()
    env = GymnasiumTouchdownEnv(backend, config=_quiet())
    env.reset()
    calls = {"n": 0}
    original = env.core.map_action

    def _counted(action, current_data=None):
        calls["n"] += 1
        return original(action, current_data)

    env.core.map_action = _counted  # type: ignore[method-assign]
    _obs, _reward, _terminated, _truncated, info = env.step(np.zeros(3, dtype=np.float32))
    assert calls["n"] == 1
    assert info["command"]["throttle"] == pytest.approx(backend.commands[0]["throttle"])


def test_pitch_rate_limit_matches_the_gate_and_the_acceptance_check():
    """A held mid-box command passes the 1% gate. A full-scale step every tick does not."""
    from mission_service.pitch_limits import accepts_pitch_limits

    smooth = TouchdownEnv()
    # The first tick cannot jump from 0 to +15 deg. Later ticks use a dt that
    # covers the remaining box in one step, so only that first tick is limited.
    flags: list[bool] = []
    action = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    for index in range(200):
        dt = 0.05 if index == 0 else 2.0
        command = smooth.map_action(action, _ground(dt_s=dt))
        flags.append(bool(command["pitch_limited"]))
    assert flags[0] is True
    assert accepts_pitch_limits(flags)

    bang = TouchdownEnv()
    jumped: list[bool] = []
    for index in range(20):
        pitch_action = -1.0 if index % 2 == 0 else 1.0
        command = bang.map_action(
            np.array([pitch_action, 0.0, 0.0], dtype=np.float32),
            _ground(dt_s=0.05),
        )
        jumped.append(bool(command["pitch_limited"]))
    assert not accepts_pitch_limits(jumped)
