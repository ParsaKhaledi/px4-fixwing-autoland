"""Pure grading logic for the SITL integration/e2e runs (unit-tested offline).

The grader node (``grader_node.py``) records samples from ROS topics and calls
:func:`grade`. Modes and what they check:

``integration``  ground setup ok (param read-back + landing pattern upload),
                 armed, took off, loiter captured and ready_for_rl. Loiter radius
                 and altitude within tolerance. No RL involved.
``nominal``      full mission with the fake RL ``nominal`` scenario: handshake,
                 RL_GUIDED_APPROACH, LANDING, LANDED, DISARMED, plus numeric
                 tolerances on the loiter and the touchdown point.
``failure``      a fake RL failure scenario: graded ONLY on the safe fallback
                 (FAILSAFE_LOITER entered, then RTL/hold or recovery, never
                 ABORTED, no crash). Never graded on mission tolerances.

All runs also check observation timestamps: delay >= 0 and bounded, PX4
sample time monotonic.
"""

from __future__ import annotations

import itertools
import math
import os
from dataclasses import dataclass, field


@dataclass
class Tolerances:
    loiter_radius_m: float = 30.0
    loiter_alt_m: float = 10.0
    touchdown_along_m: float = 80.0
    touchdown_cross_m: float = 10.0
    max_obs_delay_s: float = 0.5
    min_loiter_samples: int = 100

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Tolerances:
        """Per-job overrides via E2E_* env vars (e.g. E2E_TOUCHDOWN_ALONG_M=60)."""
        env = dict(os.environ) if env is None else env
        t = cls()
        mapping = {
            "E2E_LOITER_RADIUS_TOL_M": "loiter_radius_m",
            "E2E_LOITER_ALT_TOL_M": "loiter_alt_m",
            "E2E_TOUCHDOWN_ALONG_M": "touchdown_along_m",
            "E2E_TOUCHDOWN_CROSS_M": "touchdown_cross_m",
            "E2E_MAX_OBS_DELAY_S": "max_obs_delay_s",
        }
        for key, attr in mapping.items():
            if key in env and env[key].strip():
                setattr(t, attr, float(env[key]))
        return t


@dataclass
class StatusSample:
    t: float
    state: str
    ready_for_rl: bool
    detail: str = ""


@dataclass
class ObsSample:
    t_receive: float
    t_stamp: float
    px4_us: int
    state: str
    north: float
    east: float
    height: float
    along: float
    cross: float


