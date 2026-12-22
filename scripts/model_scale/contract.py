"""Locked scale contract: S range and geometric similarity factors."""

from __future__ import annotations

import math
from dataclasses import dataclass

# Stock rc_cessna wings collision Y extent (PX4-gazebo-models model.sdf).
STOCK_WINGSPAN_M = 1.0
# Hard cap: span <= 10 m.
SPAN_CAP_M = 10.0
S_MAX = SPAN_CAP_M / STOCK_WINGSPAN_M


class ScaleError(ValueError):
    """Invalid MODEL_SCALE."""


@dataclass(frozen=True)
class ScaleFactors:
    """Multipliers derived from linear scale S under geometric similarity."""

    length: float
    area: float
    mass: float
    inertia: float
    velocity: float
    thrust: float
    span_m: float


def validate_scale(scale: float) -> float:
    """Return S if valid; raise ScaleError if non-positive or span would exceed 10 m."""
    s = float(scale)
    if not math.isfinite(s) or s <= 0.0:
        raise ScaleError("MODEL_SCALE must be a finite positive number")
    span = STOCK_WINGSPAN_M * s
    if span > SPAN_CAP_M + 1e-12:
        raise ScaleError(f"scaled wingspan {span:.4f} m exceeds {SPAN_CAP_M:g} m (S_max={S_MAX})")
    return s


def factors_for(scale: float) -> ScaleFactors:
    """Return locked geometric factors for a validated S."""
    s = validate_scale(scale)
    return ScaleFactors(
        length=s,
        area=s * s,
        mass=s**3,
        inertia=s**5,
        velocity=math.sqrt(s),
        thrust=s**3,
        span_m=STOCK_WINGSPAN_M * s,
    )


def scale_tag(scale: float) -> str:
    """Return the bake directory / params stem for S (``s1``, ``s2.5``, …)."""
    return f"s{validate_scale(scale):g}"


def baked_params_relpath(scale: float) -> str:
    """Params path under ``includes/px4_params/`` for a scaled bake."""
    return f"baked/{scale_tag(scale)}.params"


# Stock short e2e gates. Along/total stay the temporary 60 m stop-short
# allowance; cross matches mission.yaml runway_width_m; waypoints stay 30 m.
STOCK_TOUCHDOWN_ALONG_M = 60.0
STOCK_TOUCHDOWN_CROSS_M = 30.0
STOCK_TOUCHDOWN_TOTAL_M = 60.0
STOCK_WAYPOINT_POS_M = 30.0


def e2e_grade_bounds(scale: float) -> dict[str, float]:
    """Short-e2e spatial gates for this MODEL_SCALE.

    Geometric similarity keeps T/W constant and stall speed ×√S, so landing
    ground roll and turn radius scale ×S (×V²). Stock span is 1.0 m; S=10 is
    a 10 m span. A published 10 m-span fixed-wing UAV (Yitong TP200) quotes
    300 m landing distance. 60·S at S=10 is 600 m.
    """
    s = validate_scale(scale)
    return {
        "span_m": STOCK_WINGSPAN_M * s,
        "along_m": STOCK_TOUCHDOWN_ALONG_M * s,
        "cross_m": STOCK_TOUCHDOWN_CROSS_M * s,
        "total_m": STOCK_TOUCHDOWN_TOTAL_M * s,
        "waypoint_pos_m": STOCK_WAYPOINT_POS_M * s,
    }
