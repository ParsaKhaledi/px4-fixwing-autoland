"""Coordinate and unit conversions (NED/ENU, lat-lon <-> local, runway frame)."""

import math

import pytest

from mission_service import geo

pytestmark = pytest.mark.unit
REF = (47.397742, 8.545594)


def test_projection_roundtrip_is_centimetre_accurate():
    for n, e in [(0, 0), (500, 0), (0, -1200), (-800, 950), (2500, 2500)]:
        lat, lon = geo.local_ned_to_global(n, e, *REF)
        n2, e2 = geo.global_to_local_ned(lat, lon, *REF)
        assert n2 == pytest.approx(n, abs=0.01)
        assert e2 == pytest.approx(e, abs=0.01)


def test_one_degree_latitude_is_about_111_km():
    n, e = geo.global_to_local_ned(REF[0] + 1.0, REF[1], *REF)
    assert n == pytest.approx(111_195, rel=1e-3)
    assert e == pytest.approx(0.0, abs=1e-6)


def test_east_offset_direction():
    _, e = geo.global_to_local_ned(REF[0], REF[1] + 0.001, *REF)
    assert e > 0


def test_ned_enu_roundtrip_and_axes():
    assert geo.ned_to_enu(1.0, 2.0, 3.0) == (2.0, 1.0, -3.0)
    assert geo.enu_to_ned(*geo.ned_to_enu(1.0, 2.0, 3.0)) == (1.0, 2.0, 3.0)


@pytest.mark.parametrize(
    "angle,expected",
    [(0.0, 0.0), (math.pi, -math.pi), (3 * math.pi, -math.pi), (-math.pi / 2, -math.pi / 2), (2 * math.pi + 0.1, 0.1)],
)
def test_wrap_pi(angle, expected):
    assert geo.wrap_pi(angle) == pytest.approx(expected)


def test_angle_diff_wraps_shortest_way():
    assert geo.angle_diff(math.radians(350), math.radians(10)) == pytest.approx(math.radians(-20))


def test_quaternion_to_euler_yaw_only():
    yaw = math.radians(90)
    q = (math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2))
    roll, pitch, y = geo.quaternion_to_euler(q)
    assert (roll, pitch) == pytest.approx((0.0, 0.0), abs=1e-9)
    assert y == pytest.approx(yaw)


def test_quaternion_gimbal_clamp_does_not_raise():
    s = math.sqrt(0.5)
    _, pitch, _ = geo.quaternion_to_euler((s, 0.0, s + 1e-9, 0.0))
    assert pitch == pytest.approx(math.pi / 2, abs=1e-4)


def test_runway_frame_landing_east():
    heading = math.radians(90)  # landing towards East
    rc = geo.ned_to_runway(0.0, -400.0, -35.0, heading)  # 400 m west, 35 m up
    assert rc.along_m == pytest.approx(400.0)
    assert rc.cross_m == pytest.approx(0.0, abs=1e-9)
    assert rc.height_m == pytest.approx(35.0)
    right = geo.ned_to_runway(-20.0, -400.0, 0.0, heading)  # south of centreline = right when flying East
    assert right.cross_m == pytest.approx(20.0)


def test_pose_continuation_jump_scales_with_sqrt_speed():
    assert geo.pose_continuation_jump_m(1.0) == pytest.approx(50.0)
    assert geo.pose_continuation_jump_m(10.0) == pytest.approx(50.0 * math.sqrt(10.0))
    # Still rejects the short landing site (~1743 m) at the span cap.
    assert geo.pose_continuation_jump_m(10.0) < 1743.0
    assert geo.pose_continuation_jump_m("nope") == pytest.approx(50.0)
    assert geo.pose_continuation_jump_m(0.0) == pytest.approx(50.0)


def test_home_jump_rejects_a_landing_site_fix():
    # The short touchdown is about 1743 m east of the Zurich spawn.
    lat, lon = geo.local_ned_to_global(0.0, 1743.0, *REF)
    assert geo.home_jump_m(REF[0], REF[1], lat, lon) == pytest.approx(1743.0, abs=1.0)
    assert geo.home_jump_m(REF[0], REF[1], REF[0], REF[1]) == pytest.approx(0.0, abs=0.01)
    assert geo.within_horizontal_m(lat, lon, *REF, 5.0) is False
    assert geo.within_horizontal_m(*REF, *REF, 5.0) is True
    near_lat, near_lon = geo.local_ned_to_global(3.0, 0.0, *REF)
    assert geo.within_horizontal_m(near_lat, near_lon, *REF, 5.0) is True
    assert geo.within_horizontal_m(float("nan"), REF[1], *REF, 5.0) is False


def test_runway_point_roundtrip():
    h = math.radians(237)
    n, e = geo.runway_point_to_ned(400.0, -12.0, h)
    rc = geo.ned_to_runway(n, e, 0.0, h)
    assert (rc.along_m, rc.cross_m) == pytest.approx((400.0, -12.0))
