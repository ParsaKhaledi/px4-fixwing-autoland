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

import math
from dataclasses import dataclass

from . import geo
from .config import LandingTargetCfg, MissionConfig, ShortCfg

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


# Fixed-wing Navigator ignores a mission item's acceptance radius (param2).
# mission_block.cpp applies it only for rotary wing. The radius that matters
# is NAV_ACC_RAD, widened by the NPFG switch distance when that topic is fresh.

# Short profile flies east (heading 90, Gazebo +X). North offset is 0.
SHORT_HEADING_RAD = math.pi / 2


def short_glide_m(alt_agl_m: float, glide_slope_deg: float) -> float:
    """Ground distance of a ``glide_slope_deg`` final from ``alt_agl_m``."""
    return alt_agl_m / math.tan(math.radians(glide_slope_deg))


def short_touchdown_east_m(short: ShortCfg, glide_slope_deg: float) -> float:
    """Metres east of home of the short touchdown."""
    return short.wp1_east_m + short.wp_separation_m + short_glide_m(short.alt_agl_m, glide_slope_deg)


def short_point(home_lat_deg: float, home_lon_deg: float, east_m: float) -> tuple[float, float]:
    """Lat/lon of a point ``east_m`` east of home, on the centreline."""
    return geo.local_ned_to_global(0.0, east_m, home_lat_deg, home_lon_deg)


def touchdown_latlon(cfg: MissionConfig, home_lat_deg: float, home_lon_deg: float) -> tuple[float, float]:
    """Active touchdown. Short is a home offset; demo and RL use ``landing_target``."""
    if cfg.profile == "short" and math.isfinite(home_lat_deg) and math.isfinite(home_lon_deg):
        east = short_touchdown_east_m(cfg.short, cfg.landing_target.glide_slope_deg)
        return short_point(home_lat_deg, home_lon_deg, east)
    return cfg.landing_target.lat_deg, cfg.landing_target.lon_deg


def build_short_mission(
    short: ShortCfg,
    glide_slope_deg: float,
    home_lat_deg: float,
    home_lon_deg: float,
    home_alt_amsl_m: float,
) -> list[MissionItem]:
    """Five items: WP1, WP2, land-start, landing-start waypoint, NAV_LAND.

    WP1 and WP2 are level at ``short.alt_agl_m``. The landing-start waypoint
    is the same point as WP2, so a failsafe RTL (RTL_TYPE=1) continues forward
    instead of turning back to a gate behind the aircraft. The nominal short
    path does not send RTL; it leaves PX4 in this mission until touchdown.
    """
    alt = short.alt_agl_m
    wp1_east = short.wp1_east_m
    wp2_east = short.wp1_east_m + short.wp_separation_m
    td_east = short_touchdown_east_m(short, glide_slope_deg)

    def _at(seq: int, east_m: float, alt_agl_m: float, command: int, frame: int = MAV_FRAME_GLOBAL_INT) -> MissionItem:
        lat, lon = short_point(home_lat_deg, home_lon_deg, east_m)
        return MissionItem(seq, command, lat, lon, home_alt_amsl_m + alt_agl_m, frame=frame)

    wp2 = _at(1, wp2_east, alt, MAV_CMD_NAV_WAYPOINT)
    return [
        _at(0, wp1_east, alt, MAV_CMD_NAV_WAYPOINT),
        wp2,
        MissionItem(
            2,
            MAV_CMD_DO_LAND_START,
            wp2.lat_deg,
            wp2.lon_deg,
            wp2.alt_amsl_m,
            param4=0.0,
            frame=MAV_FRAME_MISSION,
        ),
        MissionItem(3, MAV_CMD_NAV_WAYPOINT, wp2.lat_deg, wp2.lon_deg, wp2.alt_amsl_m),
        _at(4, td_east, 0.0, MAV_CMD_NAV_LAND),
    ]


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

    def _wp(seq: int, dist_m: float, alt_agl_m: float) -> MissionItem:
        n, e = geo.runway_point_to_ned(dist_m, 0.0, lt.runway_heading_rad)
        lat, lon = geo.local_ned_to_global(n, e, lt.lat_deg, lt.lon_deg)
        # param2 left at 0: fixed-wing does not read it.
        return MissionItem(seq, MAV_CMD_NAV_WAYPOINT, lat, lon, touchdown_alt_amsl_m + alt_agl_m)

    pattern = build_landing_pattern(lt, touchdown_alt_amsl_m)
    items = [
        _wp(0, wp1_dist_m, wp1_alt_m),
        _wp(1, wp2_dist_m, wp2_alt_m),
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
        # param2 (acceptance) is unused for fixed-wing. param4 (yaw) is unused too.
        MissionItem(1, MAV_CMD_NAV_WAYPOINT, gate_lat, gate_lon, gate_alt),
        # NAV_LAND param1 = abort altitude (0 = default), param4 = yaw (NaN = unchanged).
        MissionItem(2, MAV_CMD_NAV_LAND, lt.lat_deg, lt.lon_deg, touchdown_alt_amsl_m),
    ]
