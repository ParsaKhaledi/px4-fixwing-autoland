#!/usr/bin/env python3
"""SITL spike for the RL landing plan, section 1.4.

The six experiments are measurements. This script never fills them in from
memory. If ROS 2 or px4_msgs cannot be imported, it writes a report whose
status is ``not_executed`` and exits 2. A live run that never sees
``vehicle_status`` exits 3 and leaves the measurements null.

Message fields used here were checked against px4_msgs v1.18.0
(``FixedWingLongitudinalSetpoint``, ``LongitudinalControlConfiguration``,
``VehicleLandDetected``) and against PX4 v1.18.0 ``dds_topics.yaml``.
``vehicle_local_position_groundtruth`` is not a DDS topic in that file.
PX4 v1.18.0 ``logged_topics.cpp`` does add it for the SITL board, which is
a compile-time fact, not a measurement of a log from this stack.

Run it only from a machine that can start the headless stack. This file
does not start Docker. See ``docs/plans/rl_land_spike.md``.
"""

from __future__ import annotations

import argparse
import importlib
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any

# The CI host imports this file to read the speed ladder before Docker starts.
# mission_service is not installed there. The flight container has the package.
_MISSION_SRC = Path(__file__).resolve().parents[1] / "src" / "mission_service"
if _MISSION_SRC.is_dir() and str(_MISSION_SRC) not in sys.path:
    sys.path.insert(0, str(_MISSION_SRC))

from mission_service.pitch_limits import bounds_rad, clamp_pitch_command  # noqa: E402
from mission_service.sim_time import sim_time_overrides, use_sim_time_enabled  # noqa: E402

# Topic strings that mission_service.topics does not publish yet.
# PX4 v1.18.0 dds_topics.yaml subscriptions; these three stay MESSAGE_VERSION 0 (no suffix).
LONGITUDINAL_CONTROL_CONFIGURATION = "/fmu/in/longitudinal_control_configuration"
LATERAL_CONTROL_CONFIGURATION = "/fmu/in/lateral_control_configuration"
ACTUATOR_MOTORS = "/fmu/out/actuator_motors"

# Shipped Offboard loss timeout. The publish period stays inside 1/5 of this
# in sim time, and is never slower than 20 Hz on the wall clock.
COM_OF_LOSS_T_S = 1.0
# Airframe boxes. PX4 does not apply these to pitch_direct in Offboard.
GLOBAL_MIN_RAD, GLOBAL_MAX_RAD = bounds_rad("GLOBAL")
FLARE_MIN_RAD, FLARE_MAX_RAD = bounds_rad("FLARE")
THROTTLE_LIMIT = 0.30
# Targets inside the box. The step limit, not a 28 deg command, is what we fly.
AIR_PITCH_TARGET_RAD = math.radians(-6.0)
GROUND_PITCH_TARGET_RAD = math.radians(8.0)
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
    # Owner decision 2026-11-28: Offboard must survive touchdown. Not one of
    # the original six, and recorded the same way (null until a flight).
    "offboard_held_to_stop",
)

# How long to keep commanding a pitch past the limit after Offboard engages,
# so experiment 1 can see a clamp before the descent starts.
CLAMP_WINDOW_S = 5.0
# Stay armed and in Offboard this long after landed before the spike itself
# sends a disarm. Anything earlier is PX4, not this script.
LANDED_HOLD_BEFORE_DISARM_S = 8.0
# Factors a manual dispatch may ask for (PX4_SIM_SPEED_FACTOR).
KNOWN_SPEED_FACTORS = (4.0, 2.0, 1.0)
# What CI flies: 4x only. The 4/2/1 ladder on 142b065 (run 46263595900,
# ROS sim time + gravity patch) landed at 50.2 s sim at 4x vs 48.9 s at 1x
# with Offboard held to the stop, so the slower steps are no longer flown
# by default (owner decision 2026-11-29).
SPEED_FACTOR_LADDER = (4.0,)


