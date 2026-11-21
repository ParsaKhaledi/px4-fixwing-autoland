"""Geometry of the PX4 mission landing pattern uploaded at startup.

Pattern (MAVLink mission items, frame MAV_FRAME_GLOBAL_INT, altitudes AMSL)::

    seq 0  MAV_CMD_DO_LAND_START  at the approach gate (marker for RTL/DO_LAND_START)
    seq 1  MAV_CMD_NAV_WAYPOINT   approach gate: on the extended centreline,
                                  approach_gate_distance_m before touchdown, at the
                                  glide-slope height
    seq 2  MAV_CMD_NAV_LAND       touchdown point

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


def build_landing_pattern(lt: LandingTargetCfg, touchdown_alt_amsl_m: float) -> list[MissionItem]:
    """Return the three mission items for the configured runway."""
    n, e = geo.runway_point_to_ned(lt.approach_gate_distance_m, 0.0, lt.runway_heading_rad)
    gate_lat, gate_lon = geo.local_ned_to_global(n, e, lt.lat_deg, lt.lon_deg)
    gate_alt = touchdown_alt_amsl_m + lt.gate_height_m
    return [
        MissionItem(0, MAV_CMD_DO_LAND_START, gate_lat, gate_lon, gate_alt, param4=0.0),
        # param2 = acceptance radius [m]; param4 (yaw) unused by fixed-wing.
        MissionItem(1, MAV_CMD_NAV_WAYPOINT, gate_lat, gate_lon, gate_alt, param2=30.0),
        # NAV_LAND param1 = abort altitude (0 = default), param4 = yaw (NaN = unchanged).
        MissionItem(2, MAV_CMD_NAV_LAND, lt.lat_deg, lt.lon_deg, touchdown_alt_amsl_m),
    ]
