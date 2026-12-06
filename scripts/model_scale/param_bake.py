"""Merge base GPS-only params with geometrically scaled pre-tune envelope."""

from __future__ import annotations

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
    "CA_ROTOR0_PX": 0.3,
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
)
# Lengths: ×S (thrust lever arm, minimum flare altitude).
_LENGTH_PARAMS = (
    "CA_ROTOR0_PX",
    "FW_LND_FLALT",
)
# Times: ×√S so flare-from-sink-rate altitude tracks ×S (t·v ~ √S·√S = S).
_TIME_PARAMS = ("FW_LND_FL_TIME",)


def bake_pre_tune_params(
    base_params_text: str,
    scale: float,
    *,
    stock: Mapping[str, float] | None = None,
) -> str:
    """Return a params file: base overrides kept, envelope scaled for MODEL_SCALE.

    Scales airspeeds/TECS/EKF2_ARSP_THR ×√S, CA_ROTOR0_PX and FW_LND_FLALT ×S,
    FW_LND_FL_TIME ×√S. Thrust×S³ lives in the SDF ``motorConstant``, not here.
    Read-back-only ``?`` lines for FW_AIRSPD_* are replaced with explicit values.
    NAV_LOITER_RAD and other base mission/GPS lines stay as in the base file.
    """
    factors = factors_for(scale)
    stock_vals = {**_DEFAULT_STOCK, **(dict(stock) if stock else {})}
    scaled: dict[str, float] = {}
    for name in _VELOCITY_PARAMS:
        scaled[name] = float(stock_vals[name]) * factors.velocity
    for name in _LENGTH_PARAMS:
        scaled[name] = float(stock_vals[name]) * factors.length
    for name in _TIME_PARAMS:
        scaled[name] = float(stock_vals[name]) * factors.velocity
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
