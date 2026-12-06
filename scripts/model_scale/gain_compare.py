"""Compare Autotune gain dumps from 1× and 4× sim-speed bakes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class GainCompareResult:
    within_tolerance: bool
    prefer_four_x: bool
    diverged: tuple[str, ...]


def compare_autotune_gains(
    gains_one_x: Mapping[str, float],
    gains_four_x: Mapping[str, float],
    *,
    relative_tol: float = 0.05,
    abs_floor: float = 1e-6,
) -> GainCompareResult:
    """Return whether 4× matches 1× within relative_tol (default 5%).

    If every shared gain is within tolerance, prefer the 4× bake; otherwise keep 1×
    and list diverged parameter names.
    """
    names = sorted(set(gains_one_x) | set(gains_four_x))
    diverged: list[str] = []
    for name in names:
        if name not in gains_one_x or name not in gains_four_x:
            diverged.append(name)
            continue
        a = float(gains_one_x[name])
        b = float(gains_four_x[name])
        denom = max(abs(a), abs(b), abs_floor)
        if abs(a - b) / denom > relative_tol:
            diverged.append(name)
    ok = not diverged
    return GainCompareResult(within_tolerance=ok, prefer_four_x=ok, diverged=tuple(diverged))
