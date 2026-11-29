"""ROS-free core of the RL service: handshake plus the inference loop.

:class:`RlClient` is driven by the node at a fixed sim-time rate (20 Hz).
Each :meth:`RlClient.tick` may return one handshake request and one command:

1. ``HELLO`` every ``hello_period_s`` with ``rl_name = <policy>@sha256:<12>``,
   so the mission log and the e2e grader both record which artifact flies.
2. ``TAKEOVER`` once per session, as soon as ``ready_for_rl`` is true.
3. From the TAKEOVER on (the mission's warm-up needs commands before it
   switches PX4 to Offboard) until the mission takes control away, one
   inference per tick on the newest observation. Nothing is sent when that
   observation is older than ``max_obs_age_s``: the mission must then see
   the RL as lost, not get a command built from stale data.

The same session is never re-taken after the mission took control away
(touchdown -> LANDED, or a failsafe). A failsafe opens a new session, and that
one is taken over again (recovery), with the policy reset.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from .loader import LoadedPolicy
from .policy import PolicyAction, PolicyObservation

HELLO, TAKEOVER = 0, 1


@dataclass(frozen=True)
class StatusView:
    state: int
    session_id: str
    ready_for_rl: bool
    rl_in_control: bool


@dataclass(frozen=True)
class RequestOut:
    request: int
    session_id: str


@dataclass(frozen=True)
class CommandOut:
    stamp_s: float
    seq: int
    obs_seq: int
    session_id: str
    action: PolicyAction


@dataclass
class InferenceStats:
    """Counts and timing of :meth:`Policy.act` calls (sim time for the rate, wall for latency)."""

    count: int = 0
    first_s: float | None = None
    last_s: float | None = None
    total_ms: float = 0.0
    max_ms: float = 0.0
    skipped_stale_obs: int = 0

    @property
    def rate_hz(self) -> float:
        if self.first_s is None or self.last_s is None or self.last_s <= self.first_s:
            return 0.0
        return (self.count - 1) / (self.last_s - self.first_s)

    @property
    def mean_ms(self) -> float:
        return self.total_ms / self.count if self.count else 0.0

    def as_dict(self) -> dict[str, float | int]:
        return {
            "count": self.count,
            "rate_hz": round(self.rate_hz, 3),
            "mean_ms": round(self.mean_ms, 4),
            "max_ms": round(self.max_ms, 4),
            "skipped_stale_obs": self.skipped_stale_obs,
        }


class RlClient:
    """See module docstring."""

    def __init__(
        self,
        loaded: LoadedPolicy,
        *,
        hello_period_s: float = 5.0,
        max_obs_age_s: float = 0.5,
        perf_counter: Callable[[], float] = time.perf_counter,
    ) -> None:
        self.loaded = loaded
        self.hello_period_s = hello_period_s
        self.max_obs_age_s = max_obs_age_s
        self._perf = perf_counter
        self.status: StatusView | None = None
        self.obs: PolicyObservation | None = None
        self.obs_rx_s = float("-inf")
        self.seq = 0
        self.takeover_sent_for = ""
        self.had_control_for = ""
        self.last_hello_s: float | None = None
        self.stats = InferenceStats()
        self.last_action: PolicyAction | None = None
        self.phase_log: list[tuple[float, str]] = []

    def on_status(self, st: StatusView) -> None:
        self.status = st
        if st.rl_in_control and st.session_id:
            self.had_control_for = st.session_id

    def on_observation(self, obs: PolicyObservation, receive_s: float) -> None:
        self.obs = obs
        self.obs_rx_s = receive_s

    def tick(self, now_s: float) -> tuple[RequestOut | None, CommandOut | None]:
        st = self.status
        req: RequestOut | None = None
        if st is not None and st.ready_for_rl and st.session_id and self.takeover_sent_for != st.session_id:
            req = RequestOut(TAKEOVER, st.session_id)
            self.takeover_sent_for = st.session_id
            self.loaded.policy.reset()
        elif self.last_hello_s is None or now_s - self.last_hello_s >= self.hello_period_s:
            req = RequestOut(HELLO, st.session_id if st is not None else "")
            self.last_hello_s = now_s
        if st is None or not st.session_id or self.takeover_sent_for != st.session_id:
            return req, None
        # Control was ours in this session and the mission took it away: stop.
        if self.had_control_for == st.session_id and not st.rl_in_control:
            return req, None
        obs = self.obs
        if obs is None or now_s - self.obs_rx_s > self.max_obs_age_s or not obs.is_finite():
            self.stats.skipped_stale_obs += 1
            return req, None
        t0 = self._perf()
        action = self.loaded.policy.act(obs)
        dt_ms = (self._perf() - t0) * 1000.0
        s = self.stats
        s.count += 1
        s.total_ms += dt_ms
        s.max_ms = max(s.max_ms, dt_ms)
        if s.first_s is None:
            s.first_s = now_s
        s.last_s = now_s
        if self.last_action is None or self.last_action.phase != action.phase:
            self.phase_log.append((now_s, action.phase))
        self.last_action = action
        self.seq += 1
        return req, CommandOut(now_s, self.seq, obs.seq, st.session_id, action)
