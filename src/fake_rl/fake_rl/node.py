"""ROS 2 wrapper around :class:`fake_rl.brain.FakeRlBrain`.

Env: ``FAKE_RL_SCENARIO`` (see brain.py), ``FAKE_RL_RATE_HZ`` (default 20),
``FAKE_RL_DROPOUT_AFTER_S`` (default 15), ``FAKE_RL_TAKEOVER_DELAY_S`` (default 0).
"""

from __future__ import annotations

import math
import os
import sys
import time
from typing import Any

import rclpy  # type: ignore[import-not-found]
from rclpy.executors import ExternalShutdownException  # type: ignore[import-not-found]
from rclpy.node import Node  # type: ignore[import-not-found]
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy  # type: ignore[import-not-found]

from mission_service.sim_time import replayed_sim_tick, sim_time_overrides
from rl_landing_interfaces.msg import RlCommand, RlObservation, RlRequest, RlStatus  # type: ignore[import-not-found]

from .brain import FakeRlBrain, ObsView, StatusView

QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=10,
)


class FakeRlNode(Node):  # type: ignore[misc]
    def __init__(self) -> None:
        # Same clock as mission_service, or rl_gate sees every command as stale.
        super().__init__("fake_rl", parameter_overrides=sim_time_overrides())
        scenario = os.environ.get("FAKE_RL_SCENARIO", "nominal")
        self.brain = FakeRlBrain(
            scenario,
            dropout_after_s=float(os.environ.get("FAKE_RL_DROPOUT_AFTER_S", "15")),
            takeover_delay_s=float(os.environ.get("FAKE_RL_TAKEOVER_DELAY_S", "0")),
            name=f"fake_rl:{scenario}",
        )
        self.create_subscription(RlStatus, "/rl_landing/status", self._on_status, QOS)
        self.create_subscription(RlObservation, "/rl_landing/observation", self._on_obs, QOS)
        self.pub_cmd = self.create_publisher(RlCommand, "/rl_landing/command", QOS)
        self.pub_req = self.create_publisher(RlRequest, "/rl_landing/request", QOS)
        self._rate_hz = float(os.environ.get("FAKE_RL_RATE_HZ", "20"))
        self._period_s = 1.0 / self._rate_hz
        self._prev_sim = math.nan
        self._prev_wall = math.nan
        self.create_timer(self._period_s, self._tick)
        self.get_logger().info(f"fake RL started, scenario={scenario}")

    def _now(self) -> float:
        return self.get_clock().now().nanoseconds * 1e-9

    def _on_status(self, m: Any) -> None:
        self.brain.on_status(StatusView(int(m.state), str(m.session_id), bool(m.ready_for_rl), bool(m.rl_in_control)))

    def _on_obs(self, m: Any) -> None:
        self.brain.on_observation(
            ObsView(
                int(m.seq),
                m.runway_along_m,
                m.runway_cross_m,
                m.height_above_touchdown_m,
                m.course_rad,
                m.runway_heading_rad,
                m.gate_along_m,
                m.gate_height_m,
            )
        )

    def _tick(self) -> None:
        now = self._now()
        wall = time.monotonic()
        replayed = math.isfinite(self._prev_sim) and replayed_sim_tick(
            self._prev_sim, now, self._prev_wall, wall, self._period_s
        )
        self._prev_sim = now
        self._prev_wall = wall
        # Same catch-up drop as rl_service: do not stamp past periods after a
        # /clock jump (those age out as STALE in the mission gate).
        if now <= 0.0 or replayed:
            return
        req, cmd = self.brain.tick(now)
        if req is not None:
            r = RlRequest()
            r.header.stamp = self.get_clock().now().to_msg()
            r.request, r.session_id, r.rl_name = req.request, req.session_id, self.brain.name
            self.pub_req.publish(r)
            self.get_logger().info(f"request {req.request} session {req.session_id}")
        if cmd is not None:
            c = RlCommand()
            sec = int(cmd.stamp_s)
            c.header.stamp.sec, c.header.stamp.nanosec = sec, int((cmd.stamp_s - sec) * 1e9)
            c.header.frame_id = "touchdown_ned"
            c.seq, c.obs_seq, c.session_id = cmd.seq, cmd.obs_seq, cmd.session_id
            c.course_rad, c.airspeed_direction_rad = float(cmd.course_rad), float(cmd.airspeed_direction_rad)
            c.lateral_accel_mps2, c.altitude_m = float(cmd.lateral_accel_mps2), float(cmd.altitude_m)
            c.height_rate_mps, c.equivalent_airspeed_mps = (
                float(cmd.height_rate_mps),
                float(cmd.equivalent_airspeed_mps),
            )
            # The fake air policy does not fly pitch. NaN keeps the gate off that path.
            c.pitch_rad = float("nan")
            # No direct throttle either. NaN, not the ROS default 0.0.
            c.throttle = float("nan")
            self.pub_cmd.publish(c)


def main(argv: list[str] | None = None) -> int:
    rclpy.init(args=argv)
    node = FakeRlNode()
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
