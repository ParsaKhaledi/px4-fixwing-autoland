"""RL command validation: every reject reason, clamping and conversions."""

import math

import pytest

from mission_service.model import RlCommandIn
from mission_service.rl_gate import GateState, check_command

pytestmark = pytest.mark.unit
NAN = float("nan")
TD_ALT = 488.0


def cmd(seq=1, stamp=100.0, session="s1", **kw):
    base = dict(course_rad=0.5, altitude_m=60.0, equivalent_airspeed_mps=15.0)
    base.update(kw)
    return RlCommandIn(stamp_s=stamp, receive_s=stamp, seq=seq, obs_seq=seq, session_id=session, **base)


@pytest.fixture
def gate():
    g = GateState()
    g.reset("s1")
    return g


def run(c, gate, cfg, now=100.0, in_control=True, allow_below=False):
    return check_command(
        c,
        now_s=now,
        in_control=in_control,
        gate=gate,
        cfg=cfg.rl_interface,
        touchdown_alt_amsl_m=TD_ALT,
        allow_below_floor=allow_below,
    )


def test_valid_command_converts_altitude_to_amsl(gate, cfg):
    r = run(cmd(), gate, cfg)
    assert r.accepted and r.reason == "OK"
    assert r.setpoint.altitude_amsl_m == pytest.approx(TD_ALT + 60.0)
    assert r.setpoint.course_rad == 0.5
    assert math.isnan(r.setpoint.height_rate_mps)
    assert gate.accepted == 1 and gate.last_seq == 1


@pytest.mark.parametrize(
    "c,kwargs,reason",
    [
        (dict(), dict(in_control=False), "NOT_IN_CONTROL"),
        (dict(session="other"), {}, "WRONG_SESSION"),
        (dict(stamp=NAN), {}, "NON_FINITE_TIME"),
        (dict(stamp=0.0), {}, "NON_FINITE_TIME"),
        (dict(stamp=99.0), {}, "STALE"),
        (dict(stamp=100.5), {}, "FUTURE_STAMP"),
        (dict(course_rad=4.0), {}, "BAD_RANGE"),
        (dict(course_rad=math.inf), {}, "BAD_RANGE"),
        (dict(equivalent_airspeed_mps=-1.0), {}, "BAD_RANGE"),
        (dict(altitude_m=1e7), {}, "BAD_RANGE"),
        (dict(height_rate_mps=-80.0, altitude_m=NAN), {}, "BAD_RANGE"),
        (dict(course_rad=NAN), {}, "NO_LATERAL"),
        (dict(altitude_m=NAN), {}, "NO_LONGITUDINAL"),
    ],
)
def test_reject_reasons(gate, cfg, c, kwargs, reason):
    r = run(cmd(**c), gate, cfg, **kwargs)
    assert not r.accepted
    assert r.reason == reason
    assert gate.reasons[reason] == 1
    assert gate.accepted == 0


def test_out_of_order_and_duplicate(gate, cfg):
    assert run(cmd(seq=5), gate, cfg).accepted
    assert run(cmd(seq=5), gate, cfg).reason == "OUT_OF_ORDER"
    assert run(cmd(seq=4), gate, cfg).reason == "OUT_OF_ORDER"
    assert run(cmd(seq=6), gate, cfg).accepted


def test_small_negative_age_within_skew_is_ok(gate, cfg):
    assert run(cmd(stamp=100.03), gate, cfg).accepted


def test_clamping(gate, cfg):
    lim = cfg.rl_interface.limits
    r = run(cmd(altitude_m=500.0, equivalent_airspeed_mps=40.0, lateral_accel_mps2=-20.0), gate, cfg)
    assert r.accepted and r.reason == "OK_CLAMPED"
    assert set(r.clamped) == {"altitude_m", "equivalent_airspeed_mps", "lateral_accel_mps2"}
    assert r.setpoint.altitude_amsl_m == pytest.approx(TD_ALT + lim.alt_max_m)
    assert r.setpoint.equivalent_airspeed_mps == lim.eas_max_mps
    assert r.setpoint.lateral_accel_mps2 == -lim.lateral_accel_max_mps2


def test_altitude_floor_and_rl_full_bypass(gate, cfg):
    low = run(cmd(seq=1, altitude_m=2.0), gate, cfg)
    assert low.setpoint.altitude_amsl_m == pytest.approx(TD_ALT + cfg.rl_interface.limits.alt_min_m)
    free = run(cmd(seq=2, altitude_m=2.0), gate, cfg, allow_below=True)
    assert free.setpoint.altitude_amsl_m == pytest.approx(TD_ALT + 2.0)


