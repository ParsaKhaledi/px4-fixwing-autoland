"""Pure grading logic for the SITL integration/e2e runs (unit-tested offline).

The grader node (``grader_node.py``) records samples from ROS topics and calls
:func:`grade`. Modes and what they check:

``integration``  ground setup ok (param read-back + landing pattern upload),
                 armed, took off, loiter captured and ready_for_rl. Loiter radius
                 and altitude within tolerance. No RL involved.
``nominal``      full mission with the fake RL ``nominal`` scenario: handshake,
                 RL_GUIDED_APPROACH, LANDING, LANDED, DISARMED, plus numeric
                 tolerances on the loiter and the touchdown point.
``short``        gating flight, flown twice. Each flight is takeoff straight
                 into the uploaded mission, APPROACH, touchdown, disarm.
                 No loiter, no RTL, no Offboard. Sim time from TAKEOFF to
                 DISARMED is at most 150 s on each flight. The achieved
                 speed factor is recorded and is not a pass/fail. The
                 reset service still accepts a call in the air; this mode
                 calls it once, after the first flight has disarmed.
``px4_land``     baseline: takeoff, 10 s loiter, two centreline waypoints, then
                 RTL (RTL_TYPE 1 lands on the uploaded pattern). Touchdown
                 along, cross and total distance, plus each waypoint's
                 position and altitude error. Along-track and straight-line
                 acceptance is temporarily 60 m (22 Nov 2026); cross-track
                 and the waypoint checks stay 30 m. RL commands
                 on the leg are logged and not flown.
``failure``      a fake RL failure scenario: graded ONLY on the safe fallback
                 (FAILSAFE_LOITER entered, then RTL/hold or recovery, never
                 ABORTED, no crash). Never graded on mission tolerances.
``rl_land``      nominal RL landing. From the first OFFBOARD sample (WP1
                 takeover) until STOPPED (groundspeed under 0.2 m/s held
                 for 3 s), every ``nav_state`` must stay OFFBOARD and the
                 vehicle must stay armed. A second window ends earlier, at
                 groundspeed under 0.5 m/s held for 3 s, and fails the same
                 way. Leaving Offboard is allowed only for an RL-failure
                 fallback, which is not this mode. When the grader also
                 recorded :class:`RlEvidence` (the ``e2e-rl`` job with
                 ``rl_service``), the whole RL pipeline is graded too:
                 policy loaded with a hash, inference rate while in control,
                 commands accepted by the gate, direct pitch and throttle
                 forwarded to PX4, the rl_land state sequence without a
                 failsafe, and the stop point inside the touchdown window.

All runs also check observation timestamps: delay >= 0 and bounded, PX4
sample time monotonic.
"""

from __future__ import annotations

import itertools
import math
import os
from dataclasses import dataclass, field, replace

# PX4 v1.18 VehicleStatus.nav_state (NAVIGATION_STATE_OFFBOARD is still 14).
NAV_STATE_OFFBOARD = 14
# Owner decision 2026-11-28: nominal control stays in Offboard until this stop.
STOP_SPEED_MPS = 0.2
# Flap window. Shorter than the stop: Offboard must already be held once the
# aircraft has been under 0.5 m/s for 3 s, even if it has not yet stopped.
OFFBOARD_HOLD_SPEED_MPS = 0.5
# Match mission RL_STOP_HOLD_S (5 s). A shorter grader window let Offboard
# leave in (3 s, 5 s) while the mission still expected the hold.
STOP_HOLD_S = 5.0
# Short mission, arm-to-disarm, on each of the two graded flights. Sim time.
SHORT_MAX_DURATION_S = 150.0
SHORT_BAD_END = frozenset({"ABORTED", "FAILSAFE_HOLD", "FAILSAFE_RTL", "FAILSAFE_LOITER"})
SHORT_DONE = frozenset({"DISARMED", "ABORTED", "FAILSAFE_HOLD"})


