"""Plain data types shared by the state machine, the RL gate and the ROS node.

No ROS imports here: ``node.py`` converts px4_msgs / rl_landing_interfaces
messages into these types and back.
"""

from __future__ import annotations

import enum
import math
from dataclasses import dataclass, field

NAN = float("nan")


class MissionState(enum.IntEnum):
    """Mission states. Values are published on /rl_landing/status (stable API)."""

    IDLE = 0
    PREFLIGHT_CHECKS = 1
    ARM = 2
    TAKEOFF = 3
    LOITER_WAIT_RL = 4
    RL_GUIDED_APPROACH = 5
    LANDING = 6
    LANDED = 7
    DISARMED = 8
    FAILSAFE_LOITER = 9
    FAILSAFE_RTL = 10
    FAILSAFE_HOLD = 11
    ABORTED = 12
    # Baseline profile only: the two centreline waypoints before NAV_LAND.
    # Appended so the existing values stay stable.
    APPROACH = 13
    # final_mode rl_land only: PX4 reports landed, the RL still holds Offboard
    # and flies the ground roll until the aircraft has stopped. The mission
    # then disarms and stops the Offboard stream. Appended (stable values).
    RL_ROLLOUT = 14


TERMINAL_STATES = frozenset({MissionState.DISARMED, MissionState.ABORTED, MissionState.FAILSAFE_HOLD})
AIRBORNE_STATES = frozenset(
    {
        MissionState.TAKEOFF,
        MissionState.LOITER_WAIT_RL,
        MissionState.RL_GUIDED_APPROACH,
        MissionState.LANDING,
        MissionState.APPROACH,
        MissionState.FAILSAFE_LOITER,
        MissionState.FAILSAFE_RTL,
    }
)


class RlRequestType(enum.IntEnum):
    """Requests the RL service sends on /rl_landing/request (stable API)."""

    HELLO = 0  # optional: announce presence, no effect on the vehicle
    TAKEOVER = 1  # take control for the current session_id
    RELEASE = 2  # give control back voluntarily (mission loiters)
    ABORT = 3  # abort the approach now (mission loiters, counts an attempt)


# PX4 constants (px4_msgs VehicleStatus / VehicleCommand, PX4 v1.18).
NAV_STATE_AUTO_MISSION = 3
NAV_STATE_AUTO_LOITER = 4
NAV_STATE_AUTO_RTL = 5
NAV_STATE_OFFBOARD = 14
NAV_STATE_AUTO_TAKEOFF = 17
NAV_STATE_AUTO_LAND = 18

CMD_NAV_RETURN_TO_LAUNCH = 20
CMD_NAV_TAKEOFF = 22
CMD_DO_SET_MODE = 176
CMD_DO_SET_MISSION_CURRENT = 224
CMD_DO_LAND_START = 189
CMD_DO_REPOSITION = 192
CMD_COMPONENT_ARM_DISARM = 400
PX4_CUSTOM_MAIN_MODE_AUTO = 4
PX4_CUSTOM_MAIN_MODE_OFFBOARD = 6
PX4_CUSTOM_SUB_MODE_AUTO_MISSION = 4
MAV_MODE_FLAG_CUSTOM_MODE_ENABLED = 1
REPOSITION_FLAG_CHANGE_MODE = 1


