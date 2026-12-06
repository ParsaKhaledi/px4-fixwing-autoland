"""Locked scale contract: S range and geometric similarity factors."""

from __future__ import annotations

import math
from dataclasses import dataclass

# Stock rc_cessna wings collision Y extent (PX4-gazebo-models model.sdf).
STOCK_WINGSPAN_M = 1.0
# Hard cap: span <= 5 m.
S_MAX = 5.0 / STOCK_WINGSPAN_M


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
    """Return S if valid; raise ScaleError if non-positive or span would exceed 5 m."""
    s = float(scale)
    if not math.isfinite(s) or s <= 0.0:
        raise ScaleError("MODEL_SCALE must be a finite positive number")
    span = STOCK_WINGSPAN_M * s
    if span > 5.0 + 1e-12:
        raise ScaleError(f"scaled wingspan {span:.4f} m exceeds 5 m (S_max={S_MAX})")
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
