"""Merge base GPS-only params with geometrically scaled pre-tune envelope."""

from __future__ import annotations

import math
from collections.abc import Mapping

from scripts.model_scale.contract import factors_for

# Airframe 4003 defaults used when stock dict omits a key.
_DEFAULT_STOCK: dict[str, float] = {
    "FW_AIRSPD_MIN": 10.0,
    "FW_AIRSPD_TRIM": 15.0,
    "FW_AIRSPD_MAX": 20.0,
    "FW_T_CLMB_MAX": 5.0,
    "FW_T_SINK_MAX": 3.5,
    "FW_T_SINK_MIN": 3.0,
    "EKF2_ARSP_THR": 8.0,
    "FW_LND_FLALT": 0.5,
    "FW_LND_FL_TIME": 1.0,
    "FW_LND_FL_SINK": 0.25,
    "CA_ROTOR0_PX": 0.3,
    "FW_WING_SPAN": 1.0,
    "FW_WING_HEIGHT": 0.5,
}

# Speeds / rates: ×√S under geometric similarity.
_VELOCITY_PARAMS = (
    "FW_AIRSPD_MIN",
    "FW_AIRSPD_TRIM",
    "FW_AIRSPD_MAX",
    "FW_T_CLMB_MAX",
    "FW_T_SINK_MAX",
    "FW_T_SINK_MIN",
    "EKF2_ARSP_THR",
    "FW_LND_FL_SINK",
)
# Lengths: ×S (thrust lever arm, minimum flare altitude, wing geometry).
_LENGTH_PARAMS = (
    "CA_ROTOR0_PX",
    "FW_LND_FLALT",
    "FW_WING_SPAN",
    "FW_WING_HEIGHT",
)
# Times: ×√S so flare-from-sink-rate altitude tracks ×S (t·v ~ √S·√S = S).
_TIME_PARAMS = ("FW_LND_FL_TIME",)
# PX4 v1.18 FW_LND_FL_SINK max. Stock 0.25×√S stays inside it through S_max=10.
_FL_SINK_MAX = 2.0
# Mission path and 30 m waypoints stay unscaled, while EAS scales ×√S.
# PX4 landing opens the sink cap from landing airspeed (default FW_AIRSPD_MIN)
# times sin(glide). The unscaled final is short in time at the higher speed, so
# the aircraft is still near trim when that cap is computed from MIN. Raise
# FW_T_SINK_R_SP to the 5° sink at scaled trim. FW_T_ALT_TC minimum is 2 s.
_GLIDE_SLOPE_DEG = 5.0
_STOCK_SINK_R_SP = 2.0
_SCALED_ALT_TC_S = 2.0
# Kept for a firmware path that honors low-height tracking. GPS-only SITL has
# no dist_bottom, and the v1.18 controller did not apply the landing flag.
_LND_THRTC_SC = 0.2
_T_THR_LOW_HGT_M = 40.0
# Stock FW land-detector gates. Speeds scale ×√S and clamp to the v1.18 maxima
# so a scaled rollout can still count as landed.
_LNDFW_STOCK = {
    "LNDFW_AIRSPD_MAX": (6.0, 30.0),
    "LNDFW_VEL_XY_MAX": (5.0, 20.0),
    "LNDFW_VEL_Z_MAX": (1.0, 20.0),
}


