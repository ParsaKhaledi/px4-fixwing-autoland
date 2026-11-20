"""Observation payload: frames, units, NaN handling."""

import math
from dataclasses import replace

import pytest

from mission_service import geo
from mission_service.model import MissionState, VehicleSnapshot
from mission_service.observation import build_observation

pytestmark = pytest.mark.unit


def snap_at(cfg, along, cross, height, **kw):
    lt = cfg.landing_target
    n, e = geo.runway_point_to_ned(along, cross, lt.runway_heading_rad)
    lat, lon = geo.local_ned_to_global(n, e, lt.lat_deg, lt.lon_deg)
    s = VehicleSnapshot(
        now_s=1.0,
        link_ok=True,
        px4_timestamp_us=123,
        xy_valid=True,
        z_valid=True,
        v_xy_valid=True,
        xy_global=True,
        lat_deg=lat,
        lon_deg=lon,
        alt_amsl_m=488.0 + height,
        vel_ned_mps=(0.0, 15.0, 0.0),
        q_wxyz=(1.0, 0.0, 0.0, 0.0),
        eph_m=0.7,
        epv_m=1.1,
        airspeed_eas_mps=15.5,
        wind_ne_mps=(1.0, -2.0),
    )
    return replace(s, **kw)


def test_observation_runway_frame(cfg):
    o = build_observation(7, snap_at(cfg, 400.0, -10.0, 35.0), cfg, 488.0, MissionState.RL_GUIDED_APPROACH, True, "s1")
    assert o.seq == 7 and o.px4_timestamp_us == 123 and o.session_id == "s1"
    assert o.runway_along_m == pytest.approx(400.0, abs=0.05)
    assert o.runway_cross_m == pytest.approx(-10.0, abs=0.05)
    assert o.height_above_touchdown_m == pytest.approx(35.0)
    assert o.position_ned_m[2] == pytest.approx(-35.0)
    assert o.distance_to_touchdown_m == pytest.approx(math.hypot(400, 10), abs=0.1)
    assert o.course_rad == pytest.approx(math.radians(90))
    assert o.groundspeed_mps == pytest.approx(15.0)
    assert o.runway_heading_rad == pytest.approx(math.radians(90))
    assert o.gate_height_m == pytest.approx(cfg.landing_target.gate_height_m)
    assert o.mission_state == int(MissionState.RL_GUIDED_APPROACH) and o.rl_in_control
    assert o.wind_ne_mps == (1.0, -2.0) and o.position_valid


def test_invalid_position_gives_nan(cfg):
    o = build_observation(
        1, snap_at(cfg, 400.0, 0.0, 35.0, xy_valid=False), cfg, 488.0, MissionState.LOITER_WAIT_RL, False, ""
    )
    assert all(math.isnan(v) for v in o.position_ned_m)
    assert math.isnan(o.runway_along_m) and not o.position_valid


def test_unknown_touchdown_alt_gives_nan(cfg):
    o = build_observation(1, snap_at(cfg, 400.0, 0.0, 35.0), cfg, float("nan"), MissionState.IDLE, False, "")
    assert math.isnan(o.height_above_touchdown_m)
