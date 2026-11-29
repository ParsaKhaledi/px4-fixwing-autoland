#!/usr/bin/env python3
"""Docker healthcheck for the clock_bridge service.

Healthy = one ``rosgraph_msgs/Clock`` message arrives on ROS 2 ``/clock``
within CLOCK_HEALTH_WAIT_S seconds (default 8), and its time is non-zero.
That proves the whole path Gazebo -> gz-transport -> ros_gz_bridge -> DDS.
A plain rclpy subscriber is used instead of ``ros2 topic echo``: the CLI
starts the ros2 daemon and costs several seconds of Python start-up on a
busy CI runner, which can eat the whole healthcheck budget.
The reason for a failure goes to stderr, which ``docker inspect`` keeps in
``.State.Health.Log`` (scripts/ci_rl_land_spike.sh prints it).
"""

import os
import sys
import time

import rclpy  # type: ignore[import-not-found]
from rclpy.qos import qos_profile_sensor_data  # type: ignore[import-not-found]
from rosgraph_msgs.msg import Clock  # type: ignore[import-not-found]

wait_s = float(os.environ.get("CLOCK_HEALTH_WAIT_S", "8"))
rclpy.init()
node = rclpy.create_node("clock_healthcheck")
got: list[float] = []
# Best-effort subscriber matches a reliable or best-effort publisher.
node.create_subscription(
    Clock, "/clock", lambda m: got.append(m.clock.sec + m.clock.nanosec * 1e-9), qos_profile_sensor_data
)
deadline = time.monotonic() + wait_s
while not got and time.monotonic() < deadline:
    rclpy.spin_once(node, timeout_sec=0.2)
pubs = node.count_publishers("/clock")
node.destroy_node()
rclpy.shutdown()
if not got:
    print(f"no /clock message in {wait_s:.0f}s; /clock publishers seen: {pubs}", file=sys.stderr)
    sys.exit(1)
if got[0] <= 0.0:
    print(f"/clock is {got[0]} (sim not running)", file=sys.stderr)
    sys.exit(1)
print(f"/clock ok t={got[0]:.2f}s publishers={pubs}")
sys.exit(0)