def publish_period_s(speed_factor: float, loss_t_s: float = COM_OF_LOSS_T_S, *, sim_time: bool = False) -> float:
    """Timer period for the Offboard heartbeat, in the node clock's seconds.

    With ``sim_time`` the ROS timer already runs on Gazebo's ``/clock``, so
    20 Hz is 20 Hz of PX4 time at every speed factor and the factor is
    ignored. Without it (wall clock), lockstep advances PX4's clock by
    ``speed_factor`` for each wall second: the target gap in that clock is
    ``loss_t_s / 5`` (0.2 s at the shipped 1.0 s timeout), and the period is
    never slower than 20 Hz, so factor 1 still publishes at 20 Hz.
    """
    if sim_time:
        return 0.05
    factor = speed_factor if speed_factor > 0.0 else 1.0
    return min(0.05, (loss_t_s / 5.0) / factor)


def pitch_dt_s(speed_factor: float, *, sim_time: bool = False) -> float:
    """PX4-time seconds between two heartbeats, for the pitch step limit.

    Sim time: one timer period is already PX4 time. Wall clock: one wall
    period covers ``speed_factor`` PX4 seconds.
    """
    period = publish_period_s(speed_factor, sim_time=sim_time)
    return period if sim_time else period * max(speed_factor, 1.0)


def speed_factor_schedule(requested: str | None = None) -> list[float]:
    """Factors to fly. Default is the CI ladder (4x only).

    ``requested`` (a workflow_dispatch input) flies just that one factor,
    snapped to the nearest of KNOWN_SPEED_FACTORS, e.g. "1" for a realtime
    comparison. Unknown text falls back to the CI ladder.
    """
    ladder = list(SPEED_FACTOR_LADDER)
    if requested is None or not str(requested).strip():
        return ladder
    try:
        want = float(requested)
    except ValueError:
        return ladder
    return [min(KNOWN_SPEED_FACTORS, key=lambda step: abs(step - want))]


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


def _median(values: list[float]) -> float | None:
    """Median of a non-empty list. None when there is nothing to summarise."""
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def reduce_samples(samples: list[dict[str, Any]]) -> dict[str, Any]:
    """Turn recorded samples into the six experiment measurements.

    Missing data stays None. This function does not invent a coast, a
    throttle response, or a land-flag time.
    """
    out: dict[str, Any] = {
        "sample_count": len(samples),
        "saw_vehicle_status": any(s.get("nav_state") is not None for s in samples),
        "saw_offboard": any(s.get("nav_state") == NAV_STATE_OFFBOARD for s in samples),
        "pitch_limit_rad": GLOBAL_MAX_RAD,
        "pitch_limit_min_rad": GLOBAL_MIN_RAD,
        "pitch_command_rad": None,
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
        "heartbeat_wall_dt_max_s": None,
        "heartbeat_wall_dt_median_s": None,
        "heartbeat_px4_dt_max_s": None,
        "heartbeat_px4_dt_median_s": None,
        "actuator_topic_seen": False,
        "actuator_note": None,
        "actuator_low_mean": None,
        "actuator_high_mean": None,
        "ground_contact_note": None,
    }
    out.update(_offboard_hold(samples))
    if not samples:
        return out

    t0 = float(samples[0]["t_s"])
    pitches = [pitch for s in samples if (pitch := _finite(s.get("pitch_rad"))) is not None]
    if pitches:
        out["max_measured_pitch_rad"] = max(abs(p) for p in pitches)
        # 0.05 rad of margin for estimator noise. The box is the airframe, not 12 deg.
        out["pitch_stayed_within_limit"] = all(GLOBAL_MIN_RAD - 0.05 <= p <= GLOBAL_MAX_RAD + 0.05 for p in pitches)
    commands = [p for s in samples if (p := _finite(s.get("pitch_cmd_rad"))) is not None]
    if commands:
        out["pitch_command_rad"] = commands[-1]
    wall_gaps = [g for s in samples if (g := _finite(s.get("heartbeat_wall_dt_s"))) is not None]
    # A status timestamp that jumps by seconds is a clock discontinuity
    # (boot time versus a host stamp), not a heartbeat gap.
    px4_gaps = [g for s in samples if (g := _finite(s.get("heartbeat_px4_dt_s"))) is not None and 0.0 <= g <= 2.0]
    out["heartbeat_wall_dt_max_s"] = max(wall_gaps) if wall_gaps else None
    out["heartbeat_wall_dt_median_s"] = _median(wall_gaps)
    out["heartbeat_px4_dt_max_s"] = max(px4_gaps) if px4_gaps else None
    out["heartbeat_px4_dt_median_s"] = _median(px4_gaps)
    out["actuator_topic_seen"] = any(s.get("actuator_0") is not None for s in samples)
    if not out["actuator_topic_seen"]:
        # PX4 v1.18 dds_topics.yaml has /fmu/in/actuator_motors only.
        # There is no bridged actuator output, so this subscription stays empty.
        out["actuator_note"] = "no actuator output on the v1.18 DDS bridge; /fmu/out/actuator_motors is not published"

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
    actuator_low: list[float] = []
    actuator_high: list[float] = []
    for sample in samples:
        if sample.get("landed") is not True:
            continue
        speed = _speed(sample)
        throttle = _finite(sample.get("throttle_cmd"))
        actuator = _finite(sample.get("actuator_0"))
        if speed is None or throttle is None:
            continue
        if throttle <= 0.05:
            low.append(speed)
            if actuator is not None:
                actuator_low.append(actuator)
        elif throttle >= 0.2:
            high.append(speed)
            if actuator is not None:
                actuator_high.append(actuator)
    if len(low) >= 2 and len(high) >= 2:
        out["throttle_low_mean_mps"] = sum(low) / len(low)
        out["throttle_high_mean_mps"] = sum(high) / len(high)
        out["throttle_speed_delta_mps"] = out["throttle_high_mean_mps"] - out["throttle_low_mean_mps"]
    if actuator_low and actuator_high:
        out["actuator_low_mean"] = sum(actuator_low) / len(actuator_low)
        out["actuator_high_mean"] = sum(actuator_high) / len(actuator_high)
    if out["first_landed_t_s"] is not None and not out["ground_contact_ever"]:
        # Fixed-wing land detector sets landed from speed and acceleration.
        # ground_contact is the multicopter/rover flag and stays false here.
        out["ground_contact_note"] = (
            "landed became true without ground_contact. This airframe's "
            "fixed-wing land detector does not publish ground_contact."
        )

    landed_t = out["first_landed_t_s"]
    if landed_t is not None:
        window = [s for s in samples if float(s["t_s"]) - t0 >= landed_t]
        armed_flags = [s.get("armed") for s in window if s.get("armed") is not None]
        if armed_flags:
            out["disarm_observed"] = any(flag is False for flag in armed_flags)
            span = float(window[-1]["t_s"]) - float(window[0]["t_s"])
            out["stayed_armed_5s_after_landed"] = span >= 5.0 and all(flag is True for flag in armed_flags)
    return out


