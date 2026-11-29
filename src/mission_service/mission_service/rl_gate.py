"""Validation, clamping and staleness checks for RL commands.

Every command is either *accepted* (possibly with some fields clamped to the
configured limits) or *rejected* with a machine-readable reason. Both outcomes
are logged by the caller with the command's sample time and receive time.

Reject reasons (stable strings, also used in /rl_landing/status):

=================  ===========================================================
NOT_IN_CONTROL     the mission is not accepting commands in its current state
WRONG_SESSION      session_id does not match the current handshake session
OUT_OF_ORDER       seq is not strictly increasing within the session
STALE              command older than rl_interface.max_command_age_s
FUTURE_STAMP       command stamped in the future beyond max_future_skew_s
NON_FINITE_TIME    stamp is NaN/inf/<=0
NO_LATERAL         none of course / airspeed_direction / lateral_accel finite
NO_LONGITUDINAL    neither altitude nor height_rate finite
BAD_RANGE          a value is physically impossible (e.g. course > pi, EAS < 0,
                   throttle outside [0, 1])
=================  ===========================================================
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .config import RlInterfaceCfg
from .model import FwSetpoint, RlCommandIn
from .pitch_limits import canonical_phase, clamp_pitch_command

# Hard plausibility bounds: values outside are rejected, not clamped.
_ABS_MAX_ALT_M = 5000.0
_ABS_MAX_RATE_MPS = 50.0
_ABS_MAX_EAS_MPS = 150.0
_ABS_MAX_ACCEL = 50.0


@dataclass(frozen=True)
class GateResult:
    """Outcome of :func:`check_command`."""

    accepted: bool
    reason: str = "OK"
    clamped: tuple[str, ...] = ()
    setpoint: FwSetpoint | None = None
    age_s: float = float("nan")


@dataclass
class GateState:
    """Per-session bookkeeping (reset on every new session)."""

    session_id: str = ""
    last_seq: int = -1
    accepted: int = 0
    rejected: int = 0
    reasons: dict[str, int] = field(default_factory=dict)
    # Last pitch the gate forwarded, and the stamp it was computed for.
    # The step limit is measured between those stamps. Reset drops both so a
    # new session starts from level flight (0 rad), not from the old nose.
    last_pitch_rad: float | None = None
    last_pitch_stamp_s: float | None = None

    def reset(self, session_id: str) -> None:
        self.session_id = session_id
        self.last_seq = -1
        self.accepted = 0
        self.rejected = 0
        self.reasons = {}
        self.last_pitch_rad = None
        self.last_pitch_stamp_s = None


def _finite(x: float) -> bool:
    return isinstance(x, int | float) and math.isfinite(x)


def _clamp(value: float, lo: float, hi: float, name: str, clamped: list[str]) -> float:
    if value < lo:
        clamped.append(name)
        return lo
    if value > hi:
        clamped.append(name)
        return hi
    return value


def check_command(
    cmd: RlCommandIn,
    *,
    now_s: float,
    in_control: bool,
    gate: GateState,
    cfg: RlInterfaceCfg,
    touchdown_alt_amsl_m: float,
    allow_below_floor: bool = False,
    phase: str = "GLOBAL",
) -> GateResult:
    """Validate ``cmd`` and convert it to a PX4 setpoint.

    ``in_control`` is True while the RL may command the vehicle (takeover warm-up
    or RL_GUIDED_APPROACH). ``allow_below_floor`` disables the altitude floor
    (used only in ``rl_full`` / ``rl_land`` below the approach gate). ``phase`` selects
    the pitch box (GLOBAL, FINAL, FLARE, TOUCHDOWN, ROLLOUT). A command with
    NaN pitch does not fly pitch and is not clamped.
    """
    lim = cfg.limits

    def reject(reason: str, age: float = float("nan")) -> GateResult:
        gate.rejected += 1
        gate.reasons[reason] = gate.reasons.get(reason, 0) + 1
        return GateResult(False, reason, age_s=age)

    if not in_control:
        return reject("NOT_IN_CONTROL")
    if cmd.session_id != gate.session_id:
        return reject("WRONG_SESSION")
    if not _finite(cmd.stamp_s) or cmd.stamp_s <= 0:
        return reject("NON_FINITE_TIME")
    age = now_s - cmd.stamp_s
    if age < -cfg.max_future_skew_s:
        return reject("FUTURE_STAMP", age)
    if age > cfg.max_command_age_s:
        return reject("STALE", age)
    if cmd.seq <= gate.last_seq:
        return reject("OUT_OF_ORDER", age)

    # Plausibility (reject) checks.
    for _field, val, bound in (
        ("course_rad", cmd.course_rad, math.pi + 1e-6),
        ("airspeed_direction_rad", cmd.airspeed_direction_rad, math.pi + 1e-6),
        ("lateral_accel_mps2", cmd.lateral_accel_mps2, _ABS_MAX_ACCEL),
        ("height_rate_mps", cmd.height_rate_mps, _ABS_MAX_RATE_MPS),
        ("altitude_m", cmd.altitude_m, _ABS_MAX_ALT_M),
    ):
        if _finite(val) and abs(val) > bound:
            return reject("BAD_RANGE", age)
    if _finite(cmd.equivalent_airspeed_mps) and not 0.0 < cmd.equivalent_airspeed_mps <= _ABS_MAX_EAS_MPS:
        return reject("BAD_RANGE", age)
    if math.isinf(cmd.course_rad) or math.isinf(cmd.altitude_m) or math.isinf(cmd.height_rate_mps):
        return reject("BAD_RANGE", age)
    # Throttle is normalised. Outside [0, 1] is impossible, not something to clamp.
    if _finite(cmd.throttle) and not 0.0 <= cmd.throttle <= 1.0:
        return reject("BAD_RANGE", age)
    if math.isinf(cmd.throttle):
        return reject("BAD_RANGE", age)

    lateral_given = any(_finite(v) for v in (cmd.course_rad, cmd.airspeed_direction_rad, cmd.lateral_accel_mps2))
    if not lateral_given:
        return reject("NO_LATERAL", age)
    if not (_finite(cmd.altitude_m) or _finite(cmd.height_rate_mps)):
        return reject("NO_LONGITUDINAL", age)

    # Clamp to configured limits.
    clamped: list[str] = []
    lat_acc = cmd.lateral_accel_mps2
    if _finite(lat_acc):
        lat_acc = _clamp(
            lat_acc, -lim.lateral_accel_max_mps2, lim.lateral_accel_max_mps2, "lateral_accel_mps2", clamped
        )
    hrate = cmd.height_rate_mps
    alt_amsl = float("nan")
    if _finite(hrate):
        # PX4 gives height_rate precedence over altitude; mirror that explicitly.
        hrate = _clamp(hrate, lim.height_rate_min_mps, lim.height_rate_max_mps, "height_rate_mps", clamped)
    else:
        floor = -1e9 if allow_below_floor else lim.alt_min_m
        alt_rel = _clamp(cmd.altitude_m, floor, lim.alt_max_m, "altitude_m", clamped)
        alt_amsl = touchdown_alt_amsl_m + alt_rel
    eas = cmd.equivalent_airspeed_mps
    if _finite(eas):
        eas = _clamp(eas, lim.eas_min_mps, lim.eas_max_mps, "equivalent_airspeed_mps", clamped)

    # Pitch is optional. NaN keeps the TECS path. A finite pitch is boxed and
    # rate-limited here even when the caller also sent altitude or height rate.
    pitch = float("nan")
    if _finite(cmd.pitch_rad):
        if abs(cmd.pitch_rad) > math.radians(90.0):
            return reject("BAD_RANGE", age)
        # First command in a session has no earlier stamp. Use one 20 Hz step
        # so the rate limit still applies and a 28 deg request cannot pass.
        if gate.last_pitch_stamp_s is None:
            dt = 0.05
        else:
            dt = now_s - gate.last_pitch_stamp_s
        kind = canonical_phase(phase)
        box = (math.radians(lim.pitch_min_deg), math.radians(lim.pitch_max_deg))
        if kind == "FINAL":
            box = (math.radians(lim.pitch_final_min_deg), math.radians(lim.pitch_final_max_deg))
        elif kind in ("FLARE", "TOUCHDOWN", "ROLLOUT"):
            box = (math.radians(lim.pitch_flare_min_deg), math.radians(lim.pitch_flare_max_deg))
        pitch, changed = clamp_pitch_command(
            cmd.pitch_rad,
            phase=phase,
            previous_rad=gate.last_pitch_rad,
            dt_s=dt,
            rate_rad_s=math.radians(lim.pitch_rate_max_deg_s),
            enabled=lim.pitch_clamp_enabled,
            box_rad=box,
        )
        if changed:
            clamped.append("pitch_rad")
        gate.last_pitch_rad = pitch
        gate.last_pitch_stamp_s = now_s

    # Throttle rides with pitch only. PX4 overrides TECS per field, so a lone
    # throttle (or a client that left the ROS default 0.0 in the field while
    # flying TECS) would cut the engine under TECS. Without a finite pitch the
    # value is ignored and TECS keeps the throttle.
    throttle = float("nan")
    if _finite(cmd.throttle) and _finite(pitch):
        throttle = _clamp(cmd.throttle, 0.0, lim.throttle_max, "throttle", clamped)

    gate.last_seq = cmd.seq
    gate.accepted += 1
    sp = FwSetpoint(
        course_rad=cmd.course_rad if _finite(cmd.course_rad) else float("nan"),
        airspeed_direction_rad=cmd.airspeed_direction_rad if _finite(cmd.airspeed_direction_rad) else float("nan"),
        lateral_accel_mps2=lat_acc if _finite(lat_acc) else float("nan"),
        altitude_amsl_m=alt_amsl,
        height_rate_mps=hrate if _finite(hrate) else float("nan"),
        equivalent_airspeed_mps=eas if _finite(eas) else float("nan"),
        pitch_rad=pitch,
        throttle=throttle,
    )
    return GateResult(True, "OK_CLAMPED" if clamped else "OK", tuple(clamped), sp, age)
