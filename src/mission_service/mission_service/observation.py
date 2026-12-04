"""Build the /rl_landing/observation payload from a :class:`VehicleSnapshot`.

Kept ROS-free so the exact numbers the RL receives are unit-tested. The node
copies the returned :class:`Observation` field by field into
``rl_landing_interfaces/msg/RlObservation``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import geo
from .config import MissionConfig
from .landing_pattern import touchdown_latlon
from .model import NAN, MissionState, VehicleSnapshot


@dataclass(frozen=True)
class Observation:
    """All observation fields (units and frames: docs/rl_interface.md)."""

    seq: int
    px4_timestamp_us: int
    mission_state: int
    rl_in_control: bool
    session_id: str
    position_ned_m: tuple[float, float, float]
    velocity_ned_mps: tuple[float, float, float]
    runway_along_m: float
    runway_cross_m: float
    height_above_touchdown_m: float
    distance_to_touchdown_m: float
    q_wxyz: tuple[float, float, float, float]
    roll_rad: float
    pitch_rad: float
    yaw_rad: float
    angular_velocity_frd_rps: tuple[float, float, float]
    course_rad: float
    groundspeed_mps: float
    airspeed_eas_mps: float
    airspeed_tas_mps: float
    wind_ne_mps: tuple[float, float]
    runway_heading_rad: float
    gate_along_m: float
    gate_height_m: float
    eph_m: float
    epv_m: float
    position_valid: bool


def build_observation(
    seq: int,
    snap: VehicleSnapshot,
    cfg: MissionConfig,
    touchdown_alt_amsl_m: float,
    state: MissionState,
    rl_in_control: bool,
    session_id: str,
) -> Observation:
    """Return the observation for the current tick (NaN where data is invalid)."""
    lt = cfg.landing_target
    td_lat, td_lon = touchdown_latlon(cfg, snap.home_lat_deg, snap.home_lon_deg)
    if snap.position_ok and math.isfinite(snap.lat_deg) and math.isfinite(touchdown_alt_amsl_m):
        n, e = geo.global_to_local_ned(snap.lat_deg, snap.lon_deg, td_lat, td_lon)
        d = -(snap.alt_amsl_m - touchdown_alt_amsl_m)
    else:
        n = e = d = NAN
    rc = geo.ned_to_runway(n, e, d, lt.runway_heading_rad)
    roll, pitch, yaw = geo.quaternion_to_euler(snap.q_wxyz)
    return Observation(
        seq=seq,
        px4_timestamp_us=snap.px4_timestamp_us,
        mission_state=int(state),
        rl_in_control=rl_in_control,
        session_id=session_id,
        position_ned_m=(n, e, d),
        velocity_ned_mps=snap.vel_ned_mps,
        runway_along_m=rc.along_m,
        runway_cross_m=rc.cross_m,
        height_above_touchdown_m=rc.height_m,
        distance_to_touchdown_m=math.hypot(n, e),
        q_wxyz=snap.q_wxyz,
        roll_rad=roll,
        pitch_rad=pitch,
        yaw_rad=yaw,
        angular_velocity_frd_rps=snap.angular_velocity_frd,
        course_rad=snap.course_rad,
        groundspeed_mps=snap.groundspeed_mps,
        airspeed_eas_mps=snap.airspeed_eas_mps,
        airspeed_tas_mps=snap.airspeed_tas_mps,
        wind_ne_mps=snap.wind_ne_mps,
        runway_heading_rad=geo.wrap_pi(lt.runway_heading_rad),
        gate_along_m=lt.approach_gate_distance_m,
        gate_height_m=lt.gate_height_m,
        eph_m=snap.eph_m,
        epv_m=snap.epv_m,
        position_valid=snap.position_ok,
    )
