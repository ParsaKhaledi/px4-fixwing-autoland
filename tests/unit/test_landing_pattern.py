"""Mission landing pattern geometry (uploaded to PX4 at startup)."""

import pytest

from mission_service import geo
from mission_service.landing_pattern import (
    MAV_CMD_DO_LAND_START,
    MAV_CMD_NAV_LAND,
    MAV_CMD_NAV_WAYPOINT,
    build_landing_pattern,
)

pytestmark = pytest.mark.unit


def test_pattern_geometry(cfg):
    lt = cfg.landing_target
    items = build_landing_pattern(lt, 488.0)
    assert [i.command for i in items] == [MAV_CMD_DO_LAND_START, MAV_CMD_NAV_WAYPOINT, MAV_CMD_NAV_LAND]
    assert [i.seq for i in items] == [0, 1, 2]
    n, e = geo.global_to_local_ned(items[1].lat_deg, items[1].lon_deg, lt.lat_deg, lt.lon_deg)
    rc = geo.ned_to_runway(n, e, 0.0, lt.runway_heading_rad)
    assert rc.along_m == pytest.approx(lt.approach_gate_distance_m, abs=0.05)
    assert rc.cross_m == pytest.approx(0.0, abs=0.05)
    assert items[1].alt_amsl_m == pytest.approx(488.0 + lt.gate_height_m)
    assert (items[2].lat_deg, items[2].lon_deg, items[2].alt_amsl_m) == (lt.lat_deg, lt.lon_deg, 488.0)
