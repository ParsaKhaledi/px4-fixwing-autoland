"""Static T/W sanity: motorConstant and mass must both scale ≈×S³."""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from scripts.model_scale.contract import factors_for


class TwCheckError(RuntimeError):
    """Scaled SDF fails the thrust-to-weight sanity check."""


@dataclass(frozen=True)
class TwCheckResult:
    ok: bool
    mass_ratio: float
    motor_ratio: float
    tw_ratio: float
    detail: str


def _first_text(root: ET.Element, local_tag: str) -> float | None:
    for elem in root.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag == local_tag and elem.text and elem.text.strip():
            return float(elem.text)
    return None


def check_tw_preserved(
    stock_sdf: str,
    scaled_sdf: str,
    scale: float,
    *,
    rel_tol: float = 0.05,
) -> TwCheckResult:
    """Return whether scaled motorConstant/mass ≈ S³/S³ (T/W unchanged).

    Uses the first ``mass`` and ``motorConstant`` in each document. Fails when
    either is missing or the thrust/weight ratio drifts beyond ``rel_tol``.
    """
    factors = factors_for(scale)
    stock_root = ET.fromstring(stock_sdf)
    scaled_root = ET.fromstring(scaled_sdf)
    m0 = _first_text(stock_root, "mass")
    m1 = _first_text(scaled_root, "mass")
    k0 = _first_text(stock_root, "motorConstant")
    k1 = _first_text(scaled_root, "motorConstant")
    if None in (m0, m1, k0, k1) or m0 == 0.0 or k0 == 0.0:
        raise TwCheckError("SDF missing mass or motorConstant for T/W check")
    mass_ratio = float(m1) / float(m0)
    motor_ratio = float(k1) / float(k0)
    tw_ratio = motor_ratio / mass_ratio
    expect = factors.thrust  # S³ for both; ratio → 1
    mass_ok = math.isclose(mass_ratio, expect, rel_tol=rel_tol, abs_tol=0.0)
    motor_ok = math.isclose(motor_ratio, expect, rel_tol=rel_tol, abs_tol=0.0)
    tw_ok = math.isclose(tw_ratio, 1.0, rel_tol=rel_tol, abs_tol=0.0)
    ok = mass_ok and motor_ok and tw_ok
    detail = (
        f"S={factors.length:g} expect×S³={expect:.6g} "
        f"mass_ratio={mass_ratio:.6g} motor_ratio={motor_ratio:.6g} tw_ratio={tw_ratio:.6g}"
    )
    return TwCheckResult(ok=ok, mass_ratio=mass_ratio, motor_ratio=motor_ratio, tw_ratio=tw_ratio, detail=detail)


def assert_tw_ok(stock_sdf: str, scaled_sdf: str, scale: float, *, rel_tol: float = 0.05) -> TwCheckResult:
    """Raise TwCheckError when the static T/W check fails."""
    result = check_tw_preserved(stock_sdf, scaled_sdf, scale, rel_tol=rel_tol)
    if not result.ok:
        raise TwCheckError(f"T/W sanity failed: {result.detail}")
    return result
