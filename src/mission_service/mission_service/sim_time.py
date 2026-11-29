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
