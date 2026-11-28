#!/usr/bin/env python3
"""SITL spike for the RL landing plan, section 1.4.

The six experiments are measurements. This script never fills them in from
memory. If ROS 2 or px4_msgs cannot be imported, it writes a report whose
status is ``not_executed`` and exits 2. A live run that never sees
``vehicle_status`` exits 3 and leaves the measurements null.

Message fields used here were checked against px4_msgs v1.17.0
(``FixedWingLongitudinalSetpoint``, ``LongitudinalControlConfiguration``,
``VehicleLandDetected``) and against PX4 v1.17.0 ``dds_topics.yaml``.
``vehicle_local_position_groundtruth`` is not a DDS topic in that file.
PX4 v1.17.0 ``logged_topics.cpp`` does add it for the SITL board, which is
a compile-time fact, not a measurement of a log from this stack.

Run it only from a machine that can start the headless stack. This file
does not start Docker. See ``docs/plans/rl_land_spike.md``.
"""

from __future__ import annotations

import argparse
import importlib
import json
import math
import sys
from pathlib import Path
from typing import Any

# Topic strings that mission_service.topics does not publish yet.
# PX4 v1.17.0 dds_topics.yaml subscriptions, MESSAGE_VERSION 0 (no _v1).
LONGITUDINAL_CONTROL_CONFIGURATION = "/fmu/in/longitudinal_control_configuration"
LATERAL_CONTROL_CONFIGURATION = "/fmu/in/lateral_control_configuration"

# Plan flare band, used only as the limit we ask PX4 to enforce.
PITCH_LIMIT_RAD = math.radians(12.0)
THROTTLE_LIMIT = 0.30
# Commanded pitch is past that limit on purpose, so a clamp is visible.
PITCH_COMMAND_RAD = math.radians(28.0)
# COAST_SPEED_MPS is the "stopped" threshold from the plan, not a result.
STOP_SPEED_MPS = 0.2
# PX4 commander: a negative COM_DISARM_LAND disables the landing timeout.
DISARM_COMMAND = 400  # MAV_CMD_COMPONENT_ARM_DISARM
NAV_STATE_OFFBOARD = 14

EXPERIMENTS = (
    "offboard_direct_setpoints",
    "ground_throttle",
    "com_disarm_land",
    "land_detector_flags",
    "coast_distance",
    "groundtruth_ulog",
)


def ros_imports_ok() -> tuple[bool, str]:
    """Return whether rclpy and px4_msgs import, and the first error text."""
    missing: list[str] = []
    for name in ("rclpy", "px4_msgs.msg"):
        try:
            importlib.import_module(name)
        except ImportError as exc:
            missing.append(f"{name}: {exc}")
    if missing:
        return False, "; ".join(missing)
    return True, ""


def not_executed_report(reason: str) -> dict[str, Any]:
    """A report with no numbers. ``measurements`` stays null on every row."""
    experiments = {name: {"status": "not_executed", "measurements": None, "note": reason} for name in EXPERIMENTS}
    return {
        "status": "not_executed",
        "reason": reason,
        "experiments": experiments,
    }


def pitch_rad_from_quaternion(w: float, x: float, y: float, z: float) -> float:
    """Pitch of a PX4 attitude quaternion (w, x, y, z), radians, nose up positive."""
    # Standard aerospace extraction. Identity is 0. A pure +pitch about y
    # (w=cos(a/2), y=sin(a/2)) comes back as a.
    sine = 2.0 * (w * y - z * x)
    sine = max(-1.0, min(1.0, sine))
    return math.asin(sine)


def ulog_contains_groundtruth(blob: bytes) -> bool:
    """True when the ulog bytes contain the ground-truth topic name.

    This is a string search, not a parsed ulog. A false negative is possible
    if a future logger compresses the name. A hit only means the name is in
    the file.
    """
    return b"vehicle_local_position_groundtruth" in blob


def _finite(value: Any) -> float | None:
    if isinstance(value, int | float) and math.isfinite(float(value)):
        return float(value)
    return None


def _speed(sample: dict[str, Any]) -> float | None:
    speed = _finite(sample.get("groundspeed_mps"))
    if speed is not None:
        return speed
    vx = _finite(sample.get("vx_mps"))
    vy = _finite(sample.get("vy_mps"))
    if vx is None or vy is None:
        return None
    return math.hypot(vx, vy)


