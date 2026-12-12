"""ROS 2 node: wires PX4 (uXRCE-DDS), the RL interface and the state machine.

Run: ``ros2 run mission_service mission_node`` (the container entry point does
this). Configuration comes from env vars, see .env.example.
"""

from __future__ import annotations

import json
import math
import os
import socket
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import rclpy  # type: ignore[import-not-found]
from px4_msgs.msg import (  # type: ignore[import-not-found]
    AirspeedValidated,
    FixedWingLateralSetpoint,
    FixedWingLongitudinalSetpoint,
    HomePosition,
    MissionResult,
    OffboardControlMode,
    PositionControllerStatus,
    VehicleAttitude,
    VehicleCommand,
    VehicleCommandAck,
    VehicleGlobalPosition,
    VehicleLandDetected,
    VehicleLocalPosition,
    VehicleOdometry,
    VehicleStatus,
    Wind,
)
from rclpy.callback_groups import ReentrantCallbackGroup  # type: ignore[import-not-found]
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor  # type: ignore[import-not-found]
from rclpy.node import Node  # type: ignore[import-not-found]
from rclpy.qos import (  # type: ignore[import-not-found]
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_srvs.srv import Trigger  # type: ignore[import-not-found]

from rl_landing_interfaces.msg import (  # type: ignore[import-not-found]
    LandingTarget,
    RlCommand,
    RlObservation,
    RlRequest,
    RlStatus,
)

from . import __version__, geo, topics
from . import px4_bridge as bridge
from .config import ConfigError, MissionConfig, load_config
from .health import HealthBeacon
from .landing_pattern import build_landing_pattern, build_px4_land_mission, build_short_mission, touchdown_latlon
from .logging_setup import event, get_logger, setup_logging
from .mavlink_link import MavlinkError, MavlinkLink
from .model import (
    ForwardSetpoint,
    FwSetpoint,
    MissionState,
    Px4Command,
    RequestGroundSetup,
    RlCommandIn,
    RlRequestIn,
    SetOffboardStream,
    VehicleSnapshot,
)
from .observation import build_observation
from .px4_params import compare_readback, consistency_problems, load_params_file
from .reset_outcome import actions_for_reset_failure
from .sim_time import replayed_sim_tick, sim_time_overrides
from .state_machine import MissionStateMachine, forgive_peer_stall, forgive_unscheduled_silence

log = get_logger("node")
px4_log = get_logger("px4")

# PX4 publishes /fmu/out with BEST_EFFORT; this profile matches PX4's examples.
PX4_QOS = QoSProfile(
    reliability=ReliabilityPolicy.BEST_EFFORT,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    history=HistoryPolicy.KEEP_LAST,
    depth=1,
)
RL_QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=10,
)
LATCHED_QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    history=HistoryPolicy.KEEP_LAST,
    depth=1,
)
# Status is published at 2 Hz. A late grader (the short takeoff lasts about
# two wall-seconds at 4x) still needs TAKEOFF. Transient-local depth holds
# about two minutes of that stream for a subscriber that joins mid-flight.
STATUS_QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    history=HistoryPolicy.KEEP_LAST,
    depth=300,
)
TICK_HZ = 20.0
OFFBOARD_STREAM_HZ = 20.0
# Wall-clock wait for a fresh autopilot after /rl_landing/reset. Not sim time:
# the clock can pause while PX4 is down. Shutdown and the model delete are
# under a second. The rest is the new PX4: px4-rc.gzsim sleeps 1 s after the
# spawn, then the EKF has to publish a global position. The first short flight
# on this branch needed about 21 s of wall time from process start to
# PREFLIGHT_OK. A hot respawn has also reported GPS horizontal drift, so the
# cap sits above that first-boot measurement.
RESET_READY_WALL_S = 60.0
# Aircraft and MAVLink home must both be this close to PX4_HOME_*, the pad.
# "Within 5 m of the new EKF home" accepts a landing-site latch.
RESET_POSE_M = 5.0
RESET_SPEED_MPS = 1.0
# A later home_position that jumps by more than this is not a new spawn.
# The short pattern and the observation frame stay on the home used at arm.
HOME_JUMP_M = 50.0
SIM_RESET_ADDR = "SIM_RESET_ADDR"
SIM_RESET_TOKEN = "SIM_RESET_TOKEN"


def pad_latlon() -> tuple[float, float]:
    """``PX4_HOME_LAT/LON`` from the environment. Non-finite when unset or junk."""
    try:
        return float(os.environ["PX4_HOME_LAT"]), float(os.environ["PX4_HOME_LON"])
    except (KeyError, ValueError):
        return float("nan"), float("nan")