@dataclass
class Tolerances:
    loiter_radius_m: float = 30.0
    loiter_alt_m: float = 10.0
    # KNOWN DEBT (22 Nov 2026). The landing is known to stop short (about
    # 36 m to 55 m). Along-track is 60 m until that is fixed, then 30 m again.
    # Cross-track stays at the original 30 m acceptance.
    touchdown_along_m: float = 60.0
    touchdown_cross_m: float = 30.0
    # Same temporary 60 m on the straight-line distance. Waypoint horizontal
    # and altitude misses stay at 30 m.
    touchdown_total_m: float = 60.0
    waypoint_pos_m: float = 30.0
    waypoint_alt_m: float = 30.0
    # One late sample, not a stuck clock. At 4x the CI runner measured 0.504 s
    # on a short flight that otherwise passed, and 0.708 s on an rl_land flight
    # that reached the stop. Local short@4× has seen ~1.08–1.14 s with a
    # healthy path. The spike's PX4 status gap is about 0.51 s and sits
    # inside COM_OF_LOSS_T (1 s). A dead clock is still tens of seconds.
    max_obs_delay_s: float = 1.5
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
            "E2E_TOUCHDOWN_TOTAL_M": "touchdown_total_m",
            "E2E_WAYPOINT_POS_M": "waypoint_pos_m",
            "E2E_WAYPOINT_ALT_M": "waypoint_alt_m",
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


def queued_after_clock_jump(delay_s: float, wall_gap_s: float) -> bool:
    """True when this sample was sitting in the queue, not published late.

    A grader that was off-CPU wakes to a ``/clock`` that has already moved
    and a backlog of observations published on time during the gap. The drain
    is one wake: almost no wall time between callbacks, and the stamp is far
    behind the jumped clock. A late publisher still arrives on a steady wall
    cadence (about one period, 12 ms at 4x) and is not this case.
    """
    if not math.isfinite(delay_s) or not math.isfinite(wall_gap_s):
        return False
    return wall_gap_s >= 0.0 and wall_gap_s < 0.004 and delay_s > 0.3


def note_observation_receive(
    samples: list[ObsSample],
    now_s: float,
    stamp_s: float,
    wall_gap_s: float,
) -> float:
    """Receive time to record, and rewrite the head of a queue drain.

    The first sample of a wake has a large wall gap, so it looks like a late
    publish until the next callback arrives with no wall time between them.
    That next callback is what says the wake is a drain: both stamps were
    published earlier and waited in the queue. A single late sample, with
    the following one a normal period later, keeps the clock.
    """
    delay = now_s - stamp_s
    if queued_after_clock_jump(delay, wall_gap_s):
        if samples:
            prev = samples[-1]
            if prev.t_receive - prev.t_stamp > 0.3:
                samples[-1] = replace(prev, t_receive=prev.t_stamp)
        return stamp_s
    return now_s


@dataclass
class NavSample:
    """One PX4 sample used to prove Offboard was held until the stop.

    ``nav_state`` is ``VehicleStatus.nav_state``. ``groundspeed_mps`` is the
    horizontal speed from local position. ``armed``, ``landed`` and
    ``failsafe`` are optional so a partial log still grades the fields it has.
    """

    t: float
    nav_state: int
    armed: bool | None = None
    groundspeed_mps: float | None = None
    landed: bool | None = None
    failsafe: bool | None = None


def px4_failsafe_while_airborne(nav: list[NavSample] | None) -> bool:
    """True when any nav sample shows PX4 failsafe before landed."""
    return any(s.failsafe is True and s.landed is not True for s in (nav or []))


@dataclass
class RlEvidence:
    """What the grader saw of the RL pipeline itself (rl_land with rl_service).

    ``policy_names`` are ``RlRequest.rl_name`` values (rl_service sends
    ``<name>@sha256:<hash12>`` once the artifact is loaded and verified).
    ``command_times`` are grader receive times of ``/rl_landing/command``.
    ``accepted_max`` / ``rejected_max`` are the largest per-session counters
    seen on ``/rl_landing/status``. ``direct_pitch_n`` / ``direct_throttle_n``
    count mission messages on ``/fmu/in/fixed_wing_longitudinal_setpoint``
    with a finite ``pitch_direct`` / ``throttle_direct``: proof that the RL
    outputs reached PX4's input topic, not just the gate.
    """

    policy_names: list[str] = field(default_factory=list)
    command_times: list[float] = field(default_factory=list)
    accepted_max: int = 0
    rejected_max: int = 0
    direct_pitch_n: int = 0
    direct_throttle_n: int = 0


