"""MAVLink side channel (pymavlink): param read-back and landing-pattern upload.

uXRCE-DDS in PX4 v1.18 exposes neither the parameter protocol nor the mission
protocol, so these ground tasks use MAVLink on PX4's SITL "onboard" link
(UDP 14580 in the PX4 container). Home altitude is requested here too: PX4
publishes ``home_position`` once, often before the DDS writer exists, so a
late subscriber never sees it. Everything in flight uses ROS 2 / uXRCE-DDS.

PX4 replies to the address of the first packet it receives on that link, so we
connect with ``udpout:<px4 host>:14580`` and send heartbeats first.
"""

from __future__ import annotations

import math
import struct
import time
from collections.abc import Iterable
from typing import Any

from .landing_pattern import MissionItem
from .logging_setup import event, get_logger

log = get_logger("mavlink")

# MAV_PARAM_TYPE values that PX4 transmits "bytewise" inside the float field.
_INT_PARAM_TYPES = {1, 2, 3, 4, 5, 6}  # UINT8..INT32


class MavlinkError(RuntimeError):
    """Raised when PX4 does not answer or rejects a request."""


def decode_param_value(value: float, param_type: int) -> float:
    """Decode PARAM_VALUE.param_value (PX4 uses MAV_PROTOCOL_CAPABILITY_PARAM_ENCODE_BYTEWISE)."""
    if param_type in _INT_PARAM_TYPES:
        return float(struct.unpack("<i", struct.pack("<f", value))[0])
    return float(value)


class MavlinkLink:
    """Minimal synchronous MAVLink client for the ground setup steps."""

    def __init__(
        self,
        url: str,
        source_system: int = 245,
        source_component: int = 191,
        target_system: int = 1,
        target_component: int = 1,
    ) -> None:
        self.url = url
        self.source_system = source_system
        self.source_component = source_component
        self.target_system = target_system
        self.target_component = target_component
        self.conn: Any = None

    def connect(self, timeout_s: float = 60.0) -> None:
        """Open the link and wait for a PX4 heartbeat (sending ours meanwhile)."""
        from pymavlink import mavutil  # imported lazily: unit tests do not need it

        self.conn = mavutil.mavlink_connection(
            self.url, source_system=self.source_system, source_component=self.source_component
        )
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            # MAV_TYPE_ONBOARD_CONTROLLER (18) so PX4 does not treat us as a GCS.
            self.conn.mav.heartbeat_send(18, 8, 0, 0, 0)
            msg = self.conn.recv_match(type="HEARTBEAT", blocking=True, timeout=1.0)
            if msg is not None and msg.get_srcSystem() == self.target_system:
                event(log, "mavlink_connected", url=self.url, sysid=msg.get_srcSystem())
                return
        raise MavlinkError(f"no PX4 heartbeat on {self.url} within {timeout_s:.0f} s")

    def read_params(self, names: Iterable[str], attempts: int = 2, timeout_s: float = 3.0) -> dict[str, float | None]:
        """Read parameters by name; missing ones map to None.

        One ``PARAM_REQUEST_LIST`` per attempt, not a round trip per name.
        The call returns as soon as every requested name has arrived.
        """
        assert self.conn is not None, "connect() first"
        wanted = list(names)
        out: dict[str, float | None] = dict.fromkeys(wanted)
        need = set(wanted)
        for _ in range(attempts):
            if not need:
                break
            self.conn.mav.param_request_list_send(self.target_system, self.target_component)
            seen: set[str] = set()
            deadline = time.monotonic() + timeout_s
            while time.monotonic() < deadline and need - seen:
                msg = self.conn.recv_match(type="PARAM_VALUE", blocking=True, timeout=0.2)
                if msg is None:
                    continue
                pid = msg.param_id if isinstance(msg.param_id, str) else msg.param_id.decode()
                pid = pid.rstrip("\x00")
                if pid not in need or pid in seen:
                    continue
                out[pid] = decode_param_value(msg.param_value, msg.param_type)
                seen.add(pid)
            need -= seen
        for name, value in out.items():
            event(log, "param_readback", name=name, value=value)
        return out

    def read_home(self, timeout_s: float = 5.0) -> tuple[float, float, float]:
        """Ask PX4 for HOME_POSITION. Returns lat deg, lon deg, alt AMSL m."""
        assert self.conn is not None, "connect() first"
        # MAV_CMD_REQUEST_MESSAGE = 512, MAVLINK_MSG_ID_HOME_POSITION = 242.
        self.conn.mav.command_long_send(self.target_system, self.target_component, 512, 0, 242, 0, 0, 0, 0, 0, 0)
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            msg = self.conn.recv_match(type="HOME_POSITION", blocking=True, timeout=0.5)
            if msg is None:
                continue
            lat = float(msg.latitude) * 1e-7
            lon = float(msg.longitude) * 1e-7
            alt = float(msg.altitude) * 1e-3
            if all(math.isfinite(v) for v in (lat, lon, alt)):
                event(log, "home_from_mavlink", lat=lat, lon=lon, alt_amsl_m=alt)
                return lat, lon, alt
        raise MavlinkError(f"no HOME_POSITION on {self.url} within {timeout_s:.0f} s")

    def upload_mission(self, items: list[MissionItem], timeout_s: float = 10.0) -> None:
        """Upload ``items`` and leave PX4's current item at seq 0.

        v1.18 stores ``current_seq = -1`` when every item is uploaded with
        current=0, and the navigator then keeps the previous index. A
        restarted SITL still has the finished landing item in dataman, so
        the next flight starts on ``NAV_LAND``. Command 224 is unsupported
        here; ``MISSION_SET_CURRENT`` is the rewind.
        """
        assert self.conn is not None, "connect() first"
        mav = self.conn.mav
        mav.mission_count_send(self.target_system, self.target_component, len(items), 0)
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            msg = self.conn.recv_match(
                type=["MISSION_REQUEST_INT", "MISSION_REQUEST", "MISSION_ACK"], blocking=True, timeout=1.0
            )
            if msg is None:
                continue
            if msg.get_type() == "MISSION_ACK":
                if msg.type != 0:  # MAV_MISSION_ACCEPTED
                    raise MavlinkError(f"mission upload rejected, MAV_MISSION_RESULT={msg.type}")
                event(log, "mission_uploaded", items=len(items))
                self._rewind_to_item_0(timeout_s)
                return
            it = items[msg.seq]
            mav.mission_item_int_send(
                self.target_system,
                self.target_component,
                it.seq,
                it.frame,
                it.command,
                1 if it.seq == 0 else 0,
                1,
                it.param1,
                it.param2,
                it.param3,
                it.param4 if math.isfinite(it.param4) else float("nan"),
                round(it.lat_deg * 1e7),
                round(it.lon_deg * 1e7),
                float(it.alt_amsl_m),
                0,
            )
        raise MavlinkError("mission upload timed out")

    def _rewind_to_item_0(self, timeout_s: float) -> None:
        """Set the current mission item to 0 and wait until PX4 says so.

        A matching mission CRC skips the upload's index update, so the
        current flag on item 0 is not enough by itself.
        """
        assert self.conn is not None, "connect() first"
        self.conn.mav.mission_set_current_send(self.target_system, self.target_component, 0)
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            msg = self.conn.recv_match(type="MISSION_CURRENT", blocking=True, timeout=0.5)
            if msg is not None and int(msg.seq) == 0:
                event(log, "mission_current", seq=0)
                return
        raise MavlinkError("PX4 did not set the current mission item to 0")

    def close(self) -> None:
        if self.conn is not None:
            self.conn.close()
            self.conn = None
