"""Pitch box and step limit shared by the command gate and the RL envs.

The numbers are the airframe 4003_gz_rc_cessna limits confirmed from PX4
v1.17 and main: FW_P_LIM_MIN -15 (airframe override), FW_P_LIM_MAX 30
(default), FW_LND_FL_PMIN 2.5 and FW_LND_FL_PMAX 15 (defaults).

PX4 does not apply FW_P_LIM to pitch_direct while manual control is off.
This module is the limit the policy is trained against. rl_gate applies the
same function again as a safety net.

No ROS or PX4 imports. Degrees are converted once so callers pass radians.
"""

from __future__ import annotations

import math

# Phase names. TouchdownEnv's flare/ground/taxi strings map onto the last three.
PHASE_GLOBAL = "GLOBAL"
PHASE_FINAL = "FINAL"
PHASE_FLARE = "FLARE"
PHASE_TOUCHDOWN = "TOUCHDOWN"
PHASE_ROLLOUT = "ROLLOUT"

# Airframe pitch box, degrees. The gate's yaml defaults must match these.
GLOBAL_MIN_DEG = -15.0
GLOBAL_MAX_DEG = 30.0
FINAL_MIN_DEG = -15.0
FINAL_MAX_DEG = 15.0
FLARE_MIN_DEG = 2.5
FLARE_MAX_DEG = 15.0

# Step limit. A 28 deg step in one cycle is what overshot to about 75 deg.
DEFAULT_RATE_DEG_S = 10.0

# Acceptance: the safety net may still clip, but only on a rare step.
MAX_CLAMP_FRACTION = 0.01

_GROUND_PHASES = {
    "flare": PHASE_FLARE,
    "ground": PHASE_TOUCHDOWN,
    "taxi": PHASE_ROLLOUT,
}


def canonical_phase(name: str | None) -> str:
    """Map a phase string onto one of the five boxes. Unknown names are global."""
    if name is None:
        return PHASE_GLOBAL
    text = str(name).strip()
    if not text:
        return PHASE_GLOBAL
    upper = text.upper()
    if upper in (PHASE_GLOBAL, PHASE_FINAL, PHASE_FLARE, PHASE_TOUCHDOWN, PHASE_ROLLOUT):
        return upper
    return _GROUND_PHASES.get(text.lower(), PHASE_GLOBAL)


def bounds_deg(phase: str | None) -> tuple[float, float]:
    """Inclusive pitch box for ``phase``, in degrees."""
    kind = canonical_phase(phase)
    if kind == PHASE_FINAL:
        return (FINAL_MIN_DEG, FINAL_MAX_DEG)
    if kind in (PHASE_FLARE, PHASE_TOUCHDOWN, PHASE_ROLLOUT):
        return (FLARE_MIN_DEG, FLARE_MAX_DEG)
    return (GLOBAL_MIN_DEG, GLOBAL_MAX_DEG)


def bounds_rad(phase: str | None) -> tuple[float, float]:
    """Inclusive pitch box for ``phase``, in radians."""
    lo, hi = bounds_deg(phase)
    return (math.radians(lo), math.radians(hi))


def default_rate_rad_s() -> float:
    """Default pitch step limit, radians per second."""
    return math.radians(DEFAULT_RATE_DEG_S)


def clamp_pitch_command(
    target_rad: float,
    *,
    phase: str | None,
    previous_rad: float | None,
    dt_s: float,
    rate_rad_s: float | None = None,
    enabled: bool = True,
    box_rad: tuple[float, float] | None = None,
) -> tuple[float, bool]:
    """Clamp ``target_rad`` to the phase box, then to the step the rate allows.

    ``previous_rad`` None means the session has not commanded pitch yet, so
    the step is measured from 0. A non-positive ``dt_s`` allows no step, which
    keeps a burst of identical stamps from jumping the nose. ``enabled`` False
    returns the target unchanged. The bool is true when the result differs
    from the target (the safety net, or the env dynamics, had to intervene).
    """
    if not enabled:
        return target_rad, False
    if not math.isfinite(target_rad):
        return target_rad, False
    lo, hi = box_rad if box_rad is not None else bounds_rad(phase)
    clamped = min(max(target_rad, lo), hi)
    rate = default_rate_rad_s() if rate_rad_s is None else rate_rad_s
    origin = 0.0 if previous_rad is None or not math.isfinite(previous_rad) else previous_rad
    step_dt = dt_s if math.isfinite(dt_s) and dt_s > 0.0 else 0.0
    max_step = max(0.0, rate) * step_dt
    delta = clamped - origin
    if abs(delta) <= max_step:
        limited = clamped != target_rad
        return clamped, limited
    commanded = origin + math.copysign(max_step, delta)
    return commanded, True


def pitch_penalty_terms(
    *,
    measured_rad: float,
    commanded_rad: float,
    requested_rad: float,
    previous_rad: float,
    lo_rad: float,
    hi_rad: float,
    margin_rad: float,
) -> dict[str, float]:
    """Non-negative penalties the reward subtracts after weighting.

    ``margin`` grows as the measured pitch approaches either edge, and is
    the full margin once the pitch is outside the box. ``saturation`` is 1
    when the command sits on an edge. ``overshoot`` is the measured radians
    outside the box. ``step`` is the size of the request relative to the
    previous command, before the rate limit shortens it.
    """
    nearest = min(measured_rad - lo_rad, hi_rad - measured_rad)
    if nearest >= margin_rad:
        margin = 0.0
    elif nearest >= 0.0:
        margin = margin_rad - nearest
    else:
        margin = margin_rad
    edge = min(abs(commanded_rad - lo_rad), abs(hi_rad - commanded_rad))
    # 1e-4 rad is about 0.006 deg. A command on the box edge is saturated.
    saturation = 1.0 if edge <= 1e-4 else 0.0
    overshoot = max(0.0, lo_rad - measured_rad) + max(0.0, measured_rad - hi_rad)
    step = abs(requested_rad - previous_rad)
    return {
        "margin": margin,
        "saturation": saturation,
        "overshoot": overshoot,
        "step": step,
    }


def clamp_fraction(limited: list[bool]) -> float:
    """Share of steps where the limiter changed the command. Empty is 1."""
    if not limited:
        return 1.0
    return sum(1 for flag in limited if flag) / len(limited)


def accepts_pitch_limits(limited: list[bool], *, max_fraction: float = MAX_CLAMP_FRACTION) -> bool:
    """True when the limiter intervened on fewer than ``max_fraction`` of steps.

    The trained policy is accepted only when it stays inside the box and the
    step limit on its own. One percent is the default gate.
    """
    if max_fraction < 0.0 or max_fraction > 1.0:
        raise ValueError("max_fraction must lie in [0, 1]")
    return clamp_fraction(limited) < max_fraction
