"""rl_land, offline: rl_service client + baseline artifact + mission state machine + kinematic mock.

The same pipeline the ``e2e-rl`` SITL job flies, minus PX4/Gazebo: load the
hashed artifact, hand-shake, run inference at 20 Hz on mission observations,
gate the commands, forward pitch and throttle, and hold Offboard from the
takeover through touchdown and the ground roll until the stop and disarm.
The mock is NOT flight dynamics; the SITL job is the real test.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from mission_service import geo
from mission_service.config import MissionConfig
from mission_service.model import (
    NAV_STATE_OFFBOARD,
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
from rl_service.client import RlClient, StatusView
from rl_service.loader import load_policy
from rl_service.policy import PolicyObservation
from tests.support.kinematic_mock import HOME, MockPx4

pytestmark = pytest.mark.contract
POLICY_DIR = Path(__file__).resolve().parents[2] / "src" / "rl_service" / "policies" / "baseline_v1"


class RlLandMock(MockPx4):
    """MockPx4 plus Offboard touchdown and an unbraked ground roll.

    PX4 with COM_DISARM_LAND -1: no auto-disarm. The land detector sets
    ``landed`` after 1 s on the ground under 5 m/s, like the FW detector.
    """

    on_ground_since: float | None = None

    def step(self, dt: float) -> None:
        alive = self.t + dt - self.last_stream_t <= self.cfg.rl_interface.command_timeout_s * 2
        if not (self.armed and self.nav_state == NAV_STATE_OFFBOARD and alive):
            super().step(dt)
            return
        self.t += dt
        sp = self.sp
        if self.on_ground_since is None:
            if math.isfinite(sp.course_rad):
                self._turn_towards(sp.course_rad, dt)
            if math.isfinite(sp.pitch_rad) and math.isfinite(sp.height_rate_mps):
                self.h += max(-3.5, min(1.0, sp.height_rate_mps)) * dt
                self._speed_towards(11.0, dt * 0.5)  # idle throttle bleeds speed
            elif math.isfinite(sp.altitude_amsl_m):
                self._climb_towards(sp.altitude_amsl_m - HOME[2], dt)
                eas = sp.equivalent_airspeed_mps
                self._speed_towards(eas if math.isfinite(eas) else 15.0, dt)
            if self.h <= 0.0:
                self.h, self.on_ground_since = 0.0, self.t
        else:
            self.speed = max(0.0, self.speed - 1.5 * dt)
            if not self.landed and self.speed < 5.0 and self.t - self.on_ground_since > 1.0:
                self.landed = True
        self.n += self.speed * math.cos(self.course) * dt
        self.e += self.speed * math.sin(self.course) * dt
        self.trail.append((self.t, self.n, self.e, self.h, self.nav_state))


def _run(cfg: MissionConfig, max_time_s: float = 900.0, dt: float = 0.05):
    mock = RlLandMock(cfg)
    sm = MissionStateMachine(cfg)
    client = RlClient(load_policy(POLICY_DIR))
    offboard, obs_seq = False, 0
    reqs: list[RlRequestIn] = []
    cmds: list[RlCommandIn] = []
    nav_after_takeover: list[int] = []
    direct = 0
    while mock.t < max_time_s:
        mock.step(dt)
        if offboard:
            mock.stream_heartbeat()
        snap = mock.snapshot()
        for act in sm.step(snap, reqs, cmds):
            if isinstance(act, Px4Command):
                mock.command(act)
            elif isinstance(act, SetOffboardStream):
                offboard = act.enabled
                if offboard:
                    mock.stream_heartbeat()
            elif isinstance(act, ForwardSetpoint):
                mock.set_setpoint(act.setpoint)
                direct += int(math.isfinite(act.setpoint.pitch_rad) and math.isfinite(act.setpoint.throttle))
            elif isinstance(act, RequestGroundSetup):
                pass
        reqs, cmds = [], []
        if nav_after_takeover or mock.nav_state == NAV_STATE_OFFBOARD:
            nav_after_takeover.append(mock.nav_state if mock.armed else -1)
        st = sm.status()
        obs_seq += 1
        o = build_observation(obs_seq, snap, cfg, sm.touchdown_alt(snap), sm.state, sm.rl_in_control, st.session_id)
        client.on_status(StatusView(int(st.state), st.session_id, st.ready_for_rl, st.rl_in_control))
        client.on_observation(
            PolicyObservation(
                o.seq,
                mock.t,
                o.mission_state,
                o.runway_along_m,
                o.runway_cross_m,
                o.height_above_touchdown_m,
                o.course_rad,
                o.groundspeed_mps,
                o.airspeed_eas_mps,
                o.pitch_rad,
                o.velocity_ned_mps[2],
                o.runway_heading_rad,
                o.gate_along_m,
                o.gate_height_m,
            ),
            mock.t,
        )
        req, cmd = client.tick(mock.t)
        if req is not None:
            reqs.append(RlRequestIn(mock.t, req.request, req.session_id, client.loaded.label))
        if cmd is not None:
            a = cmd.action
            cmds.append(
                RlCommandIn(
                    stamp_s=cmd.stamp_s,
                    receive_s=mock.t,
                    seq=cmd.seq,
                    obs_seq=cmd.obs_seq,
                    session_id=cmd.session_id,
                    course_rad=a.course_rad,
                    altitude_m=a.altitude_m,
                    height_rate_mps=a.height_rate_mps,
                    equivalent_airspeed_mps=a.equivalent_airspeed_mps,
                    pitch_rad=a.pitch_rad,
                    throttle=a.throttle,
                )
            )
        if sm.state in (MissionState.DISARMED, MissionState.ABORTED, MissionState.FAILSAFE_HOLD):
            break
    return sm, mock, client, nav_after_takeover, direct


def test_rl_land_closed_loop_holds_offboard_to_stop_and_disarms(cfg):
    from dataclasses import replace

    land = replace(cfg, profile="rl", landing_target=replace(cfg.landing_target, final_mode="rl_land"))
    sm, mock, client, nav, direct = _run(land)
    states = [t[2] for t in sm.transitions]
    assert sm.state == MissionState.DISARMED, states
    order = ["LOITER_WAIT_RL", "RL_GUIDED_APPROACH", "RL_ROLLOUT", "LANDED", "DISARMED"]
    assert [s for s in states if s in order] == order
    assert not any(s.startswith("FAILSAFE") for s in states)
    # Offboard from the takeover until the mission disarmed after the stop.
    armed_part = [n for n in nav if n != -1]
    assert armed_part and all(n == NAV_STATE_OFFBOARD for n in armed_part)
    # All four pipeline phases ran; direct pitch+throttle reached the "PX4" side.
    assert [p for _, p in client.phase_log] == ["LEG", "FINAL", "FLARE", "ROLLOUT"]
    assert direct > 20
    assert client.stats.rate_hz == pytest.approx(20.0, rel=0.05)
    # Stop point inside the e2e window (mock geometry only).
    lt = land.landing_target
    tn, te = geo.global_to_local_ned(lt.lat_deg, lt.lon_deg, HOME[0], HOME[1])
    rc = geo.ned_to_runway(mock.n - tn, mock.e - te, 0.0, lt.runway_heading_rad)
    assert abs(rc.along_m) <= 60.0 and abs(rc.cross_m) <= 30.0
