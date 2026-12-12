"""ROS 2 grader for SITL runs: records topics, grades, writes grade.json, exits.

Exit code 0 = pass, 1 = fail, 3 = timeout without a terminal state.
Env: ``E2E_MODE`` (short|integration|nominal|failure|px4_land|rl_land), ``E2E_TIMEOUT_S``,
``E2E_*`` tolerances (see grading.Tolerances), ``MISSION_CONFIG``,
``ARTIFACTS_DIR``, ``RUN_ID``.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

import rclpy  # type: ignore[import-not-found]
import yaml
from px4_msgs.msg import (  # type: ignore[import-not-found]
    FixedWingLongitudinalSetpoint,
    VehicleLandDetected,
    VehicleLocalPosition,
    VehicleStatus,
)
from rclpy.node import Node  # type: ignore[import-not-found]
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy  # type: ignore[import-not-found]
from std_srvs.srv import Trigger  # type: ignore[import-not-found]

from mission_service.sim_time import sim_time_overrides
from mission_service.topics import (
    FW_LONGITUDINAL_SETPOINT,
    VEHICLE_LAND_DETECTED,
    VEHICLE_LOCAL_POSITION,
    VEHICLE_STATUS,
)
from rl_landing_interfaces.msg import RlCommand, RlObservation, RlRequest, RlStatus  # type: ignore[import-not-found]

from .grading import (
    NavSample,
    ObsSample,
    RlEvidence,
    ShortResetSequence,
    StatusSample,
    Tolerances,
    grade,
    grade_short_pair,
    note_observation_receive,
)

QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=50,
)
# Matches mission_service STATUS_QOS. Volatile would drop TAKEOFF: that state
# lasts about two wall-seconds, and this node often subscribes during APPROACH.
STATUS_QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    history=HistoryPolicy.KEEP_LAST,
    depth=300,
)
NAMES = [
    "IDLE",
    "PREFLIGHT_CHECKS",
    "ARM",
    "TAKEOFF",
    "LOITER_WAIT_RL",
    "RL_GUIDED_APPROACH",
    "LANDING",
    "LANDED",
    "DISARMED",
    "FAILSAFE_LOITER",
    "FAILSAFE_RTL",
    "FAILSAFE_HOLD",
    "ABORTED",
    "APPROACH",
    "RL_ROLLOUT",
]
DONE = {
    "short": {"DISARMED", "ABORTED", "FAILSAFE_HOLD"},
    "integration": {"LOITER_WAIT_RL_READY", "ABORTED", "FAILSAFE_RTL", "FAILSAFE_HOLD"},
    "nominal": {"DISARMED", "ABORTED", "FAILSAFE_HOLD"},
    "px4_land": {"DISARMED", "ABORTED", "FAILSAFE_HOLD"},
    "failure": {"DISARMED", "ABORTED", "FAILSAFE_HOLD"},
    # The mission publishes DISARMED after the stop. STOPPED is accepted when
    # a later build names that state directly.
    "rl_land": {"DISARMED", "ABORTED", "FAILSAFE_HOLD", "STOPPED"},
}

# PX4 DDS is best-effort, same profile as mission_service. The Rl* topics stay reliable.
PX4_QOS = QoSProfile(
    reliability=ReliabilityPolicy.BEST_EFFORT,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    history=HistoryPolicy.KEEP_LAST,
    depth=1,
)


class Grader(Node):  # type: ignore[misc]
    def __init__(self, mode: str) -> None:
        # Sim time makes every sample stamp, and so the stop window, Gazebo seconds.
        super().__init__("e2e_grader", parameter_overrides=sim_time_overrides())
        self.mode = mode
        self.statuses: list[StatusSample] = []
        self.obs: list[ObsSample] = []
        self.nav: list[NavSample] = []
        self.state = ""
        self._nav_state: int | None = None
        self._armed: bool | None = None
        self._landed: bool | None = None
        self._failsafe: bool | None = None
        self.create_subscription(RlStatus, "/rl_landing/status", self._st, STATUS_QOS)
        self.create_subscription(RlObservation, "/rl_landing/observation", self._ob, QOS)
        # Direct PX4 topics so rl_land can see nav_state without a new Rl* field.
        self.create_subscription(VehicleStatus, VEHICLE_STATUS, self._vehicle_status, PX4_QOS)
        self.create_subscription(VehicleLocalPosition, VEHICLE_LOCAL_POSITION, self._local, PX4_QOS)
        self.create_subscription(VehicleLandDetected, VEHICLE_LAND_DETECTED, self._land, PX4_QOS)
        # RL pipeline evidence (graded in rl_land when rl_service flies): the
        # policy name+hash, the inference stream, and what reached PX4's input.
        self.rl = RlEvidence()
        # short flies the mission, disarms, calls reset once, then flies it again.
        self._seq = ShortResetSequence() if mode == "short" else None
        self._reset_future: Any = None
        self._reset_after: float | None = None
        self._wall_takeoff: dict[int, float] = {}
        self._wall_disarm: dict[int, float] = {}
        # Wall time of the previous observation callback. A queue drained
        # after a /clock jump has almost no gap; a live sample does.
        self._prev_ob_wall = math.nan
        self._reset_client = self.create_client(Trigger, "/rl_landing/reset") if mode == "short" else None
        self.create_subscription(RlRequest, "/rl_landing/request", self._rl_request, QOS)
        self.create_subscription(RlCommand, "/rl_landing/command", self._rl_command, QOS)
        self.create_subscription(
            FixedWingLongitudinalSetpoint, FW_LONGITUDINAL_SETPOINT, self._fw_longitudinal, PX4_QOS
        )

    def _now(self) -> float:
        return self.get_clock().now().nanoseconds * 1e-9

    def _clock_ready(self) -> bool:
        # use_sim_time stays at 0 until the first /clock message; wall time is never 0.
        return self.get_clock().now().nanoseconds > 0

    def _status_t(self, m: Any) -> float | None:
        """Sim time from the status header, so a latched backlog keeps its stamps."""
        stamp = m.header.stamp
        t = float(stamp.sec) + float(stamp.nanosec) * 1e-9
        if t > 0:
            return t
        if not self._clock_ready():
            return None
        return self._now()

    def _st(self, m: Any) -> None:
        t = self._status_t(m)
        if t is None:
            return
        self.state = NAMES[m.state] if m.state < len(NAMES) else str(m.state)
        if self._seq is not None and not self._seq.recording():
            return
        self.statuses.append(StatusSample(t, self.state, bool(m.ready_for_rl), str(m.detail)))
        if self._seq is not None:
            flight = 1 if self._seq.phase == "first" else 2
            if self.state == "TAKEOFF" and flight not in self._wall_takeoff:
                self._wall_takeoff[flight] = time.monotonic()
            if self.state == "DISARMED" and flight not in self._wall_disarm:
                self._wall_disarm[flight] = time.monotonic()
        self.rl.accepted_max = max(self.rl.accepted_max, int(m.accepted_cmds))
        self.rl.rejected_max = max(self.rl.rejected_max, int(m.rejected_cmds))

    def _rl_request(self, m: Any) -> None:
        name = str(m.rl_name)
        if name and name not in self.rl.policy_names:
            self.rl.policy_names.append(name)

    def _rl_command(self, m: Any) -> None:
        if self._clock_ready():
            self.rl.command_times.append(self._now())

    def _fw_longitudinal(self, m: Any) -> None:
        if math.isfinite(float(m.pitch_direct)):
            self.rl.direct_pitch_n += 1
        if math.isfinite(float(m.throttle_direct)):
            self.rl.direct_throttle_n += 1

    def _ob(self, m: Any) -> None:
        if not self._clock_ready():
            return
        if self._seq is not None and not self._seq.recording():
            return
        stamp = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        now = self._now()
        wall = time.monotonic()
        wall_gap = wall - self._prev_ob_wall if math.isfinite(self._prev_ob_wall) else math.inf
        self._prev_ob_wall = wall
        t_receive = note_observation_receive(self.obs, now, stamp, wall_gap)
        p = m.position_ned_m
        self.obs.append(
            ObsSample(
                t_receive,
                stamp,
                int(m.px4_timestamp_us),
                NAMES[m.mission_state] if m.mission_state < len(NAMES) else "?",
                float(p[0]),
                float(p[1]),
                float(m.height_above_touchdown_m),
                float(m.runway_along_m),
                float(m.runway_cross_m),
            )
        )

    def _vehicle_status(self, m: Any) -> None:
        self._nav_state = int(m.nav_state)
        self._armed = int(m.arming_state) == 2
        self._failsafe = bool(m.failsafe)

    def _land(self, m: Any) -> None:
        self._landed = bool(m.landed)

    def _local(self, m: Any) -> None:
        # Sample on position so the stop hold has a speed and a timestamp.
        if self._nav_state is None or not self._clock_ready():
            return
        if self._seq is not None and not self._seq.recording():
            return
        speed = math.hypot(float(m.vx), float(m.vy))
        self.nav.append(
            NavSample(self._now(), self._nav_state, self._armed, speed, self._landed, self._failsafe)
        )

    def done(self) -> bool:
        if self._seq is not None:
            return self._seq.finished(self.state)
        key = self.state
        if self.mode == "integration" and self.statuses and self.statuses[-1].ready_for_rl:
            key = "LOITER_WAIT_RL_READY"
        return key in DONE[self.mode]

    def poll_reset(self) -> None:
        """After the first short flight disarms, reset once and record the next flight."""
        seq = self._seq
        if seq is None:
            return
        if seq.phase == "resetting":
            if self._reset_future is not None and self._reset_future.done():
                self._finish_reset()
            return
        if not seq.request_reset(self.state):
            return
        # A few sim seconds so the land samples are in the buffer before the snapshot.
        if self._reset_after is None:
            self._reset_after = self._now() + 3.0
            return
        if not self._clock_ready() or self._now() < self._reset_after:
            return
        if self._reset_client is None or not self._reset_client.service_is_ready():
            return
        seq.on_reset_sent(self.statuses, self.obs, self.nav)
        self.statuses.clear()
        self.obs.clear()
        self.nav.clear()
        self.rl = RlEvidence()
        self._reset_future = self._reset_client.call_async(Trigger.Request())

    def _finish_reset(self) -> None:
        seq = self._seq
        if seq is None:
            return
        future = self._reset_future
        self._reset_future = None
        resp = future.result() if future is not None else None
        message = str(resp.message) if resp is not None else "FAILED"
        ok = resp is not None and bool(resp.success) and message == "ready"
        seq.on_reset_result(ok, message)
        self.statuses.clear()
        self.obs.clear()
        self.nav.clear()
        self.rl = RlEvidence()
        self.state = ""


def main() -> int:
    mode = os.environ.get("E2E_MODE", "nominal")
    timeout = float(os.environ.get("E2E_TIMEOUT_S", "900"))
    cfg = yaml.safe_load(Path(os.environ.get("MISSION_CONFIG", "/config/mission.yaml")).read_text())
    run_dir = Path(os.environ.get("ARTIFACTS_DIR", "/artifacts")) / os.environ.get("RUN_ID", "manual")
    rclpy.init()
    node = Grader(mode)
    # E2E_TIMEOUT_S is a CI budget, so it stays on the wall clock.
    t0 = time.monotonic()
    settle_until: float | None = None
    timed_out = False
    while rclpy.ok():
        rclpy.spin_once(node, timeout_sec=0.2)
        node.poll_reset()
        if node.done() and settle_until is None:
            # The settle window is flight time: node clock (sim when USE_SIM_TIME).
            settle_until = node._now() + (20.0 if mode == "integration" else 3.0)  # collect loiter samples
        if settle_until is not None and node._now() > settle_until:
            break
        if time.monotonic() - t0 > timeout:
            timed_out = True
            break
    gs_file = run_dir / "ground_setup.json"
    gs_ok = json.loads(gs_file.read_text()).get("ok") if gs_file.exists() else None
    alt_cfg = float(os.environ.get("MISSION_CFG__LOITER__ALT_AGL_M", cfg["loiter"]["alt_agl_m"]))
    rad_cfg = float(os.environ.get("MISSION_CFG__LOITER__RADIUS_M", cfg["loiter"]["radius_m"]))
    demo = cfg.get("demo") or {}
    if mode == "short":
        short = cfg["short"]
        glide_deg = float(cfg["landing_target"]["glide_slope_deg"])
        alt = float(short["alt_agl_m"])
        glide_m = alt / math.tan(math.radians(glide_deg))
        sep = float(short["wp_separation_m"])
        # Touchdown-relative: WP1 is one leg plus the final, WP2 is the final.
        waypoints = [(sep + glide_m, alt), (glide_m, alt)]
    else:
        waypoints = [
            (float(demo.get("wp1_distance_m", 700.0)), float(demo.get("wp1_alt_agl_m", 40.0))),
            (float(demo.get("wp2_distance_m", 320.0)), float(demo.get("wp2_alt_agl_m", 30.0))),
        ]
    hold_s = float(demo.get("loiter_hold_s", 10.0))
    tol = Tolerances.from_env()
    if mode == "short":
        seq = node._seq
        assert seq is not None
        if seq.phase == "resetting" and not seq.note:
            seq.note = "training reset was not acknowledged"
        if seq.phase == "failed" and not seq.flights and node.statuses:
            seq.flights.append((list(node.statuses), list(node.obs), list(node.nav)))
        if seq.phase == "second":
            seq.capture_second(node.statuses, node.obs, node.nav)
        res = grade_short_pair(seq.flights, rad_cfg, alt_cfg, gs_ok, tol, waypoints=waypoints)
        if seq.note:
            res.passed = False
            res.notes.append(seq.note)
            res.checks["reset_ready"] = False
        else:
            res.checks["reset_ready"] = len(seq.flights) == 2
            res.passed = bool(res.passed and res.checks["reset_ready"])
        for flight, t_takeoff in node._wall_takeoff.items():
            t_disarm = node._wall_disarm.get(flight)
            duration = res.metrics.get(f"flight{flight}_flight_duration_s")
            if t_disarm is not None and t_disarm > t_takeoff and isinstance(duration, int | float):
                res.metrics[f"flight{flight}_speed_factor"] = float(duration) / (t_disarm - t_takeoff)
        if "flight2_speed_factor" in res.metrics:
            res.metrics["speed_factor"] = res.metrics["flight2_speed_factor"]
    else:
        res = grade(
            mode,
            node.statuses,
            node.obs,
            rad_cfg,
            alt_cfg,
            gs_ok,
            tol,
            waypoints=waypoints,
            loiter_hold_s=hold_s,
            nav=node.nav,
            # rl_land is flown by rl_service: grade the whole RL pipeline too.
            rl=node.rl if mode == "rl_land" else None,
        )
    if timed_out and mode != "failure":
        res.passed = False
        res.notes.append(f"timeout after {timeout:.0f} s in state {node.state}")
    out = asdict(res) | {
        "timed_out": timed_out,
        "final_state": node.state,
        "obs_count": len(node.obs),
        "status_count": len(node.statuses),
    }
    grade_path = run_dir / f"grade_{mode}.json"
    try:
        # Same host directory as the mission log. A permission error must not
        # discard a finished grade; the JSON is printed on stdout either way.
        run_dir.mkdir(parents=True, exist_ok=True)
        grade_path.write_text(json.dumps(out, indent=2, default=str))
    except OSError as exc:
        print(f"e2e_grader warning: cannot write {grade_path}: {exc}", file=sys.stderr)
    print(json.dumps(out, default=str))
    node.destroy_node()
    rclpy.shutdown()
    if timed_out and not res.passed:
        return 3
    return 0 if res.passed else 1


if __name__ == "__main__":
    sys.exit(main())