def reduce_samples(samples: list[dict[str, Any]]) -> dict[str, Any]:
    """Turn recorded samples into the six experiment measurements.

    Missing data stays None. This function does not invent a coast, a
    throttle response, or a land-flag time.
    """
    out: dict[str, Any] = {
        "sample_count": len(samples),
        "saw_vehicle_status": any(s.get("nav_state") is not None for s in samples),
        "saw_offboard": any(s.get("nav_state") == NAV_STATE_OFFBOARD for s in samples),
        "pitch_limit_rad": PITCH_LIMIT_RAD,
        "pitch_command_rad": PITCH_COMMAND_RAD,
        "max_measured_pitch_rad": None,
        "pitch_stayed_within_limit": None,
        "throttle_low_mean_mps": None,
        "throttle_high_mean_mps": None,
        "throttle_speed_delta_mps": None,
        "stayed_armed_5s_after_landed": None,
        "disarm_observed": None,
        "first_ground_contact_t_s": None,
        "first_maybe_landed_t_s": None,
        "first_landed_t_s": None,
        "ground_contact_ever": False,
        "touchdown_speed_mps": None,
        "coast_distance_m": None,
        "groundtruth_in_ulog": None,
    }
    if not samples:
        return out

    t0 = float(samples[0]["t_s"])
    pitches = [pitch for s in samples if (pitch := _finite(s.get("pitch_rad"))) is not None]
    if pitches:
        out["max_measured_pitch_rad"] = max(abs(p) for p in pitches)
        # 0.05 rad of margin for estimator noise, not a pass/fail of the flight.
        out["pitch_stayed_within_limit"] = out["max_measured_pitch_rad"] <= PITCH_LIMIT_RAD + 0.05

    for key, flag in (
        ("first_ground_contact_t_s", "ground_contact"),
        ("first_maybe_landed_t_s", "maybe_landed"),
        ("first_landed_t_s", "landed"),
    ):
        for sample in samples:
            if sample.get(flag) is True:
                out[key] = float(sample["t_s"]) - t0
                break
    out["ground_contact_ever"] = out["first_ground_contact_t_s"] is not None

    contact = next((s for s in samples if s.get("ground_contact") is True), None)
    if contact is not None and _speed(contact) is not None:
        out["touchdown_speed_mps"] = _speed(contact)
        cx = _finite(contact.get("x_m"))
        cy = _finite(contact.get("y_m"))
        if cx is not None and cy is not None:
            for sample in samples:
                if float(sample["t_s"]) < float(contact["t_s"]):
                    continue
                speed = _speed(sample)
                sx = _finite(sample.get("x_m"))
                sy = _finite(sample.get("y_m"))
                if speed is None or speed >= STOP_SPEED_MPS or sx is None or sy is None:
                    continue
                out["coast_distance_m"] = math.hypot(sx - cx, sy - cy)
                break

    low: list[float] = []
    high: list[float] = []
    for sample in samples:
        if sample.get("landed") is not True:
            continue
        speed = _speed(sample)
        throttle = _finite(sample.get("throttle_cmd"))
        if speed is None or throttle is None:
            continue
        if throttle <= 0.05:
            low.append(speed)
        elif throttle >= 0.2:
            high.append(speed)
    if len(low) >= 2 and len(high) >= 2:
        out["throttle_low_mean_mps"] = sum(low) / len(low)
        out["throttle_high_mean_mps"] = sum(high) / len(high)
        out["throttle_speed_delta_mps"] = out["throttle_high_mean_mps"] - out["throttle_low_mean_mps"]

    landed_t = out["first_landed_t_s"]
    if landed_t is not None:
        window = [s for s in samples if float(s["t_s"]) - t0 >= landed_t]
        armed_flags = [s.get("armed") for s in window if s.get("armed") is not None]
        if armed_flags:
            out["disarm_observed"] = any(flag is False for flag in armed_flags)
            span = float(window[-1]["t_s"]) - float(window[0]["t_s"])
            out["stayed_armed_5s_after_landed"] = span >= 5.0 and all(flag is True for flag in armed_flags)
    return out