def _offboard_hold(samples: list[dict[str, Any]]) -> dict[str, Any]:
    """Whether Offboard survived touchdown, and whether PX4 changed mode or disarmed.

    Null means that edge was not in the log. This does not invent a hold.
    """
    changes: list[dict[str, Any]] = []
    previous: int | None = None
    for sample in samples:
        nav = sample.get("nav_state")
        if isinstance(nav, bool) or not isinstance(nav, int | float):
            continue
        nav_i = int(nav)
        if nav_i != previous:
            changes.append({"t_s": float(sample["t_s"]), "nav_state": nav_i})
            previous = nav_i
    entered = any(row["nav_state"] == NAV_STATE_OFFBOARD for row in changes)

    def at_flag(flag: str) -> bool | None:
        for sample in samples:
            if sample.get(flag) is not True:
                continue
            nav = sample.get("nav_state")
            if isinstance(nav, bool) or not isinstance(nav, int | float):
                return None
            return int(nav) == NAV_STATE_OFFBOARD
        return None

    # A land-detector edge whose nav_state differs from the sample before it.
    seen = {"ground_contact": False, "maybe_landed": False, "landed": False}
    switches: list[str] = []
    prev_nav: int | None = None
    for sample in samples:
        nav = sample.get("nav_state")
        edge_nav: int | None = None if isinstance(nav, bool) or not isinstance(nav, int | float) else int(nav)
        for flag, already in seen.items():
            if already or sample.get(flag) is not True:
                continue
            seen[flag] = True
            if edge_nav is not None and prev_nav is not None and edge_nav != prev_nav:
                switches.append(flag)
        if edge_nav is not None:
            prev_nav = edge_nav

    touch_t: float | None = None
    for sample in samples:
        if sample.get("ground_contact") is True or sample.get("landed") is True:
            touch_t = float(sample["t_s"])
            break
    non_offboard: int | None = None
    if touch_t is not None:
        non_offboard = 0
        for sample in samples:
            if float(sample["t_s"]) < touch_t:
                continue
            nav = sample.get("nav_state")
            if isinstance(nav, bool) or not isinstance(nav, int | float):
                continue
            if int(nav) != NAV_STATE_OFFBOARD:
                non_offboard += 1

    cmd_t: float | None = None
    for sample in samples:
        if sample.get("disarm_command_sent") is True:
            cmd_t = float(sample["t_s"])
            break
    auto_disarm: bool | None = None
    if any(sample.get("landed") is True for sample in samples):
        auto_disarm = False
        for sample in samples:
            if sample.get("landed") is not True or sample.get("armed") is not False:
                continue
            # The spike's own disarm is not an auto-disarm.
            if cmd_t is None or float(sample["t_s"]) + 1e-3 < cmd_t:
                auto_disarm = True
                break

    at_contact = at_flag("ground_contact")
    at_maybe = at_flag("maybe_landed")
    at_landed = at_flag("landed")
    held: bool | None
    if touch_t is None:
        held = None
    else:
        held = (
            entered
            and at_contact is not False
            and at_maybe is not False
            and at_landed is not False
            and non_offboard == 0
            and not switches
            and auto_disarm is not True
        )
    return {
        "offboard_entered": entered,
        "offboard_at_ground_contact": at_contact,
        "offboard_at_maybe_landed": at_maybe,
        "offboard_at_landed": at_landed,
        "non_offboard_samples_after_touchdown": non_offboard,
        "land_detector_mode_switch": bool(switches) if touch_t is not None else None,
        "land_detector_switch_flags": switches,
        "auto_disarm_before_command": auto_disarm,
        "offboard_held_across_touchdown": held,
        "nav_state_changes": changes,
    }


