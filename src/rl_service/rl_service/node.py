"""ROS 2 node of the RL landing service (``rl_service_node``).

Startup: load the policy artifact (``RL_POLICY_DIR``, default the packaged
``policies/baseline_v1``), verify its SHA-256, refuse unapproved PPO weights,
log ``policy_loaded``. A load failure exits with code 2 before any topic is
touched: nothing flies an unverified policy.

Loop: a ``RL_RATE_HZ`` timer (default 20 Hz, sim time with ``USE_SIM_TIME``)
calls :meth:`RlClient.tick`, publishes handshake requests on
``/rl_landing/request`` and commands on ``/rl_landing/command``. The mission
gates them and forwards them to PX4 in Offboard.

Env: ``RL_POLICY_DIR``, ``RL_APPROVALS_FILE`` (default ``<dir>/APPROVED.json``),
``RL_RATE_HZ``, ``ARTIFACTS_DIR`` + ``RUN_ID`` (``rl_service.json`` report,
rewritten every 5 s of sim time).
"""

from __future__ import annotations

import json
import math
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

import rclpy  # type: ignore[import-not-found]
from rclpy.executors import ExternalShutdownException  # type: ignore[import-not-found]
from rclpy.node import Node  # type: ignore[import-not-found]
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy  # type: ignore[import-not-found]

from mission_service.sim_time import replayed_sim_tick, sim_time_overrides
from rl_landing_interfaces.msg import RlCommand, RlObservation, RlRequest, RlStatus  # type: ignore[import-not-found]

from .client import RlClient, StatusView
from .loader import LoadedPolicy, PolicyLoadError, load_policy
from .policy import PolicyObservation

QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=10,
)
REPORT_PERIOD_S = 5.0


def default_policy_dir() -> str:
    from ament_index_python.packages import get_package_share_directory  # type: ignore[import-not-found]

    return str(Path(get_package_share_directory("rl_service")) / "policies" / "baseline_v1")


def _log(event: str, **fields: Any) -> None:
    # One JSON line per event, same shape as the mission logs.
    print(json.dumps({"service": "rl_service", "event": event, **fields}, default=str), flush=True)


