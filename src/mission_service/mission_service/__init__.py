"""Mission service for the PX4 fixed-wing RL landing simulation.

The package is split so that everything except ``node.py``, ``px4_bridge.py`` and
``mavlink_link.py`` is plain Python with no ROS 2 or MAVLink dependency. That keeps
the state machine, the RL command gate and the geometry unit-testable on any
machine (CI runs them without ROS installed).
"""

__all__ = ["__version__"]

# Single source of truth for the package version (also used in logs and status).
__version__ = "0.1.0"