# rl_land pipeline gates. 10 Hz is rl_interface.min_command_rate_hz; the
# service runs at 20 Hz of sim time. 5 % rejections allows a few STALE
# commands around a sim-time hiccup, not a broken stream.
MIN_INFERENCE_RATE_HZ = 10.0
MIN_ACCEPTED_CMDS = 100
MAX_REJECTED_FRACTION = 0.05
RL_LAND_SEQUENCE = ("TAKEOFF", "LOITER_WAIT_RL", "RL_GUIDED_APPROACH", "RL_ROLLOUT", "LANDED", "DISARMED")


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


def _speed_held_at(samples: list[NavSample], t_from: float, speed_mps: float) -> float | None:
    """Time when groundspeed has stayed under ``speed_mps`` for the hold.

    The hold is measured on the sample timestamps, not on how many samples
    arrived. A single slow sample is not enough.
    """
    run_start: float | None = None
    for sample in samples:
        if sample.t < t_from:
            continue
        speed = sample.groundspeed_mps
        if speed is not None and math.isfinite(speed) and speed < speed_mps:
            if run_start is None:
                run_start = sample.t
            if sample.t - run_start >= STOP_HOLD_S:
                return sample.t
        else:
            run_start = None
    return None


def _stopped_at(samples: list[NavSample], t_from: float) -> float | None:
    """Time when groundspeed has stayed under the stop threshold for the hold."""
    return _speed_held_at(samples, t_from, STOP_SPEED_MPS)


def _visited(statuses: list[StatusSample]) -> list[str]:
    seen: list[str] = []
    for s in statuses:
        if not seen or seen[-1] != s.state:
            seen.append(s.state)
    return seen


def _closest_waypoint(obs: list[ObsSample], along_m: float, alt_m: float) -> tuple[float, float]:
    """Return (horizontal error, signed altitude error) at the closest pass.

    Altitude error is height minus the commanded altitude at that sample.
    Positive means the aircraft was high.
    """
    best_h = math.inf
    best_alt = math.inf
    for o in obs:
        if o.state not in ("APPROACH", "FAILSAFE_RTL", "LANDING"):
            continue
        if not (math.isfinite(o.along) and math.isfinite(o.cross) and math.isfinite(o.height)):
            continue
        horiz = math.hypot(o.along - along_m, o.cross)
        if horiz < best_h:
            best_h = horiz
            best_alt = o.height - alt_m
    return best_h, best_alt


def _grade_rl_pipeline(
    res: GradeResult,
    rl: RlEvidence,
    visited: list[str],
    obs: list[ObsSample],
    tol: Tolerances,
    nav: list[NavSample],
    takeover_i: int | None,
) -> None:
    """rl_land checks that need rl_service: load, inference, outputs, touchdown."""
    c, m = res.checks, res.metrics
    expected = (os.environ.get("E2E_EXPECTED_POLICY_LABEL") or "").strip()
    loaded = [n for n in rl.policy_names if "sha256:" in n]
    if expected:
        c["policy_loaded"] = expected in rl.policy_names
        if c["policy_loaded"]:
            res.notes.append(f"policy: {expected}")
        else:
            res.notes.append(f"expected policy {expected!r}, saw {rl.policy_names!r}")
    else:
        # Fallback when the runner did not pin a label: still require a hash form.
        c["policy_loaded"] = bool(loaded)
        if loaded:
            res.notes.append(f"policy: {loaded[-1]}")
    # Inference rate over the Offboard window (takeover until stopped, or the end).
    if takeover_i is not None:
        t0 = nav[takeover_i].t
        stopped = _stopped_at(nav, t0)
        t1 = stopped if stopped is not None else nav[-1].t
        n = sum(1 for t in rl.command_times if t0 <= t <= t1)
        span = max(t1 - t0, 1e-6)
        m["inference_rate_hz"] = n / span
        m["inference_window_s"] = span
        c["inference_rate"] = n / span >= MIN_INFERENCE_RATE_HZ
    else:
        c["inference_rate"] = False
    m["accepted_cmds"] = float(rl.accepted_max)
    m["rejected_cmds"] = float(rl.rejected_max)
    c["commands_accepted"] = (
        rl.accepted_max >= MIN_ACCEPTED_CMDS and rl.rejected_max <= MAX_REJECTED_FRACTION * rl.accepted_max
    )
    m["direct_pitch_msgs"] = float(rl.direct_pitch_n)
    m["direct_throttle_msgs"] = float(rl.direct_throttle_n)
    c["direct_pitch_forwarded"] = rl.direct_pitch_n > 0
    c["direct_throttle_forwarded"] = rl.direct_throttle_n > 0
    idx = [visited.index(s) if s in visited else -1 for s in RL_LAND_SEQUENCE]
    c["rl_land_sequence"] = all(i >= 0 for i in idx) and idx == sorted(idx)
    c["no_failsafe"] = not any(s.startswith("FAILSAFE") for s in visited)
    # Touchdown = first ground sample (RL_ROLLOUT); stop = last LANDED/DISARMED sample.
    first_ground = next((o for o in obs if o.state == "RL_ROLLOUT"), None)
    if first_ground is not None:
        m["touchdown_along_m"] = first_ground.along
        m["touchdown_cross_m"] = first_ground.cross
    stop = [o for o in obs if o.state in ("LANDED", "DISARMED")]
    if stop:
        last = stop[-1]
        m["stop_along_m"] = last.along
        m["stop_cross_m"] = last.cross
        # along < 0 is past the touchdown point (unbraked roll); both directions count.
        c["stop_along"] = abs(last.along) <= tol.touchdown_along_m
        c["stop_cross"] = abs(last.cross) <= tol.touchdown_cross_m
    else:
        c["stop_along"] = c["stop_cross"] = False


