"""Conversions between px4_msgs and the plain types in :mod:`model`.

Only imported by ``node.py`` (needs px4_msgs at import time).
"""

from __future__ import annotations

import math
from typing import Any

from px4_msgs.msg import (  # type: ignore[import-not-found]
    FixedWingLateralSetpoint,
    FixedWingLongitudinalSetpoint,
    OffboardControlMode,
    VehicleCommand,
)

from .model import FwSetpoint, Px4Command, VehicleSnapshot

NAN = float("nan")


def px4_time_us(node: Any) -> int:
    """Stamp ``/fmu/in`` messages with 0 so PX4 writes its own clock.

    PX4 ``Tools/msg/templates/ucdr/msg.h.em`` sets a zero ``timestamp``
    to ``hrt_absolute_time()`` when the uXRCE client deserializes it. A
    non-zero stamp is shifted by the bridge time offset. That offset does
    not track lockstep when ``PX4_SIM_SPEED_FACTOR`` is above 1, and
    ``OffboardChecks`` then treats ``OffboardControlMode`` as older than
    ``COM_OF_LOSS_T`` (nav_state leaves 14). The node argument is unused;
    the clock that matters is PX4's.
    """
    del node
    return 0


def vehicle_command_msg(
    cmd: Px4Command, stamp_us: int, source_system: int = 1, source_component: int = 191
) -> VehicleCommand:
    """Build a px4_msgs/VehicleCommand addressed to PX4 (sys 1, comp 1)."""
    m = VehicleCommand()
    m.timestamp = stamp_us
    m.command = cmd.command
    p = cmd.params
    m.param1, m.param2, m.param3, m.param4 = (float(p[0]), float(p[1]), float(p[2]), float(p[3]))
    m.param5, m.param6 = float(p[4]), float(p[5])  # float64 lat/lon
    m.param7 = float(p[6])
    m.target_system = 1
    m.target_component = 1
    m.source_system = source_system
    m.source_component = source_component
    m.from_external = True
    return m


def offboard_mode_msg(stamp_us: int) -> OffboardControlMode:
    """Offboard heartbeat for fixed-wing lateral/longitudinal setpoints.

    ``velocity=True`` (and position False) makes commander enable altitude,
    climb-rate, velocity, attitude and rate control while leaving the
    FixedWingModeManager in FW_POSCTRL_MODE_OTHER, so it does not publish its own
    lateral/longitudinal setpoints; FwLateralLongitudinalControl then follows ours.
    (PX4 v1.18: commander ModeUtil/control_mode.cpp, FixedWingModeManager.cpp.)
    """
    m = OffboardControlMode()
    m.timestamp = stamp_us
    m.position = False
    m.velocity = True
    m.acceleration = False
    m.attitude = False
    m.body_rate = False
    m.thrust_and_torque = False
    m.direct_actuator = False
    return m


def fw_setpoint_msgs(sp: FwSetpoint, stamp_us: int) -> tuple[FixedWingLateralSetpoint, FixedWingLongitudinalSetpoint]:
    lat = FixedWingLateralSetpoint()
    lat.timestamp = stamp_us
    lat.course = float(sp.course_rad)
    lat.airspeed_direction = float(sp.airspeed_direction_rad)
    lat.lateral_acceleration = float(sp.lateral_accel_mps2)
    lon = FixedWingLongitudinalSetpoint()
    lon.timestamp = stamp_us
    lon.altitude = float(sp.altitude_amsl_m)
    lon.height_rate = float(sp.height_rate_mps)
    lon.equivalent_airspeed = float(sp.equivalent_airspeed_mps)
    # Finite pitch_direct is forwarded. PX4 does not clamp it in Offboard;
    # rl_gate already did. NaN leaves TECS in charge of pitch.
    lon.pitch_direct = float(sp.pitch_rad)
    # rl_gate only passes a finite throttle together with a finite pitch.
    lon.throttle_direct = float(sp.throttle) if math.isfinite(sp.throttle) else NAN
    return lat, lon


def apply_vehicle_status(snap: VehicleSnapshot, msg: Any) -> None:
    snap.armed = msg.arming_state == 2  # ARMING_STATE_ARMED
    snap.nav_state = int(msg.nav_state)
    snap.failsafe = bool(msg.failsafe)
    snap.preflight_checks_pass = bool(msg.pre_flight_checks_pass)


def apply_local_position(snap: VehicleSnapshot, msg: Any) -> None:
    snap.xy_valid, snap.z_valid = bool(msg.xy_valid), bool(msg.z_valid)
    snap.v_xy_valid, snap.xy_global = bool(msg.v_xy_valid), bool(msg.xy_global)
    snap.vel_ned_mps = (float(msg.vx), float(msg.vy), float(msg.vz))
    snap.eph_m, snap.epv_m = float(msg.eph), float(msg.epv)
    snap.px4_timestamp_us = int(msg.timestamp_sample)


def apply_global_position(snap: VehicleSnapshot, msg: Any) -> None:
    if msg.lat_lon_valid and msg.alt_valid:
        snap.lat_deg, snap.lon_deg, snap.alt_amsl_m = float(msg.lat), float(msg.lon), float(msg.alt)


def apply_attitude(snap: VehicleSnapshot, msg: Any) -> None:
    q = tuple(float(v) for v in msg.q)
    if all(math.isfinite(v) for v in q):
        snap.q_wxyz = (q[0], q[1], q[2], q[3])


def apply_odometry(snap: VehicleSnapshot, msg: Any) -> None:
    w = msg.angular_velocity
    snap.angular_velocity_frd = (float(w[0]), float(w[1]), float(w[2]))


def apply_land_detected(snap: VehicleSnapshot, msg: Any) -> None:
    snap.landed = bool(msg.landed)


def apply_home(snap: VehicleSnapshot, msg: Any) -> None:
    snap.home_valid = bool(msg.valid_hpos and msg.valid_alt)
    if snap.home_valid:
        snap.home_lat_deg, snap.home_lon_deg = float(msg.lat), float(msg.lon)
        snap.home_alt_amsl_m = float(msg.alt)


def apply_airspeed(snap: VehicleSnapshot, msg: Any) -> None:
    # TECS works in EAS; at these altitudes CAS ~= EAS (PX4 uses CAS as EAS too).
    snap.airspeed_eas_mps = float(msg.calibrated_airspeed_m_s)
    snap.airspeed_tas_mps = float(msg.true_airspeed_m_s)


def apply_wind(snap: VehicleSnapshot, msg: Any) -> None:
    snap.wind_ne_mps = (float(msg.windspeed_north), float(msg.windspeed_east))


def apply_mission_result(snap: VehicleSnapshot, msg: Any) -> None:
    snap.mission_seq = int(msg.seq_current)


def apply_position_controller_status(snap: VehicleSnapshot, msg: Any) -> None:
    snap.npfg_acceptance_m = float(msg.acceptance_radius)