@dataclass
class VehicleSnapshot:
    """Latest PX4 state as seen by the mission service (one tick)."""

    now_s: float = 0.0  # mission monotonic clock [s]
    link_ok: bool = False  # PX4 messages arriving (vehicle_status fresh)
    px4_timestamp_us: int = 0  # PX4 timestamp_sample of the position used
    armed: bool = False
    nav_state: int = -1
    failsafe: bool = False
    preflight_checks_pass: bool = False
    landed: bool = True
    xy_valid: bool = False
    z_valid: bool = False
    v_xy_valid: bool = False
    xy_global: bool = False
    eph_m: float = NAN
    epv_m: float = NAN
    lat_deg: float = NAN
    lon_deg: float = NAN
    alt_amsl_m: float = NAN
    vel_ned_mps: tuple[float, float, float] = (NAN, NAN, NAN)
    q_wxyz: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 0.0)
    angular_velocity_frd: tuple[float, float, float] = (NAN, NAN, NAN)
    airspeed_eas_mps: float = NAN
    airspeed_tas_mps: float = NAN
    wind_ne_mps: tuple[float, float] = (NAN, NAN)
    home_valid: bool = False
    home_lat_deg: float = NAN
    home_lon_deg: float = NAN
    home_alt_amsl_m: float = NAN
    # Result of the MAVLink ground setup (param read-back + landing pattern upload):
    # None = still running, True = ok, False = failed.
    ground_setup_ok: bool | None = None
    ground_setup_detail: str = ""
    # -1 until mission_result arrives. Item 0 is waypoint 1, item 1 is waypoint 2.
    mission_seq: int = -1
    # position_controller_status.acceptance_radius (NPFG switch distance). NaN if unpublished.
    npfg_acceptance_m: float = NAN

    @property
    def position_ok(self) -> bool:
        return self.xy_valid and self.z_valid and self.v_xy_valid and self.xy_global

    @property
    def groundspeed_mps(self) -> float:
        vn, ve, _ = self.vel_ned_mps
        return math.hypot(vn, ve)

    @property
    def course_rad(self) -> float:
        vn, ve, _ = self.vel_ned_mps
        return math.atan2(ve, vn)


@dataclass
class RlCommandIn:
    """One RL command after conversion from the ROS message (see rl_interface.md)."""

    stamp_s: float  # sample time of the command (sender clock) [s]
    receive_s: float  # when the mission service received it [s]
    seq: int
    obs_seq: int
    session_id: str
    course_rad: float = NAN
    airspeed_direction_rad: float = NAN
    lateral_accel_mps2: float = NAN
    altitude_m: float = NAN  # height above the touchdown point [m]
    height_rate_mps: float = NAN  # up positive [m/s]
    equivalent_airspeed_mps: float = NAN
    pitch_rad: float = NAN  # NaN: this command does not fly pitch_direct
    # Normalised throttle [0, 1]. Forwarded only together with a finite pitch
    # (the direct longitudinal pair); otherwise TECS keeps the throttle.
    throttle: float = NAN


@dataclass
class RlRequestIn:
    """One handshake request from the RL service."""

    receive_s: float
    request: int
    session_id: str
    rl_name: str = ""


@dataclass(frozen=True)
class FwSetpoint:
    """What gets forwarded to PX4 (FixedWingLateral/LongitudinalSetpoint).

    ``altitude_amsl_m`` is AMSL as PX4 expects; NaN fields mean "not controlled".
    """

    course_rad: float = NAN
    airspeed_direction_rad: float = NAN
    lateral_accel_mps2: float = NAN
    altitude_amsl_m: float = NAN
    height_rate_mps: float = NAN
    equivalent_airspeed_mps: float = NAN
    pitch_rad: float = NAN  # NaN: leave pitch_direct unset so TECS still flies pitch
    throttle: float = NAN  # NaN: leave throttle_direct unset so TECS still flies throttle


# ---- actions emitted by the state machine and executed by the node ----------


@dataclass(frozen=True)
class Px4Command:
    """Send a px4_msgs/VehicleCommand."""

    command: int
    params: tuple[float, float, float, float, float, float, float]
    label: str


@dataclass(frozen=True)
class SetOffboardStream:
    """Start/stop streaming OffboardControlMode + the last setpoint at 10+ Hz."""

    enabled: bool


@dataclass(frozen=True)
class ForwardSetpoint:
    """Publish a validated fixed-wing setpoint to PX4."""

    setpoint: FwSetpoint


@dataclass(frozen=True)
class RequestGroundSetup:
    """Run MAVLink param read-back and upload the landing pattern (once)."""


Action = Px4Command | SetOffboardStream | ForwardSetpoint | RequestGroundSetup


@dataclass
class StatusInfo:
    """Fields published on /rl_landing/status."""

    state: MissionState = MissionState.IDLE
    session_id: str = ""
    ready_for_rl: bool = False
    rl_in_control: bool = False
    rl_attempt: int = 0
    accepted_cmds: int = 0
    rejected_cmds: int = 0
    last_reject_reason: str = ""
    detail: str = ""
    counters: dict[str, int] = field(default_factory=dict)