class RlServiceNode(Node):  # type: ignore[misc]
    def __init__(self, loaded: LoadedPolicy) -> None:
        # Same clock as mission_service, or rl_gate sees every command as stale.
        super().__init__("rl_service", parameter_overrides=sim_time_overrides())
        self.loaded = loaded
        self.client = RlClient(loaded)
        self.create_subscription(RlStatus, "/rl_landing/status", self._on_status, QOS)
        self.create_subscription(RlObservation, "/rl_landing/observation", self._on_obs, QOS)
        self.pub_cmd = self.create_publisher(RlCommand, "/rl_landing/command", QOS)
        self.pub_req = self.create_publisher(RlRequest, "/rl_landing/request", QOS)
        rate = float(os.environ.get("RL_RATE_HZ", "20"))
        self._period_s = 1.0 / rate
        self._prev_sim = math.nan
        self._prev_wall = math.nan
        self.create_timer(self._period_s, self._tick)
        self._last_report_s = -math.inf
        self._last_phase = ""
        self._report_path = (
            Path(os.environ.get("ARTIFACTS_DIR", "/artifacts")) / os.environ.get("RUN_ID", "manual") / "rl_service.json"
        )

    def _now(self) -> float:
        return self.get_clock().now().nanoseconds * 1e-9

    def _on_status(self, m: Any) -> None:
        self.client.on_status(StatusView(int(m.state), str(m.session_id), bool(m.ready_for_rl), bool(m.rl_in_control)))

    def _on_obs(self, m: Any) -> None:
        stamp = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        obs = PolicyObservation(
            seq=int(m.seq),
            stamp_s=stamp,
            mission_state=int(m.mission_state),
            runway_along_m=float(m.runway_along_m),
            runway_cross_m=float(m.runway_cross_m),
            height_m=float(m.height_above_touchdown_m),
            course_rad=float(m.course_rad),
            groundspeed_mps=float(m.groundspeed_mps),
            airspeed_eas_mps=float(m.airspeed_eas_mps),
            pitch_rad=float(m.pitch_rad),
            velocity_down_mps=float(m.velocity_ned_mps[2]),
            runway_heading_rad=float(m.runway_heading_rad),
            gate_along_m=float(m.gate_along_m),
            gate_height_m=float(m.gate_height_m),
        )
        self.client.on_observation(obs, self._now())

    def _tick(self) -> None:
        now = self._now()
        wall = time.monotonic()
        replayed = math.isfinite(self._prev_sim) and replayed_sim_tick(
            self._prev_sim, now, self._prev_wall, wall, self._period_s
        )
        self._prev_sim = now
        self._prev_wall = wall
        if now <= 0.0 or replayed:
            # /clock not here yet, or this fire is a missed period whose
            # stamp is already behind the mission. The tick that jumps to
            # the live clock is the one that publishes.
            return
        req, cmd = self.client.tick(now)
        if req is not None:
            r = RlRequest()
            r.header.stamp = self.get_clock().now().to_msg()
            r.request, r.session_id, r.rl_name = req.request, req.session_id, self.loaded.label
            self.pub_req.publish(r)
            _log("rl_request", request=req.request, session_id=req.session_id, rl_name=self.loaded.label)
        if cmd is not None:
            a = cmd.action
            c = RlCommand()
            sec = int(cmd.stamp_s)
            c.header.stamp.sec, c.header.stamp.nanosec = sec, int((cmd.stamp_s - sec) * 1e9)
            c.header.frame_id = "touchdown_ned"
            c.seq, c.obs_seq, c.session_id = cmd.seq, cmd.obs_seq, cmd.session_id
            nan = float("nan")
            c.course_rad = float(a.course_rad)
            c.airspeed_direction_rad = nan
            c.lateral_accel_mps2 = nan
            c.altitude_m = float(a.altitude_m)
            c.height_rate_mps = float(a.height_rate_mps)
            c.equivalent_airspeed_mps = float(a.equivalent_airspeed_mps)
            c.pitch_rad = float(a.pitch_rad)
            c.throttle = float(a.throttle)
            self.pub_cmd.publish(c)
            if a.phase != self._last_phase:
                self._last_phase = a.phase
                _log("policy_phase", phase=a.phase, t_s=round(now, 2), seq=cmd.seq, obs_seq=cmd.obs_seq)
        if now - self._last_report_s >= REPORT_PERIOD_S:
            self._last_report_s = now
            self._report(now)

    def _report(self, now: float) -> None:
        stats = self.client.stats.as_dict()
        _log("inference_stats", t_s=round(now, 2), **stats)
        data = {
            "policy": {
                "label": self.loaded.label,
                "name": self.loaded.name,
                "version": self.loaded.version,
                "kind": self.loaded.kind,
                "trained": self.loaded.trained,
                "sha256": self.loaded.sha256,
            },
            "inference": stats,
            "phases": [{"t_s": round(t, 2), "phase": p} for t, p in self.client.phase_log],
            "t_s": round(now, 2),
        }
        # The timer thread is the command publisher. A slow artifact write
        # (the ff52f19 e2e-rl gap opened on this report) must not hold it.
        path = self._report_path
        text = json.dumps(data, indent=2)

        def _write() -> None:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            except OSError as exc:
                _log("report_write_failed", error=str(exc))

        threading.Thread(target=_write, name="rl_service_report", daemon=True).start()


def main(argv: list[str] | None = None) -> int:
    policy_dir = os.environ.get("RL_POLICY_DIR") or default_policy_dir()
    approvals = os.environ.get("RL_APPROVALS_FILE") or None
    try:
        loaded = load_policy(policy_dir, approvals)
    except PolicyLoadError as exc:
        _log("policy_load_failed", policy_dir=policy_dir, error=str(exc))
        return 2
    _log(
        "policy_loaded",
        policy_dir=policy_dir,
        label=loaded.label,
        kind=loaded.kind,
        version=loaded.version,
        trained=loaded.trained,
        sha256=loaded.sha256,
    )
    rclpy.init(args=argv)
    node = RlServiceNode(loaded)
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