def report_from_samples(samples: list[dict[str, Any]], *, ulog_hit: bool | None, note: str) -> dict[str, Any]:
    """Build the public report. Ulog presence is passed in, not guessed."""
    reduced = reduce_samples(samples)
    reduced["groundtruth_in_ulog"] = ulog_hit
    status = "measured" if reduced["saw_vehicle_status"] else "no_vehicle_data"
    experiments = {
        "offboard_direct_setpoints": {
            "status": status,
            "measurements": {
                "saw_offboard": reduced["saw_offboard"],
                "pitch_command_rad": reduced["pitch_command_rad"],
                "pitch_limit_rad": reduced["pitch_limit_rad"],
                "max_measured_pitch_rad": reduced["max_measured_pitch_rad"],
                "pitch_stayed_within_limit": reduced["pitch_stayed_within_limit"],
            },
        },
        "ground_throttle": {
            "status": status,
            "measurements": {
                "throttle_low_mean_mps": reduced["throttle_low_mean_mps"],
                "throttle_high_mean_mps": reduced["throttle_high_mean_mps"],
                "throttle_speed_delta_mps": reduced["throttle_speed_delta_mps"],
            },
        },
        "com_disarm_land": {
            "status": status,
            "measurements": {
                "stayed_armed_5s_after_landed": reduced["stayed_armed_5s_after_landed"],
                "disarm_observed": reduced["disarm_observed"],
            },
        },
        "land_detector_flags": {
            "status": status,
            "measurements": {
                "ground_contact_ever": reduced["ground_contact_ever"],
                "first_ground_contact_t_s": reduced["first_ground_contact_t_s"],
                "first_maybe_landed_t_s": reduced["first_maybe_landed_t_s"],
                "first_landed_t_s": reduced["first_landed_t_s"],
            },
        },
        "coast_distance": {
            "status": status,
            "measurements": {
                "touchdown_speed_mps": reduced["touchdown_speed_mps"],
                "coast_distance_m": reduced["coast_distance_m"],
            },
        },
        "groundtruth_ulog": {
            "status": "measured" if ulog_hit is not None else status,
            "measurements": {"groundtruth_name_in_file": ulog_hit},
        },
    }
    return {"status": status, "reason": note, "experiments": experiments, "sample_count": reduced["sample_count"]}


def render_markdown(report: dict[str, Any]) -> str:
    """Markdown findings. A not-executed report contains no measured values."""
    lines = [
        "# RL landing SITL spike",
        "",
        f"Status: `{report['status']}`.",
        "",
        report.get("reason") or "",
        "",
        "| Experiment | Status | Measurements |",
        "|---|---|---|",
    ]
    for name in EXPERIMENTS:
        row = report["experiments"][name]
        measured = row["measurements"]
        # A not-executed flight stays blank. A file scan can still fill one cell.
        if measured is None:
            cell = "not measured"
        else:
            cell = json.dumps(measured, sort_keys=True)
        lines.append(f"| `{name}` | `{row['status']}` | {cell} |")
    lines.append("")
    return "\n".join(lines)


def _emit(path_json: str | None, path_md: str | None, report: dict[str, Any]) -> None:
    text = json.dumps(report, indent=2, sort_keys=True)
    print(text)
    if path_json:
        Path(path_json).write_text(text + "\n", encoding="utf-8")
    if path_md:
        Path(path_md).write_text(render_markdown(report), encoding="utf-8")