def metres_from_pad(lat_deg: float, lon_deg: float) -> float:
    """Horizontal metres from ``PX4_HOME_*``. NaN when either side is unknown."""
    pad_lat, pad_lon = pad_latlon()
    if not all(math.isfinite(v) for v in (lat_deg, lon_deg, pad_lat, pad_lon)):
        return float("nan")
    return geo.home_jump_m(pad_lat, pad_lon, lat_deg, lon_deg)


def logged_metres_from_pad(lat_deg: float, lon_deg: float) -> float | None:
    """Same distance, rounded, or None when it cannot be computed."""
    metres = metres_from_pad(lat_deg, lon_deg)
    if not math.isfinite(metres):
        return None
    return round(metres, 1)


def call_sim_reset(
    addr: str,
    timeout_s: float = 25.0,
    *,
    token: str | None = None,
) -> tuple[bool, str]:
    """Ask the px4_sitl reset listener to shut PX4 down and delete the model.

    One line in, one line out: ``RESET`` or ``RESET <token>`` → ``OK``,
    ``BUSY``, or ``FAILED ...``. The listener then releases the entrypoint,
    which spawns a new cessna. ``token`` defaults to ``SIM_RESET_TOKEN``.
    """
    host, sep, port_s = addr.rpartition(":")
    if not sep:
        return False, "FAILED bad address"
    secret = os.environ.get(SIM_RESET_TOKEN, "") if token is None else token
    request = f"RESET {secret}\n" if secret else "RESET\n"
    try:
        port = int(port_s)
        with socket.create_connection((host, port), timeout=timeout_s) as sock:
            sock.settimeout(timeout_s)
            sock.sendall(request.encode("utf-8"))
            data = b""
            while b"\n" not in data:
                chunk = sock.recv(256)
                if not chunk:
                    break
                data += chunk
    except OSError as exc:
        return False, f"FAILED {exc}"
    line = data.decode("utf-8", errors="replace").strip()
    if line == "OK":
        return True, "OK"
    if line == "BUSY":
        return False, "BUSY"
    return False, line or "FAILED"