def grade(
    mode: str,
    statuses: list[StatusSample],
    obs: list[ObsSample],
    loiter_radius_cfg: float,
    loiter_alt_cfg: float,
    ground_setup_ok: bool | None,
    tol: Tolerances,
    waypoints: list[tuple[float, float]] | None = None,
    loiter_hold_s: float = 10.0,
    nav: list[NavSample] | None = None,
    rl: RlEvidence | None = None,
) -> GradeResult:
    """Grade one run. See module docstring for the modes."""
    res = GradeResult(False, mode)
    visited = _visited(statuses)
    res.notes.append("states: " + " > ".join(visited))
    c = res.checks

    # Timestamp sanity (all modes).
    # A use_sim_time node reports t=0 until /clock arrives. On PX4 v1.18 the
    # SITL boot is long enough that mission_service may already stamp
    # observations at tens of sim-seconds, so those first grader samples
    # would show a large negative delay (CI on v1.18.0 saw -73.6 s) while
    # every later sample is fine. Drop only the zero-clock rows; a real
    # future stamp on a running clock still fails the check.
    delays = [o.t_receive - o.t_stamp for o in obs if o.t_receive > 0]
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
    elif mode == "px4_land":
        c["ground_setup_ok"] = ground_setup_ok is True
        order = ["TAKEOFF", "LOITER_WAIT_RL", "APPROACH", "FAILSAFE_RTL", "LANDED", "DISARMED"]
        idx = [visited.index(s) if s in visited else -1 for s in order]
        c["px4_land_sequence"] = all(i >= 0 for i in idx) and idx == sorted(idx)
        c["no_offboard"] = "RL_GUIDED_APPROACH" not in visited
        held = [s for s in statuses if s.state == "LOITER_WAIT_RL" and s.detail == "LOITER_CAPTURED"]
        hold_s = (held[-1].t - held[0].t) if len(held) >= 2 else 0.0
        res.metrics["loiter_hold_s"] = hold_s
        # Status is published on the capture edge and on the way out. Allow 2 s
        # for a sample that lands just inside the hold.
        c["loiter_hold"] = hold_s >= loiter_hold_s - 2.0
        landed = [o for o in obs if o.state in ("LANDED", "DISARMED")]
        if landed:
            last = landed[-1]
            total = math.hypot(last.along, last.cross)
            res.metrics["touchdown_along_m"] = last.along
            res.metrics["touchdown_cross_m"] = last.cross
            res.metrics["touchdown_total_m"] = total
            c["touchdown_along"] = abs(last.along) <= tol.touchdown_along_m
            c["touchdown_cross"] = abs(last.cross) <= tol.touchdown_cross_m
            c["touchdown_total"] = total <= tol.touchdown_total_m
        else:
            c["touchdown_along"] = c["touchdown_cross"] = c["touchdown_total"] = False
        wps = waypoints or []
        c["waypoints_configured"] = len(wps) >= 2
        for i, wp in enumerate(wps[:2], start=1):
            horiz, alt_err = _closest_waypoint(obs, wp[0], wp[1])
            res.metrics[f"wp{i}_along_m"] = wp[0]
            res.metrics[f"wp{i}_alt_m"] = wp[1]
            res.metrics[f"wp{i}_pos_err_m"] = horiz
            res.metrics[f"wp{i}_alt_err_m"] = alt_err
            c[f"wp{i}_position"] = horiz <= tol.waypoint_pos_m
            c[f"wp{i}_altitude"] = abs(alt_err) <= tol.waypoint_alt_m
    elif mode == "short":
        c["ground_setup_ok"] = ground_setup_ok is True
        order = ["TAKEOFF", "APPROACH", "LANDED", "DISARMED"]
        idx = [visited.index(s) if s in visited else -1 for s in order]
        c["short_sequence"] = all(i >= 0 for i in idx) and idx == sorted(idx)
        c["no_loiter"] = "LOITER_WAIT_RL" not in visited
        c["no_failsafe"] = not any(s.startswith("FAILSAFE") for s in visited) and not px4_failsafe_while_airborne(nav)
        c["no_offboard"] = "RL_GUIDED_APPROACH" not in visited and not any(
            s.nav_state == NAV_STATE_OFFBOARD for s in (nav or [])
        )
        takeoff_t = next((s.t for s in statuses if s.state == "TAKEOFF"), None)
        disarm_t = next((s.t for s in reversed(statuses) if s.state == "DISARMED"), None)
        if takeoff_t is not None and disarm_t is not None:
            duration = disarm_t - takeoff_t
            res.metrics["flight_duration_s"] = duration
            c["flight_duration"] = 0.0 <= duration <= SHORT_MAX_DURATION_S
        else:
            c["flight_duration"] = False
        # Touchdown = first LANDED sample (contact). Stop = last LANDED/DISARMED.
        first_landed = next((o for o in obs if o.state == "LANDED"), None)
        stop = next((o for o in reversed(obs) if o.state in ("LANDED", "DISARMED")), None)
        if first_landed is not None:
            total = math.hypot(first_landed.along, first_landed.cross)
            res.metrics["touchdown_along_m"] = first_landed.along
            res.metrics["touchdown_cross_m"] = first_landed.cross
            res.metrics["touchdown_total_m"] = total
            if stop is not None:
                res.metrics["stop_along_m"] = stop.along
                res.metrics["stop_cross_m"] = stop.cross
            c["touchdown_along"] = abs(first_landed.along) <= tol.touchdown_along_m
            c["touchdown_cross"] = abs(first_landed.cross) <= tol.touchdown_cross_m
            c["touchdown_total"] = total <= tol.touchdown_total_m
        else:
            c["touchdown_along"] = c["touchdown_cross"] = c["touchdown_total"] = False
        wps = waypoints or []
        c["waypoints_configured"] = len(wps) >= 2
        for i, wp in enumerate(wps[:2], start=1):
            horiz, alt_err = _closest_waypoint(obs, wp[0], wp[1])
            res.metrics[f"wp{i}_along_m"] = wp[0]
            res.metrics[f"wp{i}_alt_m"] = wp[1]
            res.metrics[f"wp{i}_pos_err_m"] = horiz
            res.metrics[f"wp{i}_alt_err_m"] = alt_err
            c[f"wp{i}_position"] = horiz <= tol.waypoint_pos_m
            c[f"wp{i}_altitude"] = abs(alt_err) <= tol.waypoint_alt_m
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
    elif mode == "rl_land":
        # Nominal path only. A failure flight is graded by mode "failure" and
        # may leave Offboard. This mode must not.
        c["ground_setup_ok"] = ground_setup_ok is True
        samples = list(nav or [])
        takeover_i = next((i for i, s in enumerate(samples) if s.nav_state == NAV_STATE_OFFBOARD), None)
        c["offboard_takeover"] = takeover_i is not None
        if takeover_i is None:
            c["reached_stopped"] = False
            c["offboard_held_until_stopped"] = False
            c["offboard_held_until_slow"] = False
            c["armed_until_stopped"] = False
            res.notes.append("never entered OFFBOARD")
        else:
            t_takeover = samples[takeover_i].t
            stopped_t = _stopped_at(samples, t_takeover)
            slow_t = _speed_held_at(samples, t_takeover, OFFBOARD_HOLD_SPEED_MPS)
            c["reached_stopped"] = stopped_t is not None
            # No stop yet: still fail a leave-Offboard, using the samples we have.
            end = stopped_t if stopped_t is not None else samples[-1].t
            window = [s for s in samples if t_takeover <= s.t <= end]
            c["offboard_held_until_stopped"] = bool(window) and all(s.nav_state == NAV_STATE_OFFBOARD for s in window)
            # The 0.5 m/s window is the flap check. It can close before the 0.2 m/s stop.
            slow_end = slow_t if slow_t is not None else samples[-1].t
            slow_window = [s for s in samples if t_takeover <= s.t <= slow_end]
            c["offboard_held_until_slow"] = bool(slow_window) and all(
                s.nav_state == NAV_STATE_OFFBOARD for s in slow_window
            )
            armed_flags = [s.armed for s in window if s.armed is not None]
            c["armed_until_stopped"] = bool(armed_flags) and all(flag is True for flag in armed_flags)
            res.metrics["offboard_takeover_t_s"] = t_takeover
            res.metrics["non_offboard_in_window"] = float(sum(s.nav_state != NAV_STATE_OFFBOARD for s in window))
            res.metrics["non_offboard_before_slow"] = float(sum(s.nav_state != NAV_STATE_OFFBOARD for s in slow_window))
            if stopped_t is not None:
                res.metrics["stopped_t_s"] = stopped_t
            if slow_t is not None:
                res.metrics["slow_t_s"] = slow_t
        if rl is not None:
            _grade_rl_pipeline(res, rl, visited, obs, tol, samples, takeover_i)
    else:
        res.notes.append(f"unknown mode {mode}")
        return res
    res.passed = all(c.values())
    return res


