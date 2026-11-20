"""Topic names (PX4 v1.17 versioned suffixes) and MAVLink param decoding."""

import struct

import pytest

from mission_service import topics
from mission_service.mavlink_link import decode_param_value

pytestmark = pytest.mark.unit


def test_versioned_px4_topics_have_suffix():
    # MESSAGE_VERSION = 1 in PX4 v1.17.0 msg/versioned/*.msg
    assert topics.VEHICLE_STATUS.endswith("vehicle_status_v1")
    assert topics.VEHICLE_LOCAL_POSITION.endswith("vehicle_local_position_v1")
    assert topics.HOME_POSITION.endswith("home_position_v1")
    assert topics.AIRSPEED_VALIDATED.endswith("airspeed_validated_v1")
    # version 0 -> no suffix
    for t in (
        topics.VEHICLE_GLOBAL_POSITION,
        topics.VEHICLE_ATTITUDE,
        topics.VEHICLE_COMMAND,
        topics.FW_LATERAL_SETPOINT,
        topics.FW_LONGITUDINAL_SETPOINT,
        topics.OFFBOARD_CONTROL_MODE,
    ):
        assert "_v" not in t.rsplit("/", 1)[-1]


def test_rl_topics():
    assert topics.RL_COMMAND == "/rl_landing/command"
    assert topics.RL_OBSERVATION == "/rl_landing/observation"


def test_decode_param_value_bytewise_int_and_float():
    as_float = struct.unpack("<f", struct.pack("<i", 7))[0]
    assert decode_param_value(as_float, 6) == 7.0  # MAV_PARAM_TYPE_INT32
    neg = struct.unpack("<f", struct.pack("<i", -1062731775))[0]
    assert decode_param_value(neg, 6) == -1062731775.0
    assert decode_param_value(120.0, 9) == 120.0  # MAV_PARAM_TYPE_REAL32
