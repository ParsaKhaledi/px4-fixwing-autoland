"""Sim-time switch shared by every ROS 2 node in this repo.

PX4's ROS 2 guide (v1.18, "ROS, Gazebo and PX4 time synchronization") says the
default wall-clock setup only holds near real time. For any other Gazebo
speed it asks for three things together:

1. Gazebo's ``/clock`` bridged into ROS 2 (the ``clock_bridge`` compose service),
2. ``use_sim_time:=true`` on every node,
3. ``UXRCE_DDS_SYNCT 0`` in the PX4 params (includes/px4_params).

This module is item 2. One env var, ``USE_SIM_TIME``, flips every node at
once. They must flip together: rl_gate compares an RlCommand stamp written by
the RL node with the mission node's clock, so mixed clocks reject every
command as stale.

With sim time on, ``create_timer`` periods, ``get_clock().now()``, the rl_gate
pitch-rate ``dt`` and the grader stop window are all in Gazebo seconds, so a
20 Hz timer stays 20 Hz of sim time at 4x instead of 5 Hz.

No rclpy import at module level, so the unit tests import this on a host
without ROS.
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping
from typing import Any

# Env var read by every node. compose sets it from .env (default true).
ENV_VAR = "USE_SIM_TIME"
# Values that mean "on". Anything else, including unset, is wall clock.
_TRUE = {"1", "true", "yes", "on"}


def use_sim_time_enabled(env: Mapping[str, str] | None = None) -> bool:
    """Return True when ``USE_SIM_TIME`` asks for the ROS ``/clock`` time source.

    ``env`` defaults to ``os.environ``. Unset means wall clock, so a node run
    by hand without the clock bridge does not sit at time 0 forever.
    """
    source = os.environ if env is None else env
    return str(source.get(ENV_VAR, "")).strip().lower() in _TRUE


def sim_time_overrides(env: Mapping[str, str] | None = None) -> list[Any]:
    """``parameter_overrides`` for ``rclpy.node.Node`` that set ``use_sim_time``.

    Returns an empty list when sim time is off, so the node keeps the
    default wall clock. rclpy is imported here, inside the ROS container.
    """
    if not use_sim_time_enabled(env):
        return []
    from rclpy.parameter import Parameter  # type: ignore[import-not-found]

    return [Parameter("use_sim_time", Parameter.Type.BOOL, True)]


def replayed_sim_tick(
    prev_sim_s: float,
    now_s: float,
    prev_wall_s: float,
    wall_s: float,
    period_s: float,
) -> bool:
    """True when this timer fire is a missed period, not the live sim clock.

    After a process misses ``/clock``, a sim-time timer fires once per overdue
    period before it sees the time the other nodes already have. Those
    callbacks stamp commands and observations in the past: on the ``13b3df0``
    e2e-rl run the stamps stepped by 50 ms, ages reached 1.808 s, and the
    whole burst shared one wall-clock instant. The callback that jumps more
    than one period is the live clock. Publish that one.

    A steady 20 Hz tick is not a replay. At 1x the wall gap is about one
    period; at 4x it is about a quarter of that. A replay is either the first
    overdue fire (a long wall gap, one period of sim time) or the rest of the
    drain (almost no wall time between fires).
    """
    if period_s <= 0:
        return False
    if not all(math.isfinite(v) for v in (prev_sim_s, now_s, prev_wall_s, wall_s)):
        return False
    d_sim = now_s - prev_sim_s
    d_wall = wall_s - prev_wall_s
    if d_sim <= 0 or d_wall < 0:
        return False
    if d_sim > period_s * 1.5:
        return False
    if d_wall < 0.004:
        return True
    return d_wall > 0.10
