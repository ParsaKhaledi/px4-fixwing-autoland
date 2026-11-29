"""Topic names (PX4 v1.18 versioned suffixes) and MAVLink param decoding."""

import struct

import pytest

from mission_service import topics
from mission_service.mavlink_link import MavlinkError, MavlinkLink, decode_param_value

pytestmark = pytest.mark.unit


def test_versioned_px4_topics_have_suffix():
    # MESSAGE_VERSION in PX4 / px4_msgs v1.18.0
    assert topics.VEHICLE_STATUS.endswith("vehicle_status_v4")
    assert topics.VEHICLE_LOCAL_POSITION.endswith("vehicle_local_position_v1")
    assert topics.HOME_POSITION.endswith("home_position_v1")
    assert topics.AIRSPEED_VALIDATED.endswith("airspeed_validated_v1")
    assert topics.VEHICLE_COMMAND_ACK.endswith("vehicle_command_ack_v1")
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


class _Home:
    def __init__(self, lat: int, lon: int, alt: int) -> None:
        self.latitude = lat
        self.longitude = lon
        self.altitude = alt


class _FakeMav:
    def __init__(self) -> None:
        self.sent: tuple[object, ...] = ()

    def command_long_send(self, *args: object) -> None:
        self.sent = args


class _FakeConn:
    def __init__(self, msg: _Home | None) -> None:
        self.mav = _FakeMav()
        self.msg = msg

    def recv_match(self, **kwargs: object) -> _Home | None:
        assert kwargs["type"] == "HOME_POSITION"
        return self.msg


def test_read_home_decodes_deg_e7_and_mm():
    link = MavlinkLink("udpout:px4:14580")
    link.conn = _FakeConn(_Home(473977420, 85455940, 488000))
    lat, lon, alt = link.read_home(timeout_s=1.0)
    assert lat == pytest.approx(47.397742)
    assert lon == pytest.approx(8.545594)
    assert alt == pytest.approx(488.0)
    assert link.conn.mav.sent[2] == 512  # MAV_CMD_REQUEST_MESSAGE
    assert link.conn.mav.sent[4] == 242  # HOME_POSITION


def test_read_home_times_out_when_px4_does_not_answer():
    link = MavlinkLink("udpout:px4:14580")
    link.conn = _FakeConn(None)
    with pytest.raises(MavlinkError, match="HOME_POSITION"):
        link.read_home(timeout_s=0.0)


def test_decode_param_value_bytewise_int_and_float():
    as_float = struct.unpack("<f", struct.pack("<i", 7))[0]
    assert decode_param_value(as_float, 6) == 7.0  # MAV_PARAM_TYPE_INT32
    neg = struct.unpack("<f", struct.pack("<i", -1062731775))[0]
    assert decode_param_value(neg, 6) == -1062731775.0
    assert decode_param_value(120.0, 9) == 120.0  # MAV_PARAM_TYPE_REAL32