def bake_pre_tune_params(
    base_params_text: str,
    scale: float,
    *,
    stock: Mapping[str, float] | None = None,
) -> str:
    """Return a params file: base overrides kept, envelope scaled for MODEL_SCALE.

    Scales airspeeds/TECS/EKF2_ARSP_THR/FW_LND_FL_SINK ×√S, CA_ROTOR0_PX,
    FW_LND_FLALT, FW_WING_SPAN and FW_WING_HEIGHT ×S, FW_LND_FL_TIME ×√S.
    For S≠1 also sets FW_T_ALT_TC to 2 s, raises FW_T_SINK_R_SP to the 5°
    sink at scaled trim, sets FW_T_THR_LOW_HGT to 40 m and FW_LND_THRTC_SC
    to 0.2, and scales LNDFW_* ×√S.
    Thrust×S³ lives in the SDF ``motorConstant``, not here.
    Read-back-only ``?`` lines for FW_AIRSPD_* are replaced with explicit values.
    NAV_LOITER_RAD and other base mission/GPS lines stay as in the base file.
    """
    factors = factors_for(scale)
    stock_vals = {**_DEFAULT_STOCK, **(dict(stock) if stock else {})}
    scaled: dict[str, float] = {}
    for name in _VELOCITY_PARAMS:
        scaled[name] = float(stock_vals[name]) * factors.velocity
    scaled["FW_LND_FL_SINK"] = min(scaled["FW_LND_FL_SINK"], _FL_SINK_MAX)
    for name in _LENGTH_PARAMS:
        scaled[name] = float(stock_vals[name]) * factors.length
    for name in _TIME_PARAMS:
        scaled[name] = float(stock_vals[name]) * factors.velocity
    if abs(factors.length - 1.0) > 1e-12:
        # Unscaled runway geometry at higher speed: tighten landing height tracking
        # and open the land detector to the scaled rollout speeds.
        scaled["FW_LND_THRTC_SC"] = _LND_THRTC_SC
        scaled["FW_T_THR_LOW_HGT"] = _T_THR_LOW_HGT_M
        scaled["FW_T_ALT_TC"] = _SCALED_ALT_TC_S
        trim = float(stock_vals["FW_AIRSPD_TRIM"]) * factors.velocity
        slope_sink = trim * math.sin(math.radians(_GLIDE_SLOPE_DEG))
        scaled["FW_T_SINK_R_SP"] = max(_STOCK_SINK_R_SP, slope_sink)
        for name, (stock_val, vmax) in _LNDFW_STOCK.items():
            scaled[name] = min(stock_val * factors.velocity, vmax)
    lines: list[str] = [
        f"# Pre-tune bake for MODEL_SCALE={factors.length:g}",
        f"# length×S area×S² mass×S³ velocity×√S thrust×S³; span={factors.span_m:g} m",
        "",
    ]
    seen: set[str] = set()
    for raw in base_params_text.splitlines():
        stripped = raw.split("#", 1)[0].strip()
        if not stripped:
            if raw.startswith("#"):
                lines.append(raw)
            continue
        parts = stripped.split()
        if len(parts) != 2:
            lines.append(raw)
            continue
        name, value = parts
        if name in scaled:
            lines.append(f"{name} {scaled[name]:.12g}")
            seen.add(name)
            continue
        if value == "?":
            # Drop unresolved read-backs that we do not scale.
            continue
        lines.append(f"{name} {value}")
        seen.add(name)

    for pname, pval in scaled.items():
        if pname not in seen:
            lines.append(f"{pname} {pval:.12g}")
    lines.append("")
    return "\n".join(lines)


def merge_autotune_gains(params_text: str, gains: Mapping[str, float]) -> str:
    """Replace or append Autotune gain lines in a baked params file."""
    if not gains:
        return params_text if params_text.endswith("\n") else params_text + "\n"

    lines: list[str] = []
    seen: set[str] = set()
    for raw in params_text.splitlines():
        stripped = raw.split("#", 1)[0].strip()
        if not stripped:
            lines.append(raw)
            continue
        parts = stripped.split()
        if len(parts) != 2:
            lines.append(raw)
            continue
        name, _value = parts
        if name in gains:
            lines.append(f"{name} {float(gains[name]):.12g}")
            seen.add(name)
            continue
        lines.append(raw)
        seen.add(name)

    if seen.intersection(gains) and lines and lines[-1] != "":
        # Keep a blank before newly appended gains when we only append.
        pass
    for name, value in sorted(gains.items()):
        if name not in seen:
            lines.append(f"{name} {float(value):.12g}")
    if not lines or lines[-1] != "":
        lines.append("")
    return "\n".join(lines)