def test_height_rate_takes_precedence_and_is_clamped(gate, cfg):
    r = run(cmd(height_rate_mps=-10.0, altitude_m=60.0), gate, cfg)
    assert r.accepted
    assert math.isnan(r.setpoint.altitude_amsl_m)
    assert r.setpoint.height_rate_mps == cfg.rl_interface.limits.height_rate_min_mps


def test_lateral_accel_only_is_enough(gate, cfg):
    r = run(cmd(course_rad=NAN, lateral_accel_mps2=2.0), gate, cfg)
    assert r.accepted and math.isnan(r.setpoint.course_rad)


def test_eas_nan_means_px4_default(gate, cfg):
    r = run(cmd(equivalent_airspeed_mps=NAN), gate, cfg)
    assert r.accepted and math.isnan(r.setpoint.equivalent_airspeed_mps)


def test_reset_clears_counters(gate, cfg):
    run(cmd(session="x"), gate, cfg)
    gate.reset("s2")
    assert gate.rejected == 0 and gate.reasons == {} and gate.last_seq == -1
    assert gate.last_pitch_rad is None


def test_pitch_is_boxed_and_rate_limited(gate, cfg):
    # 40 deg is outside the global +30 deg box, and the first step is only 10 deg/s * 0.05 s.
    first = run(cmd(pitch_rad=math.radians(40.0)), gate, cfg)
    assert first.accepted and "pitch_rad" in first.clamped
    assert first.setpoint is not None
    assert first.setpoint.pitch_rad == pytest.approx(math.radians(0.5))
    # Same stamp again cannot take another step.
    held = run(cmd(seq=2, pitch_rad=math.radians(40.0)), gate, cfg)
    assert held.setpoint is not None
    assert held.setpoint.pitch_rad == pytest.approx(math.radians(0.5))
    # FINAL's ceiling is +15 deg. A fresh session still rate-limits from 0.
    gate.reset("s1")
    final = check_command(
        cmd(pitch_rad=math.radians(20.0)),
        now_s=100.0,
        in_control=True,
        gate=gate,
        cfg=cfg.rl_interface,
        touchdown_alt_amsl_m=TD_ALT,
        phase="FINAL",
    )
    assert final.setpoint is not None
    assert final.setpoint.pitch_rad == pytest.approx(math.radians(0.5))
    # FLARE floor is +2.5 deg, still reached only at the step limit.
    gate.reset("s1")
    flare = check_command(
        cmd(pitch_rad=math.radians(0.0)),
        now_s=100.0,
        in_control=True,
        gate=gate,
        cfg=cfg.rl_interface,
        touchdown_alt_amsl_m=TD_ALT,
        phase="FLARE",
    )
    assert flare.setpoint is not None
    assert flare.setpoint.pitch_rad == pytest.approx(math.radians(0.5))
    # NaN pitch is the TECS path and is not a clamp.
    gate.reset("s1")
    absent = run(cmd(), gate, cfg)
    assert "pitch_rad" not in absent.clamped
    assert absent.setpoint is not None
    assert math.isnan(absent.setpoint.pitch_rad)


# ---- throttle (rl_land) -------------------------------------------------------


def test_throttle_forwarded_only_with_pitch_and_clamped(gate, cfg):
    # With a finite pitch the throttle is the direct pair and is clamped to throttle_max.
    r = run(cmd(pitch_rad=math.radians(3.0), throttle=0.9), gate, cfg)
    assert r.accepted and r.setpoint is not None
    assert r.setpoint.throttle == pytest.approx(cfg.rl_interface.limits.throttle_max)
    assert "throttle" in r.clamped


def test_throttle_without_pitch_is_ignored(gate, cfg):
    # A TECS client that leaves the ROS default 0.0 in the field must not cut the engine.
    r = run(cmd(throttle=0.0), gate, cfg)
    assert r.accepted and r.setpoint is not None
    assert math.isnan(r.setpoint.throttle) and "throttle" not in r.clamped


@pytest.mark.parametrize("bad", [-0.1, 1.5, math.inf])
def test_throttle_out_of_range_rejected(gate, cfg, bad):
    r = run(cmd(pitch_rad=0.0, throttle=bad), gate, cfg)
    assert not r.accepted and r.reason == "BAD_RANGE"
