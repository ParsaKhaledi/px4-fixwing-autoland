"""Parse the PX4 params file and compare it with values read back from PX4.

The same file is used by ``docker/px4_sitl/entrypoint.sh`` (to apply values) and
by the mission service (to prove they applied), so the two cannot drift.
"""

from __future__ import annotations

import math
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,15}$")  # PX4 names: <= 16 chars, upper case
READBACK_ONLY = "?"


class ParamsFileError(ValueError):
    """Raised for malformed params files."""


def resolve_params_file(
    params_file: str | None = None,
    *,
    model_scale: str | float | None = None,
) -> str:
    """Return the params path, selecting ``baked/s<S>.params`` when MODEL_SCALE≠1.

    Compose bind-mounts ``includes/px4_params``. Stock default
    ``gps_only_fw.params`` stays for S=1. An explicit non-stock name
    (rl_land, Autotune) is left unchanged.
    """
    path = params_file or os.environ.get("PX4_PARAMS_FILE") or "/px4_params/gps_only_fw.params"
    raw = model_scale if model_scale is not None else (os.environ.get("MODEL_SCALE") or "1")
    try:
        scale = float(raw)
    except (TypeError, ValueError):
        return path
    if abs(scale - 1.0) <= 1e-12:
        return path
    name = Path(path).name
    if name != "gps_only_fw.params":
        return path
    tag = f"s{scale:g}"
    return str(Path(path).parent / "baked" / f"{tag}.params")


@dataclass(frozen=True)
class ParamSpec:
    name: str
    value: float | None  # None = read back only

    @property
    def readback_only(self) -> bool:
        return self.value is None


def parse_params_text(text: str) -> list[ParamSpec]:
    """Parse ``NAME VALUE`` lines; raise :class:`ParamsFileError` listing all issues."""
    specs: list[ParamSpec] = []
    errors: list[str] = []
    seen: set[str] = set()
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            errors.append(f"line {lineno}: expected 'NAME VALUE', got {raw!r}")
            continue
        name, value = parts
        if not _NAME_RE.match(name):
            errors.append(f"line {lineno}: invalid PX4 param name {name!r}")
            continue
        if name in seen:
            errors.append(f"line {lineno}: duplicate param {name}")
            continue
        seen.add(name)
        if value == READBACK_ONLY:
            specs.append(ParamSpec(name, None))
            continue
        try:
            num = float(value)
        except ValueError:
            errors.append(f"line {lineno}: value for {name} is not a number: {value!r}")
            continue
        if not math.isfinite(num):
            errors.append(f"line {lineno}: value for {name} is not finite")
            continue
        specs.append(ParamSpec(name, num))
    if errors:
        raise ParamsFileError("; ".join(errors))
    return specs


def load_params_file(path: str | Path) -> list[ParamSpec]:
    return parse_params_text(Path(path).read_text(encoding="utf-8"))


@dataclass(frozen=True)
class ReadbackResult:
    ok: bool
    mismatches: dict[str, tuple[float | None, float | None]]  # name -> (expected, actual)
    values: dict[str, float | None]


def compare_readback(
    specs: list[ParamSpec], actual: dict[str, float | None], rel_tol: float = 1e-4, abs_tol: float = 1e-4
) -> ReadbackResult:
    """Compare expected values with what PX4 reported (None = not received)."""
    mismatches: dict[str, tuple[float | None, float | None]] = {}
    for spec in specs:
        got = actual.get(spec.name)
        if got is None:
            mismatches[spec.name] = (spec.value, None)
        elif spec.value is not None and not math.isclose(spec.value, got, rel_tol=rel_tol, abs_tol=abs_tol):
            mismatches[spec.name] = (spec.value, got)
    return ReadbackResult(not mismatches, mismatches, dict(actual))


def consistency_problems(
    values: Mapping[str, float | None], loiter_radius_m: float, eas_min: float, eas_max: float
) -> list[str]:
    """Cross-check PX4 params against mission.yaml (fail fast before takeoff)."""
    problems: list[str] = []
    rad = values.get("NAV_LOITER_RAD")
    if rad is not None and not math.isclose(rad, loiter_radius_m, abs_tol=0.5):
        problems.append(f"NAV_LOITER_RAD={rad} differs from loiter.radius_m={loiter_radius_m}")
    amin, amax = values.get("FW_AIRSPD_MIN"), values.get("FW_AIRSPD_MAX")
    if amin is not None and eas_min < amin:
        problems.append(f"limits.eas_min_mps={eas_min} is below FW_AIRSPD_MIN={amin}")
    if amax is not None and eas_max > amax:
        problems.append(f"limits.eas_max_mps={eas_max} is above FW_AIRSPD_MAX={amax}")
    return problems
