"""Topic names (PX4 v1.18 versioned suffixes) and MAVLink param decoding."""

import struct

import pytest

from mission_service import topics
from mission_service.landing_pattern import MissionItem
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


class _Param:
    def __init__(self, name: str, value: float, param_type: int) -> None:
        self.param_id = name
        self.param_value = value
        self.param_type = param_type


class _ListMav:
    def __init__(self) -> None:
        self.calls = 0

    def param_request_list_send(self, target_system: int, target_component: int) -> None:
        self.calls += 1
        self.target = (target_system, target_component)


class _ListConn:
    def __init__(self, msgs: list[_Param]) -> None:
        self.mav = _ListMav()
        self._msgs = list(msgs)

    def recv_match(self, **kwargs: object) -> _Param | None:
        assert kwargs["type"] == "PARAM_VALUE"
        if self._msgs:
            return self._msgs.pop(0)
        return None


def test_read_params_uses_one_list_request():
    packed = struct.unpack("<f", struct.pack("<i", 7))[0]
    conn = _ListConn(
        [
            _Param("EKF2_GPS_CTRL", packed, 6),
            _Param("NOT_REQUESTED", 1.0, 9),
            _Param("FW_AIRSPD_TRIM", 15.0, 9),
        ]
    )
    link = MavlinkLink("udpout:px4:14580")
    link.conn = conn
    values = link.read_params(["FW_AIRSPD_TRIM", "EKF2_GPS_CTRL", "MISSING"], attempts=1, timeout_s=0.05)
    assert conn.mav.calls == 1
    assert values["EKF2_GPS_CTRL"] == 7.0
    assert values["FW_AIRSPD_TRIM"] == 15.0
    assert values["MISSING"] is None


class _MavMsg:
    def __init__(self, kind: str, **fields: object) -> None:
        self._kind = kind
        for key, value in fields.items():
            setattr(self, key, value)

    def get_type(self) -> str:
        return self._kind


class _UploadMav:
    def __init__(self) -> None:
        self.items: list[tuple[object, ...]] = []
        self.set_current: list[int] = []

    def mission_count_send(self, *_a: object) -> None:
        return None

    def mission_item_int_send(self, *args: object) -> None:
        self.items.append(args)

    def mission_set_current_send(self, _sys: int, _comp: int, seq: int) -> None:
        self.set_current.append(seq)


class _UploadConn:
    def __init__(self, current_seqs: list[int]) -> None:
        self.mav = _UploadMav()
        self._req = 0
        self._current = list(current_seqs)

    def recv_match(self, **kwargs: object) -> _MavMsg | None:
        if kwargs.get("type") == "MISSION_CURRENT":
            if not self._current:
                return None
            return _MavMsg("MISSION_CURRENT", seq=self._current.pop(0))
        if self._req < 2:
            msg = _MavMsg("MISSION_REQUEST_INT", seq=self._req)
            self._req += 1
            return msg
        return _MavMsg("MISSION_ACK", type=0)


def _two_items() -> list[MissionItem]:
    return [
        MissionItem(0, 16, 47.0, 8.0, 30.0),
        MissionItem(1, 21, 47.0, 8.1, 0.0),
    ]


def test_upload_marks_item_0_current_and_rewinds():
    conn = _UploadConn([4, 0])
    link = MavlinkLink("udpout:px4:14580")
    link.conn = conn
    link.upload_mission(_two_items(), timeout_s=1.0)
    # mission_item_int_send: current is the 6th argument.
    assert conn.mav.items[0][5] == 1
    assert conn.mav.items[1][5] == 0
    assert conn.mav.set_current == [0]


def test_upload_fails_when_px4_keeps_the_landing_item():
    conn = _UploadConn([4, 4])
    link = MavlinkLink("udpout:px4:14580")
    link.conn = conn
    with pytest.raises(MavlinkError, match="current mission item"):
        link.upload_mission(_two_items(), timeout_s=0.05)


def test_decode_param_value_bytewise_int_and_float():
    as_float = struct.unpack("<f", struct.pack("<i", 7))[0]
    assert decode_param_value(as_float, 6) == 7.0  # MAV_PARAM_TYPE_INT32
    neg = struct.unpack("<f", struct.pack("<i", -1062731775))[0]
    assert decode_param_value(neg, 6) == -1062731775.0
    assert decode_param_value(120.0, 9) == 120.0  # MAV_PARAM_TYPE_REAL32