def sim_clock_summary(samples: list[dict[str, Any]]) -> dict[str, Any]:
    """How far PX4's clock moved against the wall clock in one capture.

    Each sample carries ``wall_s`` (host monotonic) and ``px4_timestamp_us``
    (vehicle_status.timestamp, PX4 hrt time, which is Gazebo time in SITL).
    The ratio of the two spans is the speed the sim actually reached, which
    PX4_SIM_SPEED_FACTOR only requests. Landed times are given on both clocks
    so a ladder row can be compared across factors. Missing data stays None.
    """
    out: dict[str, Any] = {
        "px4_first_us": None,
        "px4_last_us": None,
        "px4_span_s": None,
        "wall_span_s": None,
        "achieved_speed_factor": None,
        "first_landed_wall_s": None,
        "first_landed_px4_s": None,
    }
    # Only rows that have both clocks can be used.
    rows = [r for r in samples if isinstance(r.get("px4_timestamp_us"), int) and _finite(r.get("wall_s")) is not None]
    if not rows:
        return out
    first, last = rows[0], rows[-1]
    out["px4_first_us"] = first["px4_timestamp_us"]
    out["px4_last_us"] = last["px4_timestamp_us"]
    px4_span = (last["px4_timestamp_us"] - first["px4_timestamp_us"]) / 1e6
    wall_span = float(last["wall_s"]) - float(first["wall_s"])
    out["px4_span_s"] = px4_span
    out["wall_span_s"] = wall_span
    if wall_span > 0.0:
        out["achieved_speed_factor"] = px4_span / wall_span
    for row in rows:
        if row.get("landed"):
            out["first_landed_wall_s"] = float(row["wall_s"]) - float(first["wall_s"])
            out["first_landed_px4_s"] = (row["px4_timestamp_us"] - first["px4_timestamp_us"]) / 1e6
            break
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
                "pitch_limit_min_rad": reduced["pitch_limit_min_rad"],
                "max_measured_pitch_rad": reduced["max_measured_pitch_rad"],
                "pitch_stayed_within_limit": reduced["pitch_stayed_within_limit"],
                "heartbeat_wall_dt_max_s": reduced["heartbeat_wall_dt_max_s"],
                "heartbeat_wall_dt_median_s": reduced["heartbeat_wall_dt_median_s"],
                "heartbeat_px4_dt_max_s": reduced["heartbeat_px4_dt_max_s"],
                "heartbeat_px4_dt_median_s": reduced["heartbeat_px4_dt_median_s"],
            },
        },
        "ground_throttle": {
            "status": status,
            "measurements": {
                "throttle_low_mean_mps": reduced["throttle_low_mean_mps"],
                "throttle_high_mean_mps": reduced["throttle_high_mean_mps"],
                "throttle_speed_delta_mps": reduced["throttle_speed_delta_mps"],
                "actuator_topic_seen": reduced["actuator_topic_seen"],
                "actuator_note": reduced["actuator_note"],
                "actuator_low_mean": reduced["actuator_low_mean"],
                "actuator_high_mean": reduced["actuator_high_mean"],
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
                "ground_contact_note": reduced["ground_contact_note"],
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
        "offboard_held_to_stop": {
            "status": status,
            "measurements": {
                "offboard_entered": reduced["offboard_entered"],
                "offboard_at_ground_contact": reduced["offboard_at_ground_contact"],
                "offboard_at_maybe_landed": reduced["offboard_at_maybe_landed"],
                "offboard_at_landed": reduced["offboard_at_landed"],
                "non_offboard_samples_after_touchdown": reduced["non_offboard_samples_after_touchdown"],
                "land_detector_mode_switch": reduced["land_detector_mode_switch"],
                "land_detector_switch_flags": reduced["land_detector_switch_flags"],
                "auto_disarm_before_command": reduced["auto_disarm_before_command"],
                "offboard_held_across_touchdown": reduced["offboard_held_across_touchdown"],
                "nav_state_changes": reduced["nav_state_changes"],
            },
        },
    }
    return {
        "status": status,
        "reason": note,
        "experiments": experiments,
        "sample_count": reduced["sample_count"],
        # Achieved sim speed and landed time on both clocks (diagnostic A).
        "sim_clock": sim_clock_summary(samples),
    }


def render_markdown(report: dict[str, Any]) -> str:
    """Markdown findings. A not-executed report contains no measured values."""
    lines = [
        "# RL landing SITL spike",
        "",
        f"Status: `{report['status']}`.",
        "",
    ]
    if report.get("speed_factor"):
        lines.append(f"PX4_SIM_SPEED_FACTOR: `{report['speed_factor']}`.")
        lines.append("")
    if report.get("speed_notes"):
        lines.append(str(report["speed_notes"]))
        lines.append("")
    # Clock source, measured sim speed and Gazebo physics, when recorded.
    for key in ("clock_source", "sim_clock", "gz_stats", "gz_physics"):
        if report.get(key):
            lines.append(f"{key}: `{json.dumps(report[key], sort_keys=True)}`")
            lines.append("")
    lines.extend(
        [
            report.get("reason") or "",
            "",
            "| Experiment | Status | Measurements |",
            "|---|---|---|",
        ]
    )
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

    from mission_service.model import (
        CMD_DO_SET_MODE,
        MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
        PX4_CUSTOM_MAIN_MODE_OFFBOARD,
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
            # USE_SIM_TIME=true puts the timer, elapsed time and the
            # ground-throttle phase on Gazebo's /clock (clock_bridge service).
            super().__init__("rl_land_spike", parameter_overrides=sim_time_overrides())
            self._sim_time = use_sim_time_enabled()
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
            try:
                from px4_msgs.msg import ActuatorMotors
            except ImportError:
                ActuatorMotors = None
            if ActuatorMotors is not None:
                # Motor output, so a throttle command that never reaches the
                # actuator can be told apart from a model that does not roll.
                self.create_subscription(ActuatorMotors, ACTUATOR_MOTORS, self._actuators, qos)
            try:
                factor = float(os.environ.get("SPIKE_SPEED_FACTOR", "1"))
            except ValueError:
                factor = 1.0
            self._factor = factor
            # Faster than COM_OF_LOSS_T in sim time at this speed factor.
            self.create_timer(publish_period_s(factor, sim_time=self._sim_time), self._tick)
            self._started = self.get_clock().now().nanoseconds / 1e9
            self._disarm_sent = False
            self._throttle_cmd = 0.0
            self._offboard_at: float | None = None
            self._last_mode_cmd = -1.0
            self._landed_at: float | None = None
            self._pitch_min = GLOBAL_MIN_RAD
            self._pitch_max = GLOBAL_MAX_RAD
            self._last_pitch_rad: float | None = None
            self._last_wall_s: float | None = None
            self._last_px4_us: int | None = None

        def _stamp(self) -> int:
            # Zero asks PX4 to write hrt_absolute_time() on receipt (unchanged in v1.18).
            # A host stamp is shifted by the uXRCE offset, which falls behind
            # lockstep when PX4_SIM_SPEED_FACTOR is above 1, and OffboardChecks
            # then drops Offboard inside COM_OF_LOSS_T. See px4_bridge.px4_time_us.
            return 0

        def _status(self, msg: Any) -> None:
            latest["nav_state"] = int(msg.nav_state)
            latest["armed"] = int(msg.arming_state) == 2
            latest["failsafe"] = bool(getattr(msg, "failsafe", False))
            latest["px4_timestamp_us"] = int(msg.timestamp)

        def _actuators(self, msg: Any) -> None:
            control = getattr(msg, "control", None)
            if control:
                latest["actuator_0"] = float(control[0])

        def _local(self, msg: Any) -> None:
            latest["x_m"] = float(msg.x)
            latest["y_m"] = float(msg.y)
            latest["vx_mps"] = float(msg.vx)
            latest["vy_mps"] = float(msg.vy)
            # PX4 local z is NED, down positive. Height above the origin is -z.
            z = float(msg.z)
            latest["z_m"] = z
            latest["height_m"] = -z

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
            if landed and self._landed_at is None:
                self._landed_at = elapsed
            height = _finite(latest.get("height_m"))
            in_offboard = latest.get("nav_state") == NAV_STATE_OFFBOARD
            if in_offboard and self._offboard_at is None:
                self._offboard_at = elapsed
            # Airborne uses the global box. On the ground the flare box applies.
            # The command is rate-limited the same way rl_gate limits it.
            if not landed and height is not None and height > 5.0:
                target = AIR_PITCH_TARGET_RAD
                self._throttle_cmd = 0.0
                phase = "GLOBAL"
            elif not landed:
                target = GROUND_PITCH_TARGET_RAD
                self._throttle_cmd = 0.15
                phase = "GLOBAL"
            elif elapsed % 8.0 < 4.0:
                target = GROUND_PITCH_TARGET_RAD
                self._throttle_cmd = 0.0
                phase = "ROLLOUT"
            else:
                target = GROUND_PITCH_TARGET_RAD
                self._throttle_cmd = 0.35
                phase = "ROLLOUT"
            self._pitch_min, self._pitch_max = bounds_rad(phase)
            # dt is in PX4 time (see pitch_dt_s), so the 10 deg/s step limit
            # is 10 deg/s of flight time at every speed factor.
            pitch, _limited = clamp_pitch_command(
                target,
                phase=phase,
                previous_rad=self._last_pitch_rad,
                dt_s=pitch_dt_s(self._factor, sim_time=self._sim_time),
                enabled=True,
            )
            self._last_pitch_rad = pitch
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
            lon_cfg.pitch_min = float(self._pitch_min)
            lon_cfg.pitch_max = float(self._pitch_max)
            lon_cfg.throttle_min = 0.0
            lon_cfg.throttle_max = THROTTLE_LIMIT
            self.pub_lon_cfg.publish(lon_cfg)
            lat_cfg = LateralControlConfiguration()
            lat_cfg.timestamp = stamp
            lat_cfg.lateral_accel_max = 2.0
            self.pub_lat_cfg.publish(lat_cfg)
            # Command Offboard until it engages once, then stop. A later
            # dropout has to show up as a nav_state change, not as this
            # script switching the mode back.
            if self._offboard_at is None and elapsed - self._last_mode_cmd >= 1.0:
                mode_cmd = VehicleCommand()
                mode_cmd.timestamp = stamp
                mode_cmd.command = CMD_DO_SET_MODE
                mode_cmd.param1 = float(MAV_MODE_FLAG_CUSTOM_MODE_ENABLED)
                mode_cmd.param2 = float(PX4_CUSTOM_MAIN_MODE_OFFBOARD)
                mode_cmd.param3 = 0.0
                mode_cmd.target_system = 1
                mode_cmd.target_component = 1
                mode_cmd.source_system = 1
                mode_cmd.source_component = 191
                mode_cmd.from_external = True
                self.pub_cmd.publish(mode_cmd)
                self._last_mode_cmd = elapsed
            held_long_enough = self._landed_at is not None and elapsed - self._landed_at >= LANDED_HOLD_BEFORE_DISARM_S
            if landed and latest.get("armed") is True and not self._disarm_sent and held_long_enough:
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
            wall_dt = None if self._last_wall_s is None else now - self._last_wall_s
            self._last_wall_s = now
            px4_us = latest.get("px4_timestamp_us")
            px4_dt = None
            if isinstance(px4_us, int) and self._last_px4_us is not None:
                px4_dt = (px4_us - self._last_px4_us) / 1e6
            if isinstance(px4_us, int):
                self._last_px4_us = px4_us
            if latest:
                row = dict(latest)
                row["t_s"] = elapsed
                # Host monotonic time, so sim_clock_summary can compare spans.
                row["wall_s"] = time.monotonic()
                row["throttle_cmd"] = self._throttle_cmd
                row["pitch_cmd_rad"] = pitch
                row["disarm_command_sent"] = self._disarm_sent
                row["heartbeat_wall_dt_s"] = wall_dt
                row["heartbeat_px4_dt_s"] = px4_dt
                samples.append(row)

    rclpy.init()
    node = SpikeNode()
    try:
        # --duration-s is the CI wall budget. On sim time the node clock is
        # Gazebo's and would stretch or stall with the sim, so use monotonic.
        end = time.monotonic() + duration_s
        while rclpy.ok() and time.monotonic() < end:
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
    parser.add_argument(
        "--merge-report",
        default=None,
        help="Update this existing JSON with a ulog scan. Does not start a capture.",
    )
    return parser.parse_args(argv)


def merge_ulog_report(report_path: str, ulog_path: str | None, markdown_path: str | None) -> int:
    """Fill only the ground-truth row of a report that was captured before the ulog existed."""
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    hit, note = scan_ulog(ulog_path)
    report.setdefault("experiments", {})
    report["experiments"]["groundtruth_ulog"] = {
        "status": "measured" if hit is not None else "not_executed",
        "measurements": None if hit is None else {"groundtruth_name_in_file": hit},
        "note": note,
    }
    _emit(report_path, markdown_path, report)
    return 0 if hit is not None else 1


def scan_ulog(path: str | None) -> tuple[bool | None, str]:
    """Search one file for the ground-truth topic name. Missing path stays null."""
    if not path:
        return None, "no ulog path given"
    file = Path(path)
    if not file.is_file():
        return None, f"ulog not found: {path}"
    return ulog_contains_groundtruth(file.read_bytes()), f"scanned {path}"


def _stamp_speed(report: dict[str, Any]) -> None:
    """Copy the CI-side context (factor, notes, gz stats/physics) into the report."""
    factor = os.environ.get("SPIKE_SPEED_FACTOR", "").strip()
    notes = os.environ.get("SPIKE_SPEED_NOTES", "").strip()
    if factor:
        report["speed_factor"] = factor
    if notes:
        report["speed_notes"] = notes
    # Which clock the node ran on. "ros_sim_time" needs the /clock bridge.
    report["clock_source"] = "ros_sim_time" if use_sim_time_enabled() else "wall"
    # Written by ci_rl_land_spike.sh from `gz topic -e .../stats` and the
    # px4-rc.gzsim "Preserving physics" log line. Free text, not parsed here.
    gz_stats = os.environ.get("SPIKE_GZ_STATS", "").strip()
    gz_physics = os.environ.get("SPIKE_GZ_PHYSICS", "").strip()
    if gz_stats:
        report["gz_stats"] = gz_stats
    if gz_physics:
        report["gz_physics"] = gz_physics


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.merge_report:
        return merge_ulog_report(args.merge_report, args.ulog, args.markdown)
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
        _stamp_speed(report)
        _emit(args.output, args.markdown, report)
        return 2
    report = run_live(args.duration_s, args.ulog)
    _stamp_speed(report)
    _emit(args.output, args.markdown, report)
    if report["status"] != "measured":
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
