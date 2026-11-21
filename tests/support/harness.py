"""Closed-loop harness: mission state machine + fake RL brain + kinematic mock."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from fake_rl.brain import FakeRlBrain, ObsView, StatusView
from mission_service.config import MissionConfig
from mission_service.model import (
    ForwardSetpoint,
    MissionState,
    Px4Command,
    RequestGroundSetup,
    RlCommandIn,
    RlRequestIn,
    SetOffboardStream,
)
from mission_service.observation import build_observation
from mission_service.state_machine import MissionStateMachine

from .kinematic_mock import MockPx4


@dataclass
class RunResult:
    final_state: MissionState
    transitions: list[tuple[float, str, str, str]]
    mock: MockPx4
    sm: MissionStateMachine
    brain: FakeRlBrain | None
    px4_commands: list[str] = field(default_factory=list)

    @property
    def states(self) -> list[str]:
        return [t[2] for t in self.transitions]


def run_closed_loop(
    cfg: MissionConfig,
    scenario: str | None = "nominal",
    max_time_s: float = 900.0,
    dt: float = 0.05,
    dropout_after_s: float = 15.0,
    link_drop: tuple[float, float] | None = None,
    takeover_delay_s: float = 0.0,
) -> RunResult:
    """Run until a terminal state or ``max_time_s``. ``scenario=None`` = no RL at all."""
    mock = MockPx4(cfg)
    sm = MissionStateMachine(cfg, session_factory=_counter())
    brain = (
        FakeRlBrain(scenario, dropout_after_s=dropout_after_s, takeover_delay_s=takeover_delay_s) if scenario else None
    )
    offboard = False
    obs_seq = 0
    steps_per_obs = max(1, round(1.0 / (cfg.rl_interface.observation_rate_hz * dt)))
    pending_cmds: list[RlCommandIn] = []
    pending_reqs: list[RlRequestIn] = []
    k = 0
    terminal = {MissionState.DISARMED, MissionState.ABORTED, MissionState.FAILSAFE_HOLD}
    while mock.t < max_time_s:
        k += 1
        if link_drop is not None:
            mock.link_ok = not (link_drop[0] <= mock.t < link_drop[1])
        mock.step(dt)
        if offboard:
            mock.stream_heartbeat()
        snap = mock.snapshot()
        actions = sm.step(snap, pending_reqs, pending_cmds)
        pending_reqs, pending_cmds = [], []
        for a in actions:
            if isinstance(a, Px4Command):
                mock.command(a)
            elif isinstance(a, SetOffboardStream):
                offboard = a.enabled
                if offboard:
                    mock.stream_heartbeat()
            elif isinstance(a, ForwardSetpoint):
                mock.set_setpoint(a.setpoint)
            elif isinstance(a, RequestGroundSetup):
                pass  # mock reports ground_setup_ok=True
        if brain is not None and k % steps_per_obs == 0 and snap.link_ok:
            obs_seq += 1
            st = sm.status()
            o = build_observation(obs_seq, snap, cfg, sm.touchdown_alt(snap), sm.state, sm.rl_in_control, st.session_id)
            brain.on_status(StatusView(int(st.state), st.session_id, st.ready_for_rl, st.rl_in_control))
            brain.on_observation(
                ObsView(
                    o.seq,
                    o.runway_along_m,
                    o.runway_cross_m,
                    o.height_above_touchdown_m,
                    o.course_rad,
                    o.runway_heading_rad,
                    o.gate_along_m,
                    o.gate_height_m,
                )
            )
            req, cmd = brain.tick(mock.t)
            if req is not None:
                pending_reqs.append(RlRequestIn(mock.t, req.request, req.session_id, brain.name))
            if cmd is not None:
                pending_cmds.append(
                    RlCommandIn(
                        stamp_s=cmd.stamp_s,
                        receive_s=mock.t,
                        seq=cmd.seq,
                        obs_seq=cmd.obs_seq,
                        session_id=cmd.session_id,
                        course_rad=cmd.course_rad,
                        altitude_m=cmd.altitude_m,
                        height_rate_mps=cmd.height_rate_mps,
                        equivalent_airspeed_mps=cmd.equivalent_airspeed_mps,
                        airspeed_direction_rad=cmd.airspeed_direction_rad,
                        lateral_accel_mps2=cmd.lateral_accel_mps2,
                    )
                )
        if sm.state in terminal:
            break
    return RunResult(sm.state, sm.transitions, mock, sm, brain, list(mock.log))


def _counter():  # deterministic session ids for reproducible tests
    n = [0]

    def make() -> str:
        n[0] += 1
        return f"s{n[0]:03d}"

    return make


def touchdown_error_m(result: RunResult) -> float:
    """Horizontal distance between where the mock stopped and the touchdown point."""
    from mission_service import geo

    from .kinematic_mock import HOME

    lt = result.sm.cfg.landing_target
    tn, te = geo.global_to_local_ned(lt.lat_deg, lt.lon_deg, HOME[0], HOME[1])
    return math.hypot(result.mock.n - tn, result.mock.e - te)