class MissionNode(Node):  # type: ignore[misc]
    """See module docstring."""

    def __init__(self, cfg: MissionConfig, run_id: str) -> None:
        # use_sim_time from USE_SIM_TIME: timers and _now() then run in Gazebo seconds.
        super().__init__("mission_service", parameter_overrides=sim_time_overrides())
        self.cfg = cfg
        self.run_id = run_id
        self.sm = MissionStateMachine(cfg)
        self.snap = VehicleSnapshot()
        self.health = HealthBeacon(os.environ.get("HEALTH_FILE", "/tmp/fwrl_health.json"))
        self.last_status_rx = -1e9
        self.req_buf: list[RlRequestIn] = []
        self.cmd_buf: list[RlCommandIn] = []
        self.lock = threading.Lock()
        self.offboard_on = False
        self.last_sp = FwSetpoint()
        self.obs_seq = 0
        self.last_state = self.sm.state
        self.ground_thread: threading.Thread | None = None
        self._reset_inflight = False
        self._reset_block_status = False
        # Set for the whole reset until MAVLink reads the new PX4's home.
        # DDS home_position is one-shot and a queued sample from the aircraft
        # that just landed must not become the next pattern's origin.
        self._require_mavlink_home = False
        self._prev_tick_sim = math.nan
        # Wall time of the last accepted command. Sim silence alone is not
        # RL_LOST while this is still inside command_timeout_s.
        self._last_cmd_wall = math.nan
        # Observation timer. A catch-up replay stamps the past; skip those.
        self._prev_obs_sim = math.nan
        self._prev_obs_wall = math.nan
        self.artifacts = Path(os.environ.get("ARTIFACTS_DIR", "/artifacts")) / run_id

        sub = self.create_subscription
        sub(VehicleStatus, topics.VEHICLE_STATUS, self._on_status, PX4_QOS)
        sub(VehicleLocalPosition, topics.VEHICLE_LOCAL_POSITION, self._on_local, PX4_QOS)
        sub(VehicleGlobalPosition, topics.VEHICLE_GLOBAL_POSITION, self._on_global, PX4_QOS)
        sub(
            VehicleAttitude,
            topics.VEHICLE_ATTITUDE,
            lambda m: self._apply_locked(bridge.apply_attitude, m),
            PX4_QOS,
        )
        sub(
            VehicleOdometry,
            topics.VEHICLE_ODOMETRY,
            lambda m: self._apply_locked(bridge.apply_odometry, m),
            PX4_QOS,
        )
        sub(
            VehicleLandDetected,
            topics.VEHICLE_LAND_DETECTED,
            lambda m: self._apply_locked(bridge.apply_land_detected, m),
            PX4_QOS,
        )
        sub(HomePosition, topics.HOME_POSITION, self._on_home, PX4_QOS)
        sub(
            AirspeedValidated,
            topics.AIRSPEED_VALIDATED,
            lambda m: self._apply_locked(bridge.apply_airspeed, m),
            PX4_QOS,
        )
        sub(Wind, topics.WIND, lambda m: self._apply_locked(bridge.apply_wind, m), PX4_QOS)
        sub(
            MissionResult,
            topics.MISSION_RESULT,
            lambda m: self._apply_locked(bridge.apply_mission_result, m),
            PX4_QOS,
        )
        sub(
            PositionControllerStatus,
            topics.POSITION_CONTROLLER_STATUS,
            lambda m: self._apply_locked(bridge.apply_position_controller_status, m),
            PX4_QOS,
        )
        sub(VehicleCommandAck, topics.VEHICLE_COMMAND_ACK, self._on_ack, PX4_QOS)
        sub(RlCommand, topics.RL_COMMAND, self._on_rl_command, RL_QOS)
        sub(RlRequest, topics.RL_REQUEST, self._on_rl_request, RL_QOS)

        pub = self.create_publisher
        self.pub_cmd = pub(VehicleCommand, topics.VEHICLE_COMMAND, PX4_QOS)
        self.pub_ocm = pub(OffboardControlMode, topics.OFFBOARD_CONTROL_MODE, PX4_QOS)
        self.pub_lat = pub(FixedWingLateralSetpoint, topics.FW_LATERAL_SETPOINT, PX4_QOS)
        self.pub_lon = pub(FixedWingLongitudinalSetpoint, topics.FW_LONGITUDINAL_SETPOINT, PX4_QOS)
        self.pub_obs = pub(RlObservation, topics.RL_OBSERVATION, RL_QOS)
        self.pub_status = pub(RlStatus, topics.RL_STATUS, STATUS_QOS)
        self.pub_target = pub(LandingTarget, topics.RL_LANDING_TARGET, LATCHED_QOS)
        self.target_published: tuple[float, float, float] | None = None
        self.create_service(
            Trigger,
            "/rl_landing/reset",
            self._on_reset,
            callback_group=ReentrantCallbackGroup(),
        )

        self.create_timer(1.0 / TICK_HZ, self._tick)
        self.create_timer(1.0 / OFFBOARD_STREAM_HZ, self._stream_offboard)
        self.create_timer(1.0 / cfg.rl_interface.observation_rate_hz, self._publish_observation)
        self.create_timer(1.0 / cfg.rl_interface.status_rate_hz, self._publish_status)
        event(log, "mission_node_started", version=__version__, run_id=run_id, final_mode=cfg.landing_target.final_mode)

    # ------------------------------------------------------------ callbacks
    def _now(self) -> float:
        return self.get_clock().now().nanoseconds * 1e-9

    def _apply_locked(self, apply: Any, msg: Any) -> None:
        """PX4 topic writers share the tick lock so ``step`` sees a stable snap."""
        with self.lock:
            apply(self.snap, msg)

    def _on_status(self, msg: Any) -> None:
        if self._reset_block_status:
            return
        with self.lock:
            bridge.apply_vehicle_status(self.snap, msg)
            self.last_status_rx = time.monotonic()

    def _on_local(self, msg: Any) -> None:
        # A sample queued while PX4 is down is still the aircraft that just landed.
        if self._reset_block_status or self._require_mavlink_home:
            return
        self._apply_locked(bridge.apply_local_position, msg)

    def _on_global(self, msg: Any) -> None:
        if self._reset_block_status or self._require_mavlink_home:
            return
        with self.lock:
            if bool(getattr(msg, "lat_lon_valid", False)) and self._far_fix(float(msg.lat), float(msg.lon)):
                # One sample from the aircraft that just landed, or a queued copy of it.
                # A real flight moves a few metres per sample, so this does not clip the leg.
                return
            bridge.apply_global_position(self.snap, msg)

    def _far_fix(self, lat_deg: float, lon_deg: float) -> bool:
        """True when this fix is not a continuation of the pose we are tracking.

        After a reset the pose is cleared, so the only reference is the new home,
        and only while that reset is still in progress. In flight the reference
        is the previous fix.
        """
        snap = self.snap
        if math.isfinite(snap.lat_deg) and math.isfinite(snap.lon_deg):
            return geo.home_jump_m(snap.lat_deg, snap.lon_deg, lat_deg, lon_deg) > HOME_JUMP_M
        if self._reset_inflight and snap.home_valid and math.isfinite(snap.home_lat_deg):
            return geo.home_jump_m(snap.home_lat_deg, snap.home_lon_deg, lat_deg, lon_deg) > HOME_JUMP_M
        return False

    def _invalidate_pose(self) -> None:
        """Drop the previous aircraft's fix so the 5 m spawn check waits for the new one."""
        snap = self.snap
        snap.lat_deg = float("nan")
        snap.lon_deg = float("nan")
        snap.alt_amsl_m = float("nan")
        snap.xy_valid = False
        snap.z_valid = False
        snap.v_xy_valid = False
        snap.xy_global = False
        snap.vel_ned_mps = (float("nan"), float("nan"), float("nan"))
        snap.eph_m = float("nan")
        snap.epv_m = float("nan")

    def _pose_tuple(self) -> tuple[Any, ...]:
        snap = self.snap
        return (
            snap.lat_deg,
            snap.lon_deg,
            snap.alt_amsl_m,
            snap.xy_valid,
            snap.z_valid,
            snap.v_xy_valid,
            snap.xy_global,
            snap.vel_ned_mps,
            snap.eph_m,
            snap.epv_m,
        )

    def _restore_pose(self, saved: tuple[Any, ...]) -> None:
        snap = self.snap
        (
            snap.lat_deg,
            snap.lon_deg,
            snap.alt_amsl_m,
            snap.xy_valid,
            snap.z_valid,
            snap.v_xy_valid,
            snap.xy_global,
            snap.vel_ned_mps,
            snap.eph_m,
            snap.epv_m,
        ) = saved

    def _on_home(self, msg: Any) -> None:
        """Keep the armed home. A fix that jumps is the landing site, not a new spawn."""
        if self._reset_block_status or self._require_mavlink_home:
            return
        if not (bool(msg.valid_hpos) and bool(msg.valid_alt)):
            return
        lat, lon, alt = float(msg.lat), float(msg.lon), float(msg.alt)
        with self.lock:
            snap = self.snap
            if (
                snap.home_valid
                and math.isfinite(snap.home_lat_deg)
                and math.isfinite(snap.home_lon_deg)
                and geo.home_jump_m(snap.home_lat_deg, snap.home_lon_deg, lat, lon) > HOME_JUMP_M
            ):
                event(log, "home_update_ignored", lat_deg=lat, lon_deg=lon, jump_m=HOME_JUMP_M)
                return
            snap.home_valid = True
            snap.home_lat_deg, snap.home_lon_deg, snap.home_alt_amsl_m = lat, lon, alt

    def _on_ack(self, msg: Any) -> None:
        event(px4_log, "px4_command_ack", command=int(msg.command), result=int(msg.result))

    def _on_rl_command(self, msg: Any) -> None:
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        cmd = RlCommandIn(
            stamp_s=stamp,
            receive_s=self._now(),
            seq=int(msg.seq),
            obs_seq=int(msg.obs_seq),
            session_id=str(msg.session_id),
            course_rad=float(msg.course_rad),
            airspeed_direction_rad=float(msg.airspeed_direction_rad),
            lateral_accel_mps2=float(msg.lateral_accel_mps2),
            altitude_m=float(msg.altitude_m),
            height_rate_mps=float(msg.height_rate_mps),
            equivalent_airspeed_mps=float(msg.equivalent_airspeed_mps),
            # Absent on a message built before pitch_rad existed: treat as "no pitch".
            pitch_rad=float(getattr(msg, "pitch_rad", float("nan"))),
            # Same for throttle (added with rl_land).
            throttle=float(getattr(msg, "throttle", float("nan"))),
        )
        with self.lock:
            self.cmd_buf.append(cmd)

    def _on_rl_request(self, msg: Any) -> None:
        with self.lock:
            self.req_buf.append(RlRequestIn(self._now(), int(msg.request), str(msg.session_id), str(msg.rl_name)))

    # ------------------------------------------------------------ main tick
    def _forgive_tick_gap(self, now: float) -> None:
        """A missed run of ticks is not the RL going quiet. See forgive_unscheduled_silence."""
        prev = self._prev_tick_sim
        self._prev_tick_sim = now
        if not math.isfinite(prev):
            return
        gap = now - prev
        tick_s = 1.0 / TICK_HZ
        self.sm.last_valid_cmd_s = forgive_unscheduled_silence(self.sm.last_valid_cmd_s, gap, tick_s)
        self.sm.takeover.last_valid_s = forgive_unscheduled_silence(self.sm.takeover.last_valid_s, gap, tick_s)

    def _forgive_peer_stall(self, now: float) -> None:
        """The RL process, not this one, was off the CPU. See forgive_peer_stall."""
        if not math.isfinite(self._last_cmd_wall):
            return
        wall_gap = time.monotonic() - self._last_cmd_wall
        timeout = self.cfg.rl_interface.command_timeout_s
        self.sm.last_valid_cmd_s = forgive_peer_stall(self.sm.last_valid_cmd_s, now, wall_gap, timeout)
        self.sm.takeover.last_valid_s = forgive_peer_stall(self.sm.takeover.last_valid_s, now, wall_gap, timeout)

    def _tick(self) -> None:
        now = self._now()
        self._forgive_tick_gap(now)
        self._forgive_peer_stall(now)
        link_ok = (
            False
            if self._reset_block_status
            else (time.monotonic() - self.last_status_rx) < self.cfg.timeouts.px4_link_s
        )
        with self.lock:
            self.snap.now_s = now
            self.snap.link_ok = link_ok
            reqs, cmds = self.req_buf, self.cmd_buf
            self.req_buf, self.cmd_buf = [], []
            before_cmd = self.sm.last_valid_cmd_s
            # Copy so PX4 callbacks holding the lock cannot mutate mid-step.
            snap = replace(self.snap)
            try:
                actions = self.sm.step(snap, reqs, cmds)
            except Exception:  # keep the timer; enter failsafe/ABORTED instead
                log.exception("state machine step failed")
                actions = self.sm.recover_from_step_error(snap, now, "STEP_EXCEPTION")
            if self.sm.last_valid_cmd_s != before_cmd and math.isfinite(self.sm.last_valid_cmd_s):
                self._last_cmd_wall = time.monotonic()
        for act in actions:
            self._execute(act)
        if self.sm.state != self.last_state:
            self.last_state = self.sm.state
            self._publish_status()
        self._maybe_publish_target()
        self.health.beat(link_ok, self.sm.state.name)

    def _execute(self, act: object) -> None:
        stamp = bridge.px4_time_us(self)
        if isinstance(act, Px4Command):
            self.pub_cmd.publish(bridge.vehicle_command_msg(act, stamp))
            event(
                px4_log,
                "px4_command_sent",
                label=act.label,
                command=act.command,
                params=[None if isinstance(p, float) and math.isnan(p) else p for p in act.params],
            )
        elif isinstance(act, SetOffboardStream):
            if act.enabled != self.offboard_on:
                event(px4_log, "offboard_stream", enabled=act.enabled)
            self.offboard_on = act.enabled
        elif isinstance(act, ForwardSetpoint):
            self.last_sp = act.setpoint
            if self.offboard_on:
                lat, lon = bridge.fw_setpoint_msgs(act.setpoint, stamp)
                self.pub_lat.publish(lat)
                self.pub_lon.publish(lon)
        elif isinstance(act, RequestGroundSetup):
            if self.ground_thread and self.ground_thread.is_alive():
                # A reset during upload must not open a second MAVLink session.
                # Leave the flag clear so preflight asks again when this one ends.
                self.sm.clear_ground_setup_request()
            else:
                self._start_ground_setup()

    def _stream_offboard(self) -> None:
        """Offboard heartbeat + re-publish last setpoint so PX4 never sees a gap."""
        if not self.offboard_on:
            return
        stamp = bridge.px4_time_us(self)
        self.pub_ocm.publish(bridge.offboard_mode_msg(stamp))
        lat, lon = bridge.fw_setpoint_msgs(self.last_sp, stamp)
        self.pub_lat.publish(lat)
        self.pub_lon.publish(lon)

    # ------------------------------------------------------- ground setup
    def _start_ground_setup(self) -> None:
        if self.ground_thread and self.ground_thread.is_alive():
            return
        self.snap.ground_setup_ok = None
        gen = self.sm.vehicle_generation
        self.ground_thread = threading.Thread(target=self._ground_setup, args=(gen,), daemon=True)
        self.ground_thread.start()

    def _on_reset(self, _req: Trigger.Request, resp: Trigger.Response) -> Trigger.Response:
        """POSIX shutdown, delete the model, wait until preflight can arm.

        Valid in the air. ``message`` is ``ready``, ``BUSY``, ``TIMEOUT`` or ``FAILED``.
        The wait is wall time: sim time can pause across the PX4 gap.
        """
        with self.lock:
            if self._reset_inflight or self.sm.request_reset() == "BUSY":
                resp.success = False
                resp.message = "BUSY"
                return resp
            self._reset_inflight = True
            self.sm.defer_arm = True
            self._reset_block_status = True
            self.last_status_rx = -1e9
            saved_setup = self.snap.ground_setup_ok
            saved_detail = self.snap.ground_setup_detail
            saved_home = (
                self.snap.home_lat_deg,
                self.snap.home_lon_deg,
                self.snap.home_alt_amsl_m,
                self.snap.home_valid,
            )
            saved_pose = self._pose_tuple()
            self.snap.ground_setup_ok = None
            self.snap.ground_setup_detail = ""
            self.snap.home_valid = False
            self.snap.home_lat_deg = float("nan")
            self.snap.home_lon_deg = float("nan")
            self.snap.home_alt_amsl_m = float("nan")
            self._require_mavlink_home = True
            self._invalidate_pose()
            self.snap.link_ok = False
        addr = os.environ.get(SIM_RESET_ADDR, "px4_sitl:4599")
        started = time.monotonic()
        try:
            ok, detail = call_sim_reset(addr)
            with self.lock:
                # Statuses from here on are the new autopilot. Keep the link
                # down until one of those arrives, so a sample queued during
                # the shutdown cannot look like the fresh vehicle.
                self._reset_block_status = False
                self.last_status_rx = -1e9
                self.snap.link_ok = False
            if not ok:
                with self.lock:
                    # No new process. Drop the latch so a still-living PX4 is
                    # flown again instead of being treated as a fresh boot.
                    self.sm.cancel_reset()
                    self.last_status_rx = time.monotonic()
                    self.snap.link_ok = True
                    self.snap.ground_setup_ok = saved_setup
                    self.snap.ground_setup_detail = saved_detail
                    (
                        self.snap.home_lat_deg,
                        self.snap.home_lon_deg,
                        self.snap.home_alt_amsl_m,
                        self.snap.home_valid,
                    ) = saved_home
                    self._restore_pose(saved_pose)
                    self._require_mavlink_home = False
                resp.success = False
                resp.message = "BUSY" if detail == "BUSY" else "FAILED"
                event(
                    log,
                    "training_reset",
                    result=resp.message,
                    detail=detail[:200],
                    wall_s=round(time.monotonic() - started, 2),
                )
                return resp
            deadline = time.monotonic() + RESET_READY_WALL_S
            while time.monotonic() < deadline:
                with self.lock:
                    ready = self._reset_ready()
                if ready:
                    home_pad_m, pose_pad_m = self._pad_distances()
                    resp.success = True
                    resp.message = "ready"
                    # Preflight stays put for one more tick after this returns,
                    # so the reply is out before the machine arms.
                    self.sm.defer_arm = False
                    event(
                        log,
                        "training_reset",
                        result="ready",
                        wall_s=round(time.monotonic() - started, 2),
                        home_pad_m=home_pad_m,
                        pose_pad_m=pose_pad_m,
                    )
                    return resp
                time.sleep(0.05)
            resp.success = False
            resp.message = "TIMEOUT"
            with self.lock:
                # Pad never became ready after shutdown. Clear the latch so a
                # later reset is not stuck BUSY; keep defer_arm (see finally).
                acts = actions_for_reset_failure("TIMEOUT")
                if acts.clear_latch:
                    self.sm.cancel_reset()
                if acts.clear_require_mavlink_home:
                    self._require_mavlink_home = False
                event(
                    log,
                    "training_reset",
                    result="TIMEOUT",
                    wall_s=round(time.monotonic() - started, 2),
                    detail=self.sm.detail,
                    home_valid=self.snap.home_valid,
                    preflight=self.snap.preflight_checks_pass,
                    eph_m=self.snap.eph_m,
                    epv_m=self.snap.epv_m,
                    position_ok=self.snap.position_ok,
                    ground_setup=self.snap.ground_setup_ok,
                    landed=self.snap.landed,
                    home_pad_m=logged_metres_from_pad(self.snap.home_lat_deg, self.snap.home_lon_deg),
                    pose_pad_m=logged_metres_from_pad(self.snap.lat_deg, self.snap.lon_deg),
                )
            return resp
        finally:
            with self.lock:
                self._reset_inflight = False
                self._reset_block_status = False
                if not resp.success:
                    acts = actions_for_reset_failure(resp.message or "FAILED")
                    if acts.clear_defer_arm:
                        self.sm.defer_arm = False
                        self.sm._arm_release_ticks = 0

    def _pad_distances(self) -> tuple[float | None, float | None]:
        snap = self.snap
        return (
            logged_metres_from_pad(snap.home_lat_deg, snap.home_lon_deg),
            logged_metres_from_pad(snap.lat_deg, snap.lon_deg),
        )

    def _reset_ready(self) -> bool:
        """On the pad, fresh link, setup done, preflight passing or already arming.

        The pad is ``PX4_HOME_*``. The home the new EKF just latched is not
        enough: after a missed delete that home is the touchdown.
        """
        snap, sm = self.snap, self.sm
        if not snap.link_ok or not snap.home_valid or not snap.landed:
            return False
        if snap.ground_setup_ok is not True:
            return False
        pad_lat, pad_lon = pad_latlon()
        if not geo.within_horizontal_m(snap.home_lat_deg, snap.home_lon_deg, pad_lat, pad_lon, RESET_POSE_M):
            return False
        if not geo.within_horizontal_m(snap.lat_deg, snap.lon_deg, pad_lat, pad_lon, RESET_POSE_M):
            return False
        speed = snap.groundspeed_mps
        if not math.isfinite(speed) or speed > RESET_SPEED_MPS:
            return False
        if sm.state == MissionState.ARM:
            return True
        return sm.state == MissionState.PREFLIGHT_CHECKS and sm.detail == "ok"

    def _ground_setup(self, generation: int) -> None:
        """Param read-back + landing-pattern upload over MAVLink (runs in a thread)."""
        url = os.environ.get("PX4_MAVLINK_URL", "udpout:px4_sitl:14580")
        params_file = os.environ.get("PX4_PARAMS_FILE", "/px4_params/gps_only_fw.params")
        link = MavlinkLink(url)
        detail = ""
        ok = False
        report: dict[str, Any] = {"url": url, "params_file": params_file}
        try:
            link.connect(timeout_s=self.cfg.timeouts.preflight_s / 2)
            if self.cfg.preflight.require_param_readback:
                specs = load_params_file(params_file)
                values = link.read_params([s.name for s in specs])
                res = compare_readback(specs, values)
                lim = self.cfg.rl_interface.limits
                problems = consistency_problems(values, self.cfg.loiter.radius_m, lim.eas_min_mps, lim.eas_max_mps)
                report.update(
                    values=values,
                    mismatches={k: list(v) for k, v in res.mismatches.items()},
                    consistency_problems=problems,
                )
                if not res.ok or problems:
                    raise MavlinkError(f"param read-back failed: mismatches={res.mismatches} problems={problems}")
                event(log, "param_readback_ok", count=len(specs))
            if self.cfg.preflight.require_mission_upload:
                # DDS home_position_v1 is one-shot and is often published before
                # the uXRCE writer exists, so wait briefly and then ask over MAVLink.
                # After a training reset the previous home is cleared and DDS is
                # ignored until this read: a queued landing-site fix must not
                # place the next pattern a glide-slope east of the pad.
                force_home = self._require_mavlink_home
                if not force_home:
                    deadline = time.monotonic() + 1.0
                    while math.isnan(self.sm.touchdown_alt(self.snap)) and time.monotonic() < deadline:
                        time.sleep(0.05)
                if force_home or math.isnan(self.sm.touchdown_alt(self.snap)):
                    lat, lon, alt = link.read_home(timeout_s=20.0 if force_home else 1.5)
                    with self.lock:
                        self.snap.home_valid = True
                        self.snap.home_lat_deg, self.snap.home_lon_deg = lat, lon
                        self.snap.home_alt_amsl_m = alt
                    self._require_mavlink_home = False
                with self.lock:
                    home_lat, home_lon = self.snap.home_lat_deg, self.snap.home_lon_deg
                    td_alt = self.sm.touchdown_alt(self.snap)
                if math.isnan(td_alt):
                    raise MavlinkError("home altitude unknown, cannot build landing pattern")
                lt = self.cfg.landing_target
                if self.cfg.profile == "short":
                    items = build_short_mission(
                        self.cfg.short,
                        lt.glide_slope_deg,
                        home_lat,
                        home_lon,
                        td_alt,
                    )
                elif self.cfg.profile == "demo":
                    demo = self.cfg.demo
                    items = build_px4_land_mission(
                        lt, td_alt, demo.wp1_alt_agl_m, demo.wp1_distance_m, demo.wp2_alt_agl_m, demo.wp2_distance_m
                    )
                else:
                    items = build_landing_pattern(lt, td_alt)
                link.upload_mission(items)
                report["landing_pattern"] = [it.__dict__ for it in items]
            ok = True
        except (MavlinkError, OSError, ValueError) as exc:
            detail = str(exc)[:200]
            event(log, "ground_setup_failed", error=str(exc))
        finally:
            link.close()
            report["ok"] = ok
            self._write_artifact("ground_setup.json", report)
        with self.lock:
            if generation != self.sm.vehicle_generation or self.sm._reset_latched:
                event(log, "ground_setup_discarded", generation=generation, current=self.sm.vehicle_generation)
                return
            self.snap.ground_setup_detail = detail
            self.snap.ground_setup_ok = ok

    def _write_artifact(self, name: str, data: dict[str, Any]) -> None:
        try:
            self.artifacts.mkdir(parents=True, exist_ok=True)
            (self.artifacts / name).write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        except OSError as exc:
            event(log, "artifact_write_failed", name=name, error=str(exc))

    # ------------------------------------------------------- publications
    def _publish_observation(self) -> None:
        now = self._now()
        wall = time.monotonic()
        period = 1.0 / self.cfg.rl_interface.observation_rate_hz
        replayed = math.isfinite(self._prev_obs_sim) and replayed_sim_tick(
            self._prev_obs_sim, now, self._prev_obs_wall, wall, period
        )
        self._prev_obs_sim = now
        self._prev_obs_wall = wall
        # A replayed period is already behind the clock the grader has.
        # Publishing it is the 1.8 s observation delay, not a new sample.
        if replayed or now <= 0.0 or not self.snap.link_ok:
            return
        self.obs_seq += 1
        o = build_observation(
            self.obs_seq,
            self.snap,
            self.cfg,
            self.sm.touchdown_alt(self.snap),
            self.sm.state,
            self.sm.rl_in_control,
            self.sm.gate.session_id,
        )
        m = RlObservation()
        m.header.stamp = self.get_clock().now().to_msg()
        m.header.frame_id = "touchdown_ned"
        m.seq = o.seq
        m.px4_timestamp_us = o.px4_timestamp_us
        m.mission_state = o.mission_state
        m.rl_in_control = o.rl_in_control
        m.session_id = o.session_id
        m.position_ned_m = [float(v) for v in o.position_ned_m]
        m.velocity_ned_mps = [float(v) for v in o.velocity_ned_mps]
        m.runway_along_m, m.runway_cross_m = o.runway_along_m, o.runway_cross_m
        m.height_above_touchdown_m = o.height_above_touchdown_m
        m.distance_to_touchdown_m = o.distance_to_touchdown_m
        m.q_wxyz = [float(v) for v in o.q_wxyz]
        m.roll_rad, m.pitch_rad, m.yaw_rad = o.roll_rad, o.pitch_rad, o.yaw_rad
        m.angular_velocity_frd_rps = [float(v) for v in o.angular_velocity_frd_rps]
        m.course_rad, m.groundspeed_mps = o.course_rad, o.groundspeed_mps
        m.airspeed_eas_mps, m.airspeed_tas_mps = o.airspeed_eas_mps, o.airspeed_tas_mps
        m.wind_ne_mps = [float(v) for v in o.wind_ne_mps]
        m.runway_heading_rad, m.gate_along_m, m.gate_height_m = o.runway_heading_rad, o.gate_along_m, o.gate_height_m
        m.eph_m, m.epv_m, m.position_valid = o.eph_m, o.epv_m, o.position_valid
        self.pub_obs.publish(m)

    def _publish_status(self) -> None:
        st = self.sm.status()
        m = RlStatus()
        m.header.stamp = self.get_clock().now().to_msg()
        m.state = int(st.state)
        m.state_name = st.state.name
        m.session_id = st.session_id
        m.ready_for_rl = st.ready_for_rl
        m.rl_in_control = st.rl_in_control
        m.rl_attempt = min(st.rl_attempt, 255)
        m.accepted_cmds = st.accepted_cmds
        m.rejected_cmds = st.rejected_cmds
        m.last_reject_reason = st.last_reject_reason
        m.detail = st.detail[:200]
        m.final_mode = self.cfg.landing_target.final_mode
        self.pub_status.publish(m)

    def _maybe_publish_target(self) -> None:
        alt = self.sm.touchdown_alt(self.snap)
        if math.isnan(alt):
            return
        lat, lon = touchdown_latlon(self.cfg, self.snap.home_lat_deg, self.snap.home_lon_deg)
        key = (round(lat, 6), round(lon, 6), round(float(alt), 2))
        if key == self.target_published:
            return
        lt = self.cfg.landing_target
        m = LandingTarget()
        m.header.stamp = self.get_clock().now().to_msg()
        m.header.frame_id = "wgs84"
        m.lat_deg, m.lon_deg, m.alt_amsl_m = lat, lon, float(alt)
        m.runway_heading_rad = lt.runway_heading_rad
        m.runway_length_m, m.runway_width_m = lt.runway_length_m, lt.runway_width_m
        m.glide_slope_deg = lt.glide_slope_deg
        m.approach_gate_distance_m, m.approach_gate_height_m = lt.approach_gate_distance_m, lt.gate_height_m
        m.final_mode = lt.final_mode
        self.pub_target.publish(m)
        self.target_published = key
        event(log, "landing_target_published", alt_amsl_m=alt, lat_deg=lat, lon_deg=lon, profile=self.cfg.profile)


def main(argv: list[str] | None = None) -> int:
    """Entry point: configure logging, validate config (fail fast), spin."""
    run_id, log_file = setup_logging("mission_service")
    cfg_path = os.environ.get("MISSION_CONFIG", "/config/mission.yaml")
    try:
        cfg = load_config(cfg_path)
    except ConfigError as exc:
        event(log, "config_invalid", error=str(exc), path=cfg_path)
        print(str(exc), file=sys.stderr)
        return 2
    event(log, "config_loaded", path=cfg_path, log_file=str(log_file))
    rclpy.init(args=argv)
    node = MissionNode(cfg, run_id)
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass  # docker stop (SIGTERM) or Ctrl-C
    finally:
        event(log, "mission_node_stopping", final_state=node.sm.state.name, transitions=len(node.sm.transitions))
        node._write_artifact(
            "transitions.json", {"transitions": node.sm.transitions, "final_state": node.sm.state.name}
        )
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
