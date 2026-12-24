"""Geometry helpers: WGS-84 <-> local NED, runway frame and angle utilities.

Conventions (match PX4 and docs/rl_interface.md):

* NED: x = North, y = East, z = Down, metres. Origin = landing touchdown point.
* ENU (ROS REP-103): x = East, y = North, z = Up. Only used for conversions.
* Angles: radians, course/heading measured clockwise from true North, wrapped
  to [-pi, pi).
* Runway frame: ``along`` = metres *before* the touchdown point measured along the
  approach direction (positive while still approaching), ``cross`` = metres to
  the right of the extended centreline (looking along the landing direction),
  ``height`` = metres above the touchdown point.

The local projection is the azimuthal equidistant projection PX4 itself uses
(``MapProjection`` in PX4 ``lib/geo``), so numbers match PX4 to centimetres over
the few kilometres this mission spans.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Mean Earth radius used by PX4's lib/geo (CONSTANTS_RADIUS_OF_EARTH).
EARTH_RADIUS_M = 6371000.0


def wrap_pi(angle_rad: float) -> float:
    """Wrap an angle to [-pi, pi)."""
    return (angle_rad + math.pi) % (2.0 * math.pi) - math.pi


def angle_diff(a_rad: float, b_rad: float) -> float:
    """Signed smallest difference a - b, wrapped to [-pi, pi)."""
    return wrap_pi(a_rad - b_rad)


def global_to_local_ned(lat_deg: float, lon_deg: float, ref_lat_deg: float, ref_lon_deg: float) -> tuple[float, float]:
    """Project lat/lon to (north, east) metres around a reference point.

    Azimuthal equidistant projection, identical to PX4 ``MapProjection::project``.
    """
    lat_rad = math.radians(lat_deg)
    lon_rad = math.radians(lon_deg)
    ref_lat_rad = math.radians(ref_lat_deg)
    ref_lon_rad = math.radians(ref_lon_deg)

    sin_lat, cos_lat = math.sin(lat_rad), math.cos(lat_rad)
    sin_ref, cos_ref = math.sin(ref_lat_rad), math.cos(ref_lat_rad)
    cos_d_lon = math.cos(lon_rad - ref_lon_rad)

    arg = max(-1.0, min(1.0, sin_ref * sin_lat + cos_ref * cos_lat * cos_d_lon))
    c = math.acos(arg)
    k = 1.0 if abs(c) < 1e-12 else c / math.sin(c)

    north = k * (cos_ref * sin_lat - sin_ref * cos_lat * cos_d_lon) * EARTH_RADIUS_M
    east = k * cos_lat * math.sin(lon_rad - ref_lon_rad) * EARTH_RADIUS_M
    return north, east


def local_ned_to_global(north_m: float, east_m: float, ref_lat_deg: float, ref_lon_deg: float) -> tuple[float, float]:
    """Inverse of :func:`global_to_local_ned` (PX4 ``MapProjection::reproject``)."""
    x_rad = north_m / EARTH_RADIUS_M
    y_rad = east_m / EARTH_RADIUS_M
    c = math.hypot(x_rad, y_rad)
    ref_lat_rad = math.radians(ref_lat_deg)
    ref_lon_rad = math.radians(ref_lon_deg)
    if c < 1e-12:
        return ref_lat_deg, ref_lon_deg
    sin_c, cos_c = math.sin(c), math.cos(c)
    sin_ref, cos_ref = math.sin(ref_lat_rad), math.cos(ref_lat_rad)
    lat_rad = math.asin(cos_c * sin_ref + (x_rad * sin_c * cos_ref) / c)
    lon_rad = ref_lon_rad + math.atan2(y_rad * sin_c, c * cos_ref * cos_c - x_rad * sin_ref * sin_c)
    return math.degrees(lat_rad), math.degrees(lon_rad)


def ned_to_enu(north: float, east: float, down: float) -> tuple[float, float, float]:
    """Convert an NED vector to ENU (ROS convention)."""
    return east, north, -down


def enu_to_ned(east: float, north: float, up: float) -> tuple[float, float, float]:
    """Convert an ENU vector to NED (PX4 convention)."""
    return north, east, -up


def quaternion_to_euler(q_wxyz: tuple[float, float, float, float]) -> tuple[float, float, float]:
    """Hamilton quaternion (w, x, y, z), FRD body -> NED, to (roll, pitch, yaw) rad.

    PX4 ``vehicle_attitude.q`` uses exactly this convention.
    """
    w, x, y, z = q_wxyz
    roll = math.atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    sinp = max(-1.0, min(1.0, 2.0 * (w * y - z * x)))
    pitch = math.asin(sinp)
    yaw = math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    return roll, pitch, yaw


@dataclass(frozen=True)
class RunwayCoordinates:
    """Vehicle position expressed in the runway frame (see module docstring)."""

    along_m: float
    cross_m: float
    height_m: float


def ned_to_runway(north_m: float, east_m: float, down_m: float, runway_heading_rad: float) -> RunwayCoordinates:
    """Express a touchdown-relative NED position in the runway frame.

    ``runway_heading_rad`` is the landing direction (the course the aircraft flies
    while landing). A vehicle on the extended centreline 500 m before the touchdown
    point has ``along = +500``.
    """
    c, s = math.cos(runway_heading_rad), math.sin(runway_heading_rad)
    # Unit vector along the landing direction is (c, s) in (N, E).
    forward = north_m * c + east_m * s
    right = -north_m * s + east_m * c
    return RunwayCoordinates(along_m=-forward, cross_m=right, height_m=-down_m)


def home_jump_m(home_lat_deg: float, home_lon_deg: float, lat_deg: float, lon_deg: float) -> float:
    """Horizontal distance from a stored home to a newly published fix."""
    north, east = global_to_local_ned(lat_deg, lon_deg, home_lat_deg, home_lon_deg)
    return math.hypot(north, east)


# Stock in-flight step. PX4 QoS is BEST_EFFORT depth 1, so a late callback
# sees the newest fix. 50 m covers that step at stock speed. A queued
# landing-site sample is about 1743 m from the pad, so it stays rejected.
STOCK_POSE_JUMP_M = 50.0


def pose_continuation_jump_m(model_scale: float | str = 1.0) -> float:
    """Allowed in-flight global-position step at this MODEL_SCALE.

    Geometric similarity scales speed ×√S, so the step scales the same way.
    S=10 is about 158 m, still far below the short landing-site jump.
    """
    try:
        scale = float(model_scale)
    except (TypeError, ValueError):
        scale = 1.0
    if not math.isfinite(scale) or scale <= 0.0:
        scale = 1.0
    return STOCK_POSE_JUMP_M * math.sqrt(scale)


def within_horizontal_m(lat_deg: float, lon_deg: float, ref_lat_deg: float, ref_lon_deg: float, limit_m: float) -> bool:
    """True when ``(lat, lon)`` is within ``limit_m`` of the reference, horizontally.

    Non-finite inputs are outside. Used to require the aircraft and the MAVLink
    home to sit on ``PX4_HOME_*``, not merely near whatever home the new EKF set.
    """
    values = (lat_deg, lon_deg, ref_lat_deg, ref_lon_deg, limit_m)
    if not all(math.isfinite(v) for v in values):
        return False
    return home_jump_m(ref_lat_deg, ref_lon_deg, lat_deg, lon_deg) <= limit_m


def runway_point_to_ned(along_m: float, cross_m: float, runway_heading_rad: float) -> tuple[float, float]:
    """Inverse of :func:`ned_to_runway` for the horizontal part."""
    c, s = math.cos(runway_heading_rad), math.sin(runway_heading_rad)
    forward = -along_m
    north = forward * c - cross_m * s
    east = forward * s + cross_m * c
    return north, east
