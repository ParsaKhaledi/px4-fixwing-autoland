"""Mission landing pattern geometry (uploaded to PX4 at startup)."""

import math

import pytest

from mission_service import geo
from mission_service.landing_pattern import (
    MAV_CMD_DO_LAND_START,
    MAV_CMD_NAV_LAND,
    MAV_CMD_NAV_WAYPOINT,
    MAV_FRAME_GLOBAL_INT,
    MAV_FRAME_MISSION,
    build_landing_pattern,
    build_px4_land_mission,
    build_short_mission,
)

pytestmark = pytest.mark.unit


def test_pattern_geometry(cfg):
    lt = cfg.landing_target
    items = build_landing_pattern(lt, 488.0)
    assert [i.command for i in items] == [MAV_CMD_DO_LAND_START, MAV_CMD_NAV_WAYPOINT, MAV_CMD_NAV_LAND]
    assert [i.seq for i in items] == [0, 1, 2]
    # PX4 accepts DO_LAND_START only in MAV_FRAME_MISSION. A GLOBAL_INT item
    # is rejected with MAV_MISSION_UNSUPPORTED (result 3).
    assert items[0].frame == MAV_FRAME_MISSION
    assert items[1].frame == items[2].frame == MAV_FRAME_GLOBAL_INT
    n, e = geo.global_to_local_ned(items[1].lat_deg, items[1].lon_deg, lt.lat_deg, lt.lon_deg)
    rc = geo.ned_to_runway(n, e, 0.0, lt.runway_heading_rad)
    assert rc.along_m == pytest.approx(lt.approach_gate_distance_m, abs=0.05)
    assert rc.cross_m == pytest.approx(0.0, abs=0.05)
    assert items[1].alt_amsl_m == pytest.approx(488.0 + lt.gate_height_m)
    assert (items[2].lat_deg, items[2].lon_deg, items[2].alt_amsl_m) == (lt.lat_deg, lt.lon_deg, 488.0)


def test_px4_land_waypoints_then_nav_land(cfg):
    lt = cfg.landing_target
    pl = cfg.demo
    items = build_px4_land_mission(lt, 0.0, pl.wp1_alt_agl_m, pl.wp1_distance_m, pl.wp2_alt_agl_m, pl.wp2_distance_m)
    assert [i.command for i in items] == [
        MAV_CMD_NAV_WAYPOINT,
        MAV_CMD_NAV_WAYPOINT,
        MAV_CMD_DO_LAND_START,
        MAV_CMD_NAV_WAYPOINT,
        MAV_CMD_NAV_LAND,
    ]
    assert items[2].frame == MAV_FRAME_MISSION
    assert [i.seq for i in items] == [0, 1, 2, 3, 4]
    # Fixed-wing ignores param2. Leaving it at 0 avoids implying a radius.
    assert items[0].param2 == items[1].param2 == items[3].param2 == 0.0

    def along_alt(item):
        n, e = geo.global_to_local_ned(item.lat_deg, item.lon_deg, lt.lat_deg, lt.lon_deg)
        rc = geo.ned_to_runway(n, e, 0.0, lt.runway_heading_rad)
        return rc.along_m, rc.cross_m, item.alt_amsl_m

    a1, c1, h1 = along_alt(items[0])
    a2, c2, h2 = along_alt(items[1])
    a3, c3, h3 = along_alt(items[3])
    assert (a1, c1, h1) == pytest.approx((pl.wp1_distance_m, 0.0, pl.wp1_alt_agl_m), abs=0.05)
    assert (a2, c2, h2) == pytest.approx((pl.wp2_distance_m, 0.0, pl.wp2_alt_agl_m), abs=0.05)
    # The landing gate is the standard RTL pattern, not a copy of waypoint 2.
    assert a3 == pytest.approx(lt.approach_gate_distance_m, abs=0.05)
    assert c3 == pytest.approx(0.0, abs=0.05)
    assert h3 == pytest.approx(lt.gate_height_m, abs=0.05)
    assert (items[4].lat_deg, items[4].lon_deg, items[4].alt_amsl_m) == (lt.lat_deg, lt.lon_deg, 0.0)
    assert pl.wp1_distance_m > pl.wp2_distance_m
    assert cfg.profile == "short"


def test_build_short_mission_five_items(cfg):
    home = (47.397742, 8.545594, 0.0)
    glide = cfg.landing_target.glide_slope_deg
    items = build_short_mission(cfg.short, glide, home[0], home[1], home[2])
    assert [i.command for i in items] == [
        MAV_CMD_NAV_WAYPOINT,
        MAV_CMD_NAV_WAYPOINT,
        MAV_CMD_DO_LAND_START,
        MAV_CMD_NAV_WAYPOINT,
        MAV_CMD_NAV_LAND,
    ]
    assert items[2].frame == MAV_FRAME_MISSION
    assert (items[3].lat_deg, items[3].lon_deg, items[3].alt_amsl_m) == (
        items[1].lat_deg,
        items[1].lon_deg,
        items[1].alt_amsl_m,
    )

    def ne(item):
        return geo.global_to_local_ned(item.lat_deg, item.lon_deg, home[0], home[1])

    n1, e1 = ne(items[0])
    n2, e2 = ne(items[1])
    n4, e4 = ne(items[4])
    assert math.hypot(n2 - n1, e2 - e1) == pytest.approx(cfg.short.wp_separation_m, abs=1.0)
    glide_m = cfg.short.alt_agl_m / math.tan(math.radians(glide))
    assert math.hypot(n4 - n2, e4 - e2) == pytest.approx(glide_m, abs=1.0)
    assert e4 > e2