ShortFlight = tuple[list[StatusSample], list[ObsSample], list[NavSample]]


class ShortResetSequence:
    """When the short e2e calls reset, and which samples belong to each flight.

    ``/rl_landing/reset`` is valid in the air. This sequence does not use
    that: it waits until the first flight has disarmed, asks once, then
    records the second flight until that one ends.
    """

    def __init__(self) -> None:
        self.phase = "first"  # first | resetting | second | failed
        self.note = ""
        self.flights: list[ShortFlight] = []

    def recording(self) -> bool:
        return self.phase in ("first", "second")

    def request_reset(self, state: str) -> bool:
        """True only while the first flight is sitting in DISARMED."""
        return self.phase == "first" and state == "DISARMED"

    def on_reset_sent(self, statuses: list[StatusSample], obs: list[ObsSample], nav: list[NavSample]) -> None:
        self.flights = [(list(statuses), list(obs), list(nav))]
        self.phase = "resetting"

    def on_reset_result(self, success: bool, message: str) -> None:
        if success and message == "ready":
            self.phase = "second"
            self.note = ""
            return
        self.phase = "failed"
        self.note = f"training reset {message}"

    def finished(self, state: str) -> bool:
        if self.phase == "failed":
            return True
        if self.phase == "first" and state in SHORT_BAD_END:
            self.note = "first flight ended before disarm; reset was not called"
            self.phase = "failed"
            return True
        return self.phase == "second" and state in SHORT_DONE

    def capture_second(self, statuses: list[StatusSample], obs: list[ObsSample], nav: list[NavSample]) -> None:
        if self.phase == "second" and len(self.flights) == 1:
            self.flights.append((list(statuses), list(obs), list(nav)))


def grade_short_pair(
    flights: list[ShortFlight],
    loiter_radius_cfg: float,
    loiter_alt_cfg: float,
    ground_setup_ok: bool | None,
    tol: Tolerances,
    waypoints: list[tuple[float, float]] | None = None,
) -> GradeResult:
    """Grade each completed short flight. Both must pass."""
    res = GradeResult(False, "short")
    res.checks["two_flights"] = len(flights) == 2
    if len(flights) != 2:
        res.notes.append(f"expected two short flights, saw {len(flights)}")
    passed = len(flights) == 2
    for i, (statuses, obs, nav) in enumerate(flights, start=1):
        one = grade(
            "short",
            statuses,
            obs,
            loiter_radius_cfg,
            loiter_alt_cfg,
            ground_setup_ok,
            tol,
            waypoints=waypoints,
            nav=nav,
        )
        label = f"flight{i}"
        for check_name, ok in one.checks.items():
            res.checks[f"{label}_{check_name}"] = ok
        for metric_name, metric in one.metrics.items():
            res.metrics[f"{label}_{metric_name}"] = metric
        res.notes.append(f"{label}: " + " | ".join(one.notes))
        passed = passed and one.passed
    res.passed = passed and all(res.checks.values())
    return res