def run_live(duration_s: float, ulog_path: str | None) -> dict[str, Any]:
    """Subscribe, publish direct setpoints, and return a measured report.

    Import of rclpy happens here so unit tests can import this module on a
    machine that has no ROS. The caller must already be in a sourced
    Jazzy overlay. Stop ``mission_service`` first: two Offboard publishers
    will fight.
    """
    import rclpy  # type: ignore[import-not-found]
    from px4_msgs.msg import (  # type: ignore[import-not-found]
        FixedWingLateralSetpoint,
        FixedWingLongitudinalSetpoint,
        LateralControlConfiguration,
        LongitudinalControlConfiguration,
        OffboardControlMode,
        VehicleAttitude,
        VehicleCommand,
        VehicleLandDetected,
        VehicleLocalPosition,
        VehicleStatus,
    )
    from rclpy.node import Node  # type: ignore[import-not-found]
    from rclpy.qos import (  # type: ignore[import-not-found]
        DurabilityPolicy,
        HistoryPolicy,
        QoSProfile,
        ReliabilityPolicy,
    )

    from mission_service.topics import (
        FW_LATERAL_SETPOINT,
        FW_LONGITUDINAL_SETPOINT,
        OFFBOARD_CONTROL_MODE,
        VEHICLE_ATTITUDE,
        VEHICLE_COMMAND,
        VEHICLE_LAND_DETECTED,
        VEHICLE_LOCAL_POSITION,
        VEHICLE_STATUS,
    )

    qos = QoSProfile(
        reliability=ReliabilityPolicy.BEST_EFFORT,
        durability=DurabilityPolicy.TRANSIENT_LOCAL,
        history=HistoryPolicy.KEEP_LAST,
        depth=1,
    )
    samples: list[dict[str, Any]] = []
    latest: dict[str, Any] = {}

    class SpikeNode(Node):
        """One Offboard stream plus the subscriptions the six experiments need."""

        def __init__(self) -> None:
            super().__init__("rl_land_spike")
            self.pub_mode = self.create_publisher(OffboardControlMode, OFFBOARD_CONTROL_MODE, qos)
            self.pub_lat = self.create_publisher(FixedWingLateralSetpoint, FW_LATERAL_SETPOINT, qos)
            self.pub_lon = self.create_publisher(FixedWingLongitudinalSetpoint, FW_LONGITUDINAL_SETPOINT, qos)
            self.pub_lon_cfg = self.create_publisher(
                LongitudinalControlConfiguration, LONGITUDINAL_CONTROL_CONFIGURATION, qos
            )
            self.pub_lat_cfg = self.create_publisher(LateralControlConfiguration, LATERAL_CONTROL_CONFIGURATION, qos)
            self.pub_cmd = self.create_publisher(VehicleCommand, VEHICLE_COMMAND, qos)
            self.create_subscription(VehicleStatus, VEHICLE_STATUS, self._status, qos)
            self.create_subscription(VehicleLocalPosition, VEHICLE_LOCAL_POSITION, self._local, qos)
            self.create_subscription(VehicleAttitude, VEHICLE_ATTITUDE, self._attitude, qos)
            self.create_subscription(VehicleLandDetected, VEHICLE_LAND_DETECTED, self._land, qos)
            self.create_timer(0.05, self._tick)
            self._started = self.get_clock().now().nanoseconds / 1e9
            self._disarm_sent = False
            self._throttle_cmd = 0.0

        def _stamp(self) -> int:
            return int(self.get_clock().now().nanoseconds / 1000)

        def _status(self, msg: Any) -> None:
            latest["nav_state"] = int(msg.nav_state)
            latest["armed"] = int(msg.arming_state) == 2

        def _local(self, msg: Any) -> None:
            latest["x_m"] = float(msg.x)
            latest["y_m"] = float(msg.y)
            latest["vx_mps"] = float(msg.vx)
            latest["vy_mps"] = float(msg.vy)

        def _attitude(self, msg: Any) -> None:
            q = tuple(float(v) for v in msg.q)
            if len(q) == 4 and all(math.isfinite(v) for v in q):
                latest["pitch_rad"] = pitch_rad_from_quaternion(q[0], q[1], q[2], q[3])

        def _land(self, msg: Any) -> None:
            latest["ground_contact"] = bool(msg.ground_contact)
            latest["maybe_landed"] = bool(msg.maybe_landed)
            latest["landed"] = bool(msg.landed)

        def _tick(self) -> None:
            now = self.get_clock().now().nanoseconds / 1e9
            elapsed = now - self._started
            landed = bool(latest.get("landed"))
            # Before touchdown, command a pitch past the published limit.
            # After touchdown, alternate idle and a taxi throttle.
            if not landed:
                pitch = PITCH_COMMAND_RAD
                self._throttle_cmd = 0.40
            elif elapsed % 8.0 < 4.0:
                pitch = math.radians(2.0)
                self._throttle_cmd = 0.0
            else:
                pitch = math.radians(2.0)
                self._throttle_cmd = 0.35
            stamp = self._stamp()
            mode = OffboardControlMode()
            mode.timestamp = stamp
            mode.velocity = True
            self.pub_mode.publish(mode)
            lat = FixedWingLateralSetpoint()
            lat.timestamp = stamp
            lat.course = 0.0
            self.pub_lat.publish(lat)
            lon = FixedWingLongitudinalSetpoint()
            lon.timestamp = stamp
            lon.pitch_direct = float(pitch)
            lon.throttle_direct = float(self._throttle_cmd)
            # Leave the TECS fields non-finite so the direct pair is the one
            # px4_msgs says overrides TECS (both must be finite).
            lon.altitude = float("nan")
            lon.height_rate = float("nan")
            lon.equivalent_airspeed = float("nan")
            self.pub_lon.publish(lon)
            lon_cfg = LongitudinalControlConfiguration()
            lon_cfg.timestamp = stamp
            lon_cfg.pitch_min = math.radians(-2.0)
            lon_cfg.pitch_max = PITCH_LIMIT_RAD
            lon_cfg.throttle_min = 0.0
            lon_cfg.throttle_max = THROTTLE_LIMIT
            self.pub_lon_cfg.publish(lon_cfg)
            lat_cfg = LateralControlConfiguration()
            lat_cfg.timestamp = stamp
            lat_cfg.lateral_accel_max = 2.0
            self.pub_lat_cfg.publish(lat_cfg)
            if landed and latest.get("armed") is True and not self._disarm_sent and elapsed > 10.0:
                cmd = VehicleCommand()
                cmd.timestamp = stamp
                cmd.command = DISARM_COMMAND
                cmd.param1 = 0.0  # 0 disarms
                cmd.target_system = 1
                cmd.target_component = 1
                cmd.source_system = 1
                cmd.source_component = 191
                cmd.from_external = True
                self.pub_cmd.publish(cmd)
                self._disarm_sent = True
            if latest:
                row = dict(latest)
                row["t_s"] = elapsed
                row["throttle_cmd"] = self._throttle_cmd
                row["pitch_cmd_rad"] = pitch
                samples.append(row)

    rclpy.init()
    node = SpikeNode()
    try:
        end = node.get_clock().now().nanoseconds / 1e9 + duration_s
        while rclpy.ok() and node.get_clock().now().nanoseconds / 1e9 < end:
            rclpy.spin_once(node, timeout_sec=0.1)
    finally:
        node.destroy_node()
        rclpy.shutdown()

    ulog_hit: bool | None = None
    if ulog_path:
        ulog_hit = ulog_contains_groundtruth(Path(ulog_path).read_bytes())
    note = (
        "Live DDS capture. Null measurements mean the matching messages "
        "never arrived. This is not a substitute for a flown conclusion."
    )
    return report_from_samples(samples, ulog_hit=ulog_hit, note=note)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="RL landing SITL spike (plan section 1.4).")
    parser.add_argument("--duration-s", type=float, default=30.0, help="How long a live capture spins.")
    parser.add_argument("--ulog", default=None, help="Optional ulog file to scan for the ground-truth topic name.")
    parser.add_argument("--output", default=None, help="Write the JSON report here.")
    parser.add_argument("--markdown", default=None, help="Write the markdown report here.")
    return parser.parse_args(argv)


def scan_ulog(path: str | None) -> tuple[bool | None, str]:
    """Search one file for the ground-truth topic name. Missing path stays null."""
    if not path:
        return None, "no ulog path given"
    file = Path(path)
    if not file.is_file():
        return None, f"ulog not found: {path}"
    return ulog_contains_groundtruth(file.read_bytes()), f"scanned {path}"


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    ok, detail = ros_imports_ok()
    ulog_hit, ulog_note = scan_ulog(args.ulog)
    if not ok:
        reason = (
            "Experiments were not executed. ROS 2 / px4_msgs is not importable "
            f"in this process ({detail}). No flight numbers were produced."
        )
        report = not_executed_report(reason)
        # A file scan is not a flight. Only that one row can be filled.
        if args.ulog:
            report["experiments"]["groundtruth_ulog"] = {
                "status": "measured" if ulog_hit is not None else "not_executed",
                "measurements": None if ulog_hit is None else {"groundtruth_name_in_file": ulog_hit},
                "note": ulog_note,
            }
        _emit(args.output, args.markdown, report)
        return 2
    report = run_live(args.duration_s, args.ulog)
    _emit(args.output, args.markdown, report)
    if report["status"] != "measured":
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
