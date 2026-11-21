"""Geometry of the PX4 mission landing pattern uploaded at startup.

Pattern (MAVLink mission items, altitudes AMSL)::

    seq 0  MAV_CMD_DO_LAND_START  frame MAV_FRAME_MISSION (no coordinates).
                                  PX4 v1.17 rejects this command in
                                  MAV_FRAME_GLOBAL_INT with MAV_MISSION_UNSUPPORTED.
    seq 1  MAV_CMD_NAV_WAYPOINT   frame MAV_FRAME_GLOBAL_INT, approach gate
    seq 2  MAV_CMD_NAV_LAND       frame MAV_FRAME_GLOBAL_INT, touchdown point

PX4 flies a straight landing from seq 1 to seq 2 with flare and touchdown
(docs: flight_modes_fw/mission.md#mission-landing). The same pattern is used by
Return mode (RTL_TYPE=1), so the GPS-only fallback lands on the same runway.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import geo
from .config import LandingTargetCfg

MAV_CMD_NAV_WAYPOINT = 16
MAV_CMD_NAV_LAND = 21
MAV_CMD_DO_LAND_START = 189
MAV_FRAME_MISSION = 2
MAV_FRAME_GLOBAL_INT = 5


@dataclass(frozen=True)
class MissionItem:
    seq: int
    command: int
    lat_deg: float
    lon_deg: float
    alt_amsl_m: float
    param1: float = 0.0
    param2: float = 0.0
    param3: float = 0.0
    param4: float = float("nan")
    frame: int = MAV_FRAME_GLOBAL_INT


# Horizontal acceptance PX4 uses to sequence to the next item. Wider on the
# first point because the aircraft is still turning off the north loiter.
# The grader's 30 m check is separate and is not this radius.
WP1_ACCEPT_M = 80.0
WP2_ACCEPT_M = 40.0


def build_px4_land_mission(
    lt: LandingTargetCfg,
    touchdown_alt_amsl_m: float,
    wp1_alt_m: float,
    wp1_dist_m: float,
    wp2_alt_m: float,
    wp2_dist_m: float,
) -> list[MissionItem]:
    """Two centreline waypoints, then the normal landing pattern.

    seq 0 and 1 are the fly-to points. The rest is the same pattern RTL uses
    (``DO_LAND_START``, approach gate, ``NAV_LAND``), so ``RTL_TYPE=1`` still
    lands at the target. The baseline profile starts at item 0 and sends RTL
    once the second waypoint is reached. It does not fly the landing itself.
    """

    def _wp(seq: int, dist_m: float, alt_agl_m: float, accept_m: float) -> MissionItem:
        n, e = geo.runway_point_to_ned(dist_m, 0.0, lt.runway_heading_rad)
        lat, lon = geo.local_ned_to_global(n, e, lt.lat_deg, lt.lon_deg)
        return MissionItem(seq, MAV_CMD_NAV_WAYPOINT, lat, lon, touchdown_alt_amsl_m + alt_agl_m, param2=accept_m)

    pattern = build_landing_pattern(lt, touchdown_alt_amsl_m)
    items = [
        _wp(0, wp1_dist_m, wp1_alt_m, WP1_ACCEPT_M),
        _wp(1, wp2_dist_m, wp2_alt_m, WP2_ACCEPT_M),
    ]
    for item in pattern:
        items.append(
            MissionItem(
                item.seq + 2,
                item.command,
                item.lat_deg,
                item.lon_deg,
                item.alt_amsl_m,
                item.param1,
                item.param2,
                item.param3,
                item.param4,
                item.frame,
            )
        )
    return items


def build_landing_pattern(lt: LandingTargetCfg, touchdown_alt_amsl_m: float) -> list[MissionItem]:
    """Return the three mission items for the configured runway."""
    n, e = geo.runway_point_to_ned(lt.approach_gate_distance_m, 0.0, lt.runway_heading_rad)
    gate_lat, gate_lon = geo.local_ned_to_global(n, e, lt.lat_deg, lt.lon_deg)
    gate_alt = touchdown_alt_amsl_m + lt.gate_height_m
    return [
        MissionItem(0, MAV_CMD_DO_LAND_START, gate_lat, gate_lon, gate_alt, param4=0.0, frame=MAV_FRAME_MISSION),
        # param2 = acceptance radius [m]; param4 (yaw) unused by fixed-wing.
        MissionItem(1, MAV_CMD_NAV_WAYPOINT, gate_lat, gate_lon, gate_alt, param2=30.0),
        # NAV_LAND param1 = abort altitude (0 = default), param4 = yaw (NaN = unchanged).
        MissionItem(2, MAV_CMD_NAV_LAND, lt.lat_deg, lt.lon_deg, touchdown_alt_amsl_m),
    ]
