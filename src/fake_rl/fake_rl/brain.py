"""ROS-free decision logic of the fake RL service.

:class:`FakeRlBrain` consumes status/observation views and produces handshake
requests and guidance commands for one of the scripted scenarios below.

Scenarios (env ``FAKE_RL_SCENARIO``):

==================  ========================================================
nominal             handshake, guide to the approach gate, let PX4 land
silent              sends TAKEOVER but never a command (takeover must cancel)
garbage             sends commands full of NaN / impossible values
stale               commands stamped 1 s in the past (rejected as STALE)
too_early           streams commands before the mission is ready, never
                    sends TAKEOVER (all must be rejected, mission keeps loitering)
wrong_session       uses a wrong session_id (rejected as WRONG_SESSION)
dropout             nominal, then goes silent mid-approach (RL lost -> loiter
                    -> RTL fallback since it never comes back)
abort               nominal, then sends ABORT mid-approach
blip                nominal, silent for 2 s mid-approach, then re-handshakes on
                    the new session and finishes the approach (recovery path)
==================  ========================================================
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

SCENARIOS = ("nominal", "silent", "garbage", "stale", "too_early", "wrong_session", "dropout", "abort", "blip")

# Request codes (rl_landing_interfaces/msg/RlRequest)
HELLO, TAKEOVER, RELEASE, ABORT = 0, 1, 2, 3
STATE_LOITER_WAIT_RL, STATE_RL_GUIDED_APPROACH, STATE_FAILSAFE_LOITER = 4, 5, 9
NAN = float("nan")


@dataclass
class StatusView:
    state: int
    session_id: str
    ready_for_rl: bool
    rl_in_control: bool


@dataclass
class ObsView:
    seq: int
    runway_along_m: float
    runway_cross_m: float
    height_above_touchdown_m: float
    course_rad: float
    runway_heading_rad: float
    gate_along_m: float
    gate_height_m: float


@dataclass
class CommandOut:
    stamp_s: float
    seq: int
    obs_seq: int
    session_id: str
    course_rad: float = NAN
    airspeed_direction_rad: float = NAN
    lateral_accel_mps2: float = NAN
    altitude_m: float = NAN
    height_rate_mps: float = NAN
    equivalent_airspeed_mps: float = NAN


@dataclass
class RequestOut:
    request: int
    session_id: str


def wrap_pi(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def guidance(
    obs: ObsView,
    cruise_alt_m: float = 80.0,
    eas_mps: float = 15.0,
    lookahead_m: float = 250.0,
    intercept_extra_m: float = 700.0,
) -> tuple[float, float, float]:
    """Simple deterministic approach guidance -> (course_rad, altitude_m, eas).

    1. If not yet well established on the extended centreline, fly towards an
       intercept point ``intercept_extra_m`` beyond the gate.
    2. Then track the centreline with a lookahead law and descend on the glide
       path (never below the gate height before the gate).
    """
    rh = obs.runway_heading_rad
    along, cross = obs.runway_along_m, obs.runway_cross_m
    intercept_along = obs.gate_along_m + intercept_extra_m
    aligned = abs(wrap_pi(obs.course_rad - rh)) < math.radians(35)
    established = along > obs.gate_along_m + 100 and abs(cross) < 120 and aligned
    if not established and along < intercept_along + 400 and not (aligned and along > obs.gate_along_m):
        # Bearing from vehicle to intercept point, in runway frame then to NED.
        d_along = along - intercept_along  # >0: vehicle is beyond the intercept point
        d_cross = -cross
        # Runway frame: forward (towards touchdown) = -along; right = cross.
        fwd, right = d_along, d_cross
        course = wrap_pi(rh + math.atan2(right, fwd))
        if math.hypot(d_along, d_cross) < 150:
            course = wrap_pi(rh - math.atan2(cross, lookahead_m))
        alt = cruise_alt_m
    else:
        course = wrap_pi(rh - math.atan2(cross, lookahead_m))
        glide = math.tan(math.radians(5.0))
        alt = min(cruise_alt_m, max(obs.gate_height_m, along * glide))
    return course, alt, eas_mps


@dataclass
class FakeRlBrain:
    """Scenario-driven fake RL. Call :meth:`tick` at the command rate."""

    scenario: str = "nominal"
    dropout_after_s: float = 15.0
    name: str = "fake_rl"
    #: wait this long after ``ready_for_takeover`` before asking (lets the demo show a loiter orbit)
    takeover_delay_s: float = 0.0
    ready_since_s: float | None = None
    status: StatusView | None = None
    obs: ObsView | None = None
    seq: int = 0
    takeover_sent_for: str = ""
    control_since_s: float | None = None
    events: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario {self.scenario!r}; choose from {SCENARIOS}")

    def on_status(self, st: StatusView) -> None:
        self.status = st

    def on_observation(self, obs: ObsView) -> None:
        self.obs = obs

    def tick(self, now_s: float) -> tuple[RequestOut | None, CommandOut | None]:
        st, obs = self.status, self.obs
        if st is None or obs is None:
            return None, None
        req: RequestOut | None = None
        sc = self.scenario

        # --- handshake ---
        if st.ready_for_rl and self.ready_since_s is None:
            self.ready_since_s = now_s
        elif not st.ready_for_rl:
            self.ready_since_s = None
        waited = self.ready_since_s is not None and now_s - self.ready_since_s >= self.takeover_delay_s
        if (
            sc != "too_early"
            and st.ready_for_rl
            and waited
            and st.session_id
            and self.takeover_sent_for != st.session_id
        ):
            if sc == "dropout" and self.control_since_s is not None:
                pass  # a dropped RL never comes back
            else:
                sid = st.session_id + "-x" if sc == "wrong_session" else st.session_id
                req = RequestOut(TAKEOVER, sid)
                self.takeover_sent_for = st.session_id
                self.events.append(f"takeover:{st.session_id}")

        if st.rl_in_control and self.control_since_s is None:
            self.control_since_s = now_s
        in_ctrl_for = 0.0 if self.control_since_s is None else now_s - self.control_since_s

        # --- command generation per scenario ---
        if sc == "silent":
            return req, None
        if sc == "too_early":
            if st.state >= STATE_RL_GUIDED_APPROACH and st.state != STATE_FAILSAFE_LOITER:
                return None, None
            return None, self._cmd(now_s, obs, st.session_id or "none")
        sending = (self.takeover_sent_for == st.session_id and st.session_id) or st.rl_in_control
        if not sending:
            return req, None
        if sc == "dropout" and self.control_since_s is not None and in_ctrl_for > self.dropout_after_s:
            return req, None
        if (
            sc == "blip"
            and self.control_since_s is not None
            and self.dropout_after_s < in_ctrl_for < self.dropout_after_s + 2.0
            and "blip" not in self.events
        ):
            if not st.rl_in_control:
                self.events.append("blip")  # mission noticed; next session gets a TAKEOVER
            return req, None
        if sc == "abort" and self.control_since_s is not None and in_ctrl_for > self.dropout_after_s:
            if "abort" not in self.events:
                self.events.append("abort")
                return RequestOut(ABORT, st.session_id), None
            return req, None
        if sc == "garbage":
            self.seq += 1
            return req, CommandOut(
                now_s, self.seq, obs.seq, st.session_id, course_rad=NAN, altitude_m=1e9, equivalent_airspeed_mps=-5.0
            )
        cmd = self._cmd(
            now_s - (1.0 if sc == "stale" else 0.0), obs, st.session_id + ("-x" if sc == "wrong_session" else "")
        )
        return req, cmd

    def _cmd(self, stamp: float, obs: ObsView, session: str) -> CommandOut:
        course, alt, eas = guidance(obs)
        self.seq += 1
        return CommandOut(
            stamp, self.seq, obs.seq, session, course_rad=course, altitude_m=alt, equivalent_airspeed_mps=eas
        )
