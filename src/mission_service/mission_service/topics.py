"""ROS 2 topic names (single source of truth, tested in tests/unit/test_topics.py).

PX4 v1.16+ appends ``_v<N>`` to the DDS topic of every message whose
``MESSAGE_VERSION`` is non-zero (``uxrce_dds_client/utilities.hpp``,
``generate_topic_name``). In PX4 / px4_msgs v1.18.0 that applies to
VehicleStatus (version 4), VehicleLocalPosition, HomePosition and
AirspeedValidated (version 1), and VehicleCommandAck (version 1).
If PX4 or px4_msgs is bumped, re-check ``MESSAGE_VERSION`` in ``msg/*.msg``
and update here.
"""

from __future__ import annotations

import os

# Optional namespace prefix (PX4_UXRCE_DDS_NS on the PX4 side); empty by default.
_NS = os.environ.get("PX4_TOPIC_PREFIX", "").rstrip("/")


def _fmu(path: str) -> str:
    return f"{_NS}/fmu/{path}"


# ---- PX4 -> mission service ----
VEHICLE_STATUS = _fmu("out/vehicle_status_v4")
VEHICLE_LOCAL_POSITION = _fmu("out/vehicle_local_position_v1")
VEHICLE_GLOBAL_POSITION = _fmu("out/vehicle_global_position")
VEHICLE_ATTITUDE = _fmu("out/vehicle_attitude")
VEHICLE_ODOMETRY = _fmu("out/vehicle_odometry")
VEHICLE_LAND_DETECTED = _fmu("out/vehicle_land_detected")
HOME_POSITION = _fmu("out/home_position_v1")
AIRSPEED_VALIDATED = _fmu("out/airspeed_validated_v1")
WIND = _fmu("out/wind")
VEHICLE_COMMAND_ACK = _fmu("out/vehicle_command_ack_v1")
# Not in the default uXRCE topic list of this PX4 build. Subscribed anyway so a
# build that does publish them is logged. Neither message is versioned in px4_msgs v1.18.0.
MISSION_RESULT = _fmu("out/mission_result")
POSITION_CONTROLLER_STATUS = _fmu("out/position_controller_status")

# ---- mission service -> PX4 ----
VEHICLE_COMMAND = _fmu("in/vehicle_command")
OFFBOARD_CONTROL_MODE = _fmu("in/offboard_control_mode")
FW_LATERAL_SETPOINT = _fmu("in/fixed_wing_lateral_setpoint")
FW_LONGITUDINAL_SETPOINT = _fmu("in/fixed_wing_longitudinal_setpoint")

# ---- RL interface (this project, docs/rl_interface.md) ----
RL_OBSERVATION = "/rl_landing/observation"
RL_COMMAND = "/rl_landing/command"
RL_STATUS = "/rl_landing/status"
RL_REQUEST = "/rl_landing/request"
RL_LANDING_TARGET = "/rl_landing/landing_target"