@dataclass
class GradeResult:
    passed: bool
    mode: str
    checks: dict[str, bool] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def fit_circle(points: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Algebraic least-squares circle fit (Kasa). Returns (cx, cy, r)."""
    n = len(points)
    if n < 3:
        return math.nan, math.nan, math.nan
    sx = sum(p[0] for p in points) / n
    sy = sum(p[1] for p in points) / n
    suu = suv = svv = suuu = svvv = suvv = svuu = 0.0
    for x, y in points:
        u, v = x - sx, y - sy
        suu += u * u
        svv += v * v
        suv += u * v
        suuu += u**3
        svvv += v**3
        suvv += u * v * v
        svuu += v * u * u
    det = suu * svv - suv * suv
    if abs(det) < 1e-9:
        return math.nan, math.nan, math.nan
    b1 = 0.5 * (suuu + suvv)
    b2 = 0.5 * (svvv + svuu)
    uc = (b1 * svv - b2 * suv) / det
    vc = (suu * b2 - suv * b1) / det
    r = math.sqrt(uc * uc + vc * vc + (suu + svv) / n)
    return uc + sx, vc + sy, r


def _visited(statuses: list[StatusSample]) -> list[str]:
    seen: list[str] = []
    for s in statuses:
        if not seen or seen[-1] != s.state:
            seen.append(s.state)
    return seen


def grade(
    mode: str,
    statuses: list[StatusSample],
    obs: list[ObsSample],
    loiter_radius_cfg: float,
    loiter_alt_cfg: float,
    ground_setup_ok: bool | None,
    tol: Tolerances,
) -> GradeResult:
    """Grade one run. See module docstring for the modes."""
    res = GradeResult(False, mode)
    visited = _visited(statuses)
    res.notes.append("states: " + " > ".join(visited))
    c = res.checks

    # Timestamp sanity (all modes).
    delays = [o.t_receive - o.t_stamp for o in obs]
    c["obs_received"] = len(obs) > 0
    c["obs_delay_non_negative"] = bool(delays) and min(delays) >= -0.005
    c["obs_delay_bounded"] = bool(delays) and max(delays) <= tol.max_obs_delay_s
    px4 = [o.px4_us for o in obs if o.px4_us > 0]
    c["px4_time_monotonic"] = all(b >= a for a, b in itertools.pairwise(px4))
    if delays:
        res.metrics["obs_delay_max_s"] = max(delays)
        res.metrics["obs_delay_min_s"] = min(delays)
    c["never_aborted"] = "ABORTED" not in visited

    def loiter_checks() -> None:
        pts = [
            (o.north, o.east)
            for o in obs
            if o.state == "LOITER_WAIT_RL" and math.isfinite(o.north) and math.isfinite(o.east)
        ]
        ready_t = next((s.t for s in statuses if s.ready_for_rl), None)
        if ready_t is not None:
            pts = [(o.north, o.east) for o in obs if o.state == "LOITER_WAIT_RL" and o.t_receive >= ready_t]
        hs = [o.height for o in obs if o.state == "LOITER_WAIT_RL" and (ready_t is None or o.t_receive >= ready_t)]
        c["loiter_samples"] = len(pts) >= tol.min_loiter_samples
        _, _, r = fit_circle(pts)
        res.metrics["loiter_radius_fit_m"] = r
        res.metrics["loiter_radius_err_m"] = abs(r - loiter_radius_cfg) if math.isfinite(r) else math.inf
        c["loiter_radius"] = res.metrics["loiter_radius_err_m"] <= tol.loiter_radius_m
        alt_err = max((abs(h - loiter_alt_cfg) for h in hs), default=math.inf)
        res.metrics["loiter_alt_err_max_m"] = alt_err
        c["loiter_alt"] = alt_err <= tol.loiter_alt_m
        c["ready_for_rl"] = ready_t is not None

    if mode == "integration":
        c["ground_setup_ok"] = ground_setup_ok is True
        c["reached_loiter"] = "LOITER_WAIT_RL" in visited
        loiter_checks()
    elif mode == "nominal":
        c["ground_setup_ok"] = ground_setup_ok is True
        loiter_checks()
        order = ["TAKEOFF", "LOITER_WAIT_RL", "RL_GUIDED_APPROACH", "LANDING", "LANDED", "DISARMED"]
        idx = [visited.index(s) if s in visited else -1 for s in order]
        c["nominal_sequence"] = all(i >= 0 for i in idx) and idx == sorted(idx)
        c["no_failsafe"] = not any(s.startswith("FAILSAFE") for s in visited)
        landed = [o for o in obs if o.state in ("LANDED", "DISARMED")]
        if landed:
            last = landed[-1]
            res.metrics["touchdown_along_m"] = last.along
            res.metrics["touchdown_cross_m"] = last.cross
            # along < 0 means past the touchdown point (rollout); allow that direction too.
            c["touchdown_along"] = abs(last.along) <= tol.touchdown_along_m
            c["touchdown_cross"] = abs(last.cross) <= tol.touchdown_cross_m
        else:
            c["touchdown_along"] = c["touchdown_cross"] = False
    elif mode == "failure":
        c["entered_failsafe_loiter"] = "FAILSAFE_LOITER" in visited or "FAILSAFE_RTL" in visited
        safe_end = visited[-1] if visited else ""
        c["safe_end_state"] = safe_end in (
            "FAILSAFE_RTL",
            "FAILSAFE_HOLD",
            "LANDED",
            "DISARMED",
            "RL_GUIDED_APPROACH",
            "LANDING",
        )
    else:
        res.notes.append(f"unknown mode {mode}")
        return res
    res.passed = all(c.values())
    return res
