"""Mission state machine: transitions, retries, timeouts and failsafes (step by step)."""

import math
from dataclasses import replace

import pytest

from mission_service import geo
from mission_service.model import (
    CMD_COMPONENT_ARM_DISARM,
    CMD_DO_LAND_START,
    CMD_DO_REPOSITION,
    CMD_DO_SET_MISSION_CURRENT,
    CMD_DO_SET_MODE,
    CMD_NAV_RETURN_TO_LAUNCH,
    CMD_NAV_TAKEOFF,
    NAV_STATE_AUTO_LOITER,
    NAV_STATE_AUTO_MISSION,
    NAV_STATE_AUTO_TAKEOFF,
    NAV_STATE_OFFBOARD,
    ForwardSetpoint,
    MissionState,
    Px4Command,
    RequestGroundSetup,
    RlCommandIn,
    RlRequestIn,
    RlRequestType,
    SetOffboardStream,
    VehicleSnapshot,
)
from mission_service.state_machine import MissionStateMachine, forgive_peer_stall, forgive_unscheduled_silence

pytestmark = pytest.mark.unit
S = MissionState
HOME = (47.397742, 8.545594, 488.0)


def ground_snap(t=0.0, **kw):
    s = VehicleSnapshot(
        now_s=t,
        link_ok=True,
        armed=False,
        nav_state=NAV_STATE_AUTO_LOITER,
        landed=True,
        preflight_checks_pass=True,
        xy_valid=True,
        z_valid=True,
        v_xy_valid=True,
        xy_global=True,
        eph_m=0.5,
        epv_m=0.8,
        lat_deg=HOME[0],
        lon_deg=HOME[1],
        alt_amsl_m=HOME[2],
        vel_ned_mps=(0.0, 0.0, 0.0),
        home_valid=True,
        home_lat_deg=HOME[0],
        home_lon_deg=HOME[1],
        home_alt_amsl_m=HOME[2],
        ground_setup_ok=True,
    )
    return replace(s, **kw)


def commands(actions, code=None):
    return [a for a in actions if isinstance(a, Px4Command) and (code is None or a.command == code)]


def sm_factory(cfg):
    n = [0]

    def f():
        n[0] += 1
        return f"s{n[0]}"

    return MissionStateMachine(cfg, session_factory=f)


def to_loiter(cfg):
    """Drive a state machine to LOITER_WAIT_RL with a captured loiter; return (sm, snap).

    The shipped profile is ``short``, which never loiters. Tests that want the
    RL path get ``profile=rl`` here. A caller that already set ``demo`` stays
    on the loiter-and-RTL path.
    """
    if cfg.profile == "short":
        cfg = replace(cfg, profile="rl")
    sm = sm_factory(cfg)
    sm.step(ground_snap(0.0))
    sm.step(ground_snap(0.1))
    assert sm.state == S.ARM
    sm.step(ground_snap(0.2, armed=True, nav_state=NAV_STATE_AUTO_TAKEOFF))
    assert sm.state == S.TAKEOFF
    air = ground_snap(
        1.0,
        armed=True,
        landed=False,
        nav_state=NAV_STATE_AUTO_TAKEOFF,
        alt_amsl_m=HOME[2] + cfg.takeoff.alt_agl_m,
    )
    acts = sm.step(air)
    assert sm.state == S.LOITER_WAIT_RL and commands(acts, CMD_DO_REPOSITION)
    lat, lon = geo.local_ned_to_global(500.0 + cfg.loiter.radius_m, 0.0, HOME[0], HOME[1])
    snap = replace(
        air,
        now_s=2.0,
        nav_state=NAV_STATE_AUTO_LOITER,
        lat_deg=lat,
        lon_deg=lon,
        alt_amsl_m=HOME[2] + cfg.loiter.alt_agl_m,
        vel_ned_mps=(0.0, -15.0, 0.0),
        airspeed_eas_mps=15.0,
    )
    sm.step(snap)
    if cfg.profile == "demo":
        assert not sm.ready_for_rl
    else:
        assert sm.ready_for_rl
    return sm, snap


def rl_cmd(sm, t, seq):
    return RlCommandIn(
        stamp_s=t,
        receive_s=t,
        seq=seq,
        obs_seq=seq,
        session_id=sm.gate.session_id,
        course_rad=math.radians(90),
        altitude_m=60.0,
        equivalent_airspeed_mps=15.0,
    )


def take_over(sm, snap):
    t = snap.now_s
    acts = sm.step(replace(snap, now_s=t), [RlRequestIn(t, RlRequestType.TAKEOVER, sm.gate.session_id)])
    assert SetOffboardStream(True) in acts
    sent_mode = False
    for i in range(1, cfg_warmup(sm) + 1):
        acts = sm.step(replace(snap, now_s=t + i * 0.05), commands=[rl_cmd(sm, t + i * 0.05, i)])
        assert any(isinstance(a, ForwardSetpoint) for a in acts)
        sent_mode |= bool(commands(acts, CMD_DO_SET_MODE))
    assert sent_mode
    t2 = t + (cfg_warmup(sm) + 1) * 0.05
    sm.step(replace(snap, now_s=t2, nav_state=NAV_STATE_OFFBOARD), commands=[rl_cmd(sm, t2, 100)])
    assert sm.state == S.RL_GUIDED_APPROACH
    return replace(snap, now_s=t2, nav_state=NAV_STATE_OFFBOARD)


def cfg_warmup(sm):
    return sm.cfg.rl_interface.warmup_commands


def test_idle_to_arm_requests_ground_setup_and_sends_takeoff_then_arm(cfg):
    sm = sm_factory(cfg)
    sm.step(ground_snap(0.0))
    assert sm.state == S.PREFLIGHT_CHECKS
    acts = sm.step(ground_snap(0.1, ground_setup_ok=None))
    assert any(isinstance(a, RequestGroundSetup) for a in acts)
    assert sm.state == S.PREFLIGHT_CHECKS and "ground_setup" in sm.detail
    sm.step(ground_snap(0.2))
    assert sm.state == S.ARM
    acts = sm.step(ground_snap(0.3))
    cmds = commands(acts)
    assert [c.command for c in cmds] == [CMD_NAV_TAKEOFF, CMD_COMPONENT_ARM_DISARM]
    # Short aims at WP1, at the short altitude, not the 500 m north loiter.
    from mission_service.landing_pattern import short_point

    lat, lon = short_point(HOME[0], HOME[1], cfg.short.wp1_east_m)
    assert cmds[0].params[4] == pytest.approx(lat)
    assert cmds[0].params[5] == pytest.approx(lon)
    assert cmds[0].params[6] == pytest.approx(HOME[2] + cfg.short.alt_agl_m)


def test_preflight_waits_on_bad_gps_then_times_out(cfg):
    sm = sm_factory(cfg)
    sm.step(ground_snap(0.0))
    sm.step(ground_snap(1.0, eph_m=8.0))
    assert sm.state == S.PREFLIGHT_CHECKS and "eph" in sm.detail
    sm.step(ground_snap(cfg.timeouts.preflight_s + 2, eph_m=8.0))
    assert sm.state == S.ABORTED
    assert "PREFLIGHT_TIMEOUT" in sm.transitions[-1][3]


def test_ground_setup_failure_aborts(cfg):
    sm = sm_factory(cfg)
    sm.step(ground_snap(0.0))
    sm.step(ground_snap(0.1, ground_setup_ok=False, ground_setup_detail="NAV_LOITER_RAD mismatch"))
    assert sm.state == S.ABORTED and "GROUND_SETUP_FAILED" in sm.detail


def test_arm_retries_are_bounded(cfg):
    sm = sm_factory(cfg)
    sm.step(ground_snap(0.0))
    sm.step(ground_snap(0.1))
    sent = 0
    t = 0.2
    while sm.state == S.ARM and t < 60:
        sent += len(commands(sm.step(ground_snap(t)), CMD_COMPONENT_ARM_DISARM))
        t += 0.5
    assert sm.state == S.ABORTED and sm.detail == "ARM_FAILED"
    assert sent == cfg.retries.command_attempts


def test_takeoff_timeout_on_ground_disarms_and_aborts(cfg):
    sm = sm_factory(cfg)
    sm.step(ground_snap(0.0))
    sm.step(ground_snap(0.1))
    sm.step(ground_snap(0.2, armed=True, nav_state=NAV_STATE_AUTO_TAKEOFF))
    acts = sm.step(ground_snap(cfg.timeouts.takeoff_s + 1, armed=True, nav_state=NAV_STATE_AUTO_TAKEOFF))
    assert sm.state == S.ABORTED and commands(acts, CMD_COMPONENT_ARM_DISARM)


def test_handshake_warmup_offboard_and_handover(cfg):
    sm, snap = to_loiter(cfg)
    assert sm.status().session_id == "s1" and sm.rl_attempt == 1
    snap = take_over(sm, snap)
    assert sm.rl_in_control
    # Put the vehicle inside the approach gate -> DO_LAND_START handover.
    lt = cfg.landing_target
    n, e = geo.runway_point_to_ned(lt.approach_gate_distance_m, 0.0, lt.runway_heading_rad)
    lat, lon = geo.local_ned_to_global(n, e, lt.lat_deg, lt.lon_deg)
    t = snap.now_s + 0.05
    gate_snap = replace(
        snap, now_s=t, lat_deg=lat, lon_deg=lon, alt_amsl_m=HOME[2] + lt.gate_height_m, vel_ned_mps=(0.0, 15.0, 0.0)
    )
    acts = sm.step(gate_snap, commands=[rl_cmd(sm, t, 200)])
    assert sm.state == S.LANDING
    assert commands(acts, CMD_DO_LAND_START) and SetOffboardStream(False) in acts
    sm.step(replace(gate_snap, now_s=t + 1, nav_state=NAV_STATE_AUTO_MISSION))
    sm.step(replace(gate_snap, now_s=t + 30, nav_state=NAV_STATE_AUTO_MISSION, landed=True))
    assert sm.state == S.LANDED
    sm.step(replace(gate_snap, now_s=t + 33, landed=True, armed=False))
    assert sm.state == S.DISARMED
    sm.step(replace(gate_snap, now_s=t + 34, landed=True, armed=False))
    assert sm.detail == "MISSION_COMPLETE"


def test_takeover_ignored_with_wrong_session_or_before_ready(cfg):
    sm, snap = to_loiter(cfg)
    acts = sm.step(replace(snap, now_s=3.0), [RlRequestIn(3.0, RlRequestType.TAKEOVER, "bogus")])
    assert not sm.takeover.active and SetOffboardStream(True) not in acts
    acts = sm.step(replace(snap, now_s=3.1), commands=[rl_cmd(sm, 3.1, 1)])
    assert not any(isinstance(a, ForwardSetpoint) for a in acts)
    assert sm.last_reject_reason == "NOT_IN_CONTROL"


def test_takeover_cancelled_when_rl_goes_silent(cfg):
    sm, snap = to_loiter(cfg)
    sm.step(replace(snap, now_s=3.0), [RlRequestIn(3.0, RlRequestType.TAKEOVER, sm.gate.session_id)])
    acts = sm.step(replace(snap, now_s=3.0 + cfg.rl_interface.command_timeout_s + 0.1))
    assert not sm.takeover.active and SetOffboardStream(False) in acts
    assert sm.state == S.LOITER_WAIT_RL


def test_offboard_switch_failure_cancels_takeover(cfg):
    sm, snap = to_loiter(cfg)
    t = 3.0
    sm.step(replace(snap, now_s=t), [RlRequestIn(t, RlRequestType.TAKEOVER, sm.gate.session_id)])
    seq = 0
    mode_cmds = 0
    while t < 30 and sm.takeover.active:
        t += 0.05
        seq += 1
        mode_cmds += len(commands(sm.step(replace(snap, now_s=t), commands=[rl_cmd(sm, t, seq)]), CMD_DO_SET_MODE))
    assert not sm.takeover.active and mode_cmds == cfg.retries.command_attempts
    assert sm.state == S.LOITER_WAIT_RL


def test_deschedule_gap_is_not_rl_silence(cfg):
    # CI e2e-rl on 9cc3b1d: one 0.66 s sim gap (the process was not scheduled),
    # then commands were still in the socket. That must not leave Offboard.
    sm, snap = to_loiter(cfg)
    snap = take_over(sm, snap)
    t0 = snap.now_s
    gap = 0.66
    sm.last_valid_cmd_s = forgive_unscheduled_silence(sm.last_valid_cmd_s, gap, 0.05)
    sm.step(replace(snap, now_s=t0 + gap))
    assert sm.state == S.RL_GUIDED_APPROACH
    # A quiet RL after the node is ticking again still trips the 0.5 s timeout.
    t = t0 + gap + cfg.rl_interface.command_timeout_s + 0.1
    sm.step(replace(snap, now_s=t))
    assert sm.state == S.FAILSAFE_LOITER and sm.detail.startswith("RL_LOST")


def test_forgive_unscheduled_silence_leaves_a_normal_tick_alone():
    assert forgive_unscheduled_silence(10.0, 0.05, 0.05) == 10.0
    assert forgive_unscheduled_silence(10.0, 0.66, 0.05) == pytest.approx(10.61)
    assert math.isnan(forgive_unscheduled_silence(float("nan"), 0.66, 0.05))


def test_peer_stall_is_not_rl_silence(cfg):
    # CI e2e-rl on ff52f19: the mission kept ticking, the RL process did not.
    # 0.60 s of sim passed in 0.14 s of wall, then one fresh command. That
    # must not leave Offboard. A stall that also lasts 0.5 s of wall still does.
    sm, snap = to_loiter(cfg)
    snap = take_over(sm, snap)
    t0 = snap.now_s
    timeout = cfg.rl_interface.command_timeout_s
    stalled = forgive_peer_stall(sm.last_valid_cmd_s, t0 + 0.60, 0.14, timeout)
    sm.last_valid_cmd_s = stalled
    sm.step(replace(snap, now_s=t0 + 0.60))
    assert sm.state == S.RL_GUIDED_APPROACH
    sm.last_valid_cmd_s = forgive_peer_stall(t0, t0 + 0.60, 0.60, timeout)
    sm.step(replace(snap, now_s=t0 + 0.60))
    assert sm.state == S.FAILSAFE_LOITER and sm.detail.startswith("RL_LOST")


def test_forgive_peer_stall_matches_the_wall_gap():
    assert forgive_peer_stall(10.0, 10.60, 0.14, 0.5) == pytest.approx(10.46)
    assert forgive_peer_stall(10.0, 10.60, 0.60, 0.5) == 10.0
    assert forgive_peer_stall(10.0, 10.20, 0.10, 0.5) == 10.0


def test_rl_silence_in_approach_goes_to_failsafe_loiter_then_rtl(cfg):
    sm, snap = to_loiter(cfg)
    snap = take_over(sm, snap)
    t = snap.now_s + cfg.rl_interface.command_timeout_s + 0.1
    acts = sm.step(replace(snap, now_s=t))
    assert sm.state == S.FAILSAFE_LOITER and sm.detail.startswith("RL_LOST")
    assert commands(acts, CMD_DO_REPOSITION) and SetOffboardStream(False) in acts
    loiter = replace(snap, now_s=t + 1, nav_state=NAV_STATE_AUTO_LOITER)
    sm.step(loiter)
    assert sm.ready_for_rl and sm.gate.session_id == "s2" and sm.rl_attempt == 2
    sm.step(replace(loiter, now_s=t + cfg.failsafe.rl_lost_loiter_s + 2))
    assert sm.state == S.FAILSAFE_RTL
    acts = sm.step(replace(loiter, now_s=t + cfg.failsafe.rl_lost_loiter_s + 3))
    assert commands(acts, CMD_NAV_RETURN_TO_LAUNCH)
    sm.step(replace(loiter, now_s=t + 200, landed=True))
    assert sm.state == S.LANDED


def test_rl_stale_commands_count_as_lost(cfg):
    sm, snap = to_loiter(cfg)
    snap = take_over(sm, snap)
    t = snap.now_s
    for i in range(20):
        t += 0.05
        stale = replace(rl_cmd(sm, t - 2.0, 1000 + i))
        sm.step(replace(snap, now_s=t), commands=[stale])
    assert sm.state == S.FAILSAFE_LOITER and "STALE" in sm.detail


def test_rl_abort_request(cfg):
    sm, snap = to_loiter(cfg)
    snap = take_over(sm, snap)
    t = snap.now_s + 0.05
    sm.step(replace(snap, now_s=t), [RlRequestIn(t, RlRequestType.ABORT, sm.gate.session_id)])
    assert sm.state == S.FAILSAFE_LOITER and sm.detail == "RL_ABORT"


def test_px4_leaving_offboard_is_respected(cfg):
    sm, snap = to_loiter(cfg)
    snap = take_over(sm, snap)
    acts = sm.step(
        replace(snap, now_s=snap.now_s + 0.05, nav_state=NAV_STATE_AUTO_LOITER, failsafe=True),
        commands=[rl_cmd(sm, snap.now_s + 0.05, 500)],
    )
    assert sm.state == S.FAILSAFE_LOITER and sm.detail == "PX4_LEFT_OFFBOARD"
    assert not commands(acts, CMD_DO_REPOSITION)  # PX4 failsafe active: do not fight it


def test_geofence(cfg):
    sm, snap = to_loiter(cfg)
    snap = take_over(sm, snap)
    lat, lon = geo.local_ned_to_global(5000.0, 0.0, HOME[0], HOME[1])
    t = snap.now_s + 0.05
    sm.step(replace(snap, now_s=t, lat_deg=lat, lon_deg=lon), commands=[rl_cmd(sm, t, 600)])
    assert sm.state == S.FAILSAFE_LOITER and sm.detail == "GEOFENCE"


def test_takeover_timeout_final_action_hold(cfg):
    from dataclasses import replace as dc_replace

    hold_cfg = dc_replace(cfg, failsafe=dc_replace(cfg.failsafe, final_action="hold"))
    sm, snap = to_loiter(hold_cfg)
    acts = sm.step(replace(snap, now_s=snap.now_s + hold_cfg.rl_interface.takeover_timeout_s + 1))
    assert sm.state == S.FAILSAFE_HOLD and commands(acts, CMD_DO_REPOSITION)


def test_landing_timeout_goes_to_rtl(cfg):
    sm, snap = to_loiter(cfg)
    snap = take_over(sm, snap)
    sm._go(S.LANDING, snap.now_s, "test")
    sm.step(replace(snap, now_s=snap.now_s + cfg.timeouts.landing_s + 1, nav_state=NAV_STATE_AUTO_MISSION))
    assert sm.state == S.FAILSAFE_RTL


def test_link_loss_drops_commands_and_px4_restart_resets_bounded(cfg):
    sm, snap = to_loiter(cfg)
    acts = sm.step(replace(snap, now_s=3.0, link_ok=False), commands=[rl_cmd(sm, 3.0, 1)])
    assert acts == [] and sm.last_reject_reason == "PX4_LINK_LOST"
    # PX4 came back on the ground, disarmed: it restarted -> mission resets to IDLE.
    sm.step(ground_snap(10.0))
    assert sm.px4_restarts == 1
    assert sm.transitions[-2][1:] == ("LOITER_WAIT_RL", "IDLE", "PX4_RESTARTED_1")
    assert sm.state == S.PREFLIGHT_CHECKS  # IDLE immediately re-enters preflight
    for k in range(cfg.retries.command_attempts):
        sm._was_airborne = True
        sm.step(ground_snap(20.0 + k, link_ok=False))
        sm.step(ground_snap(21.0 + k))
    assert sm.state == S.ABORTED and sm.detail == "PX4_RESTART_LIMIT"


def test_link_blip_in_air_continues(cfg):
    sm, snap = to_loiter(cfg)
    sm.step(replace(snap, now_s=3.0, link_ok=False))
    sm.step(replace(snap, now_s=4.0))
    assert sm.state == S.LOITER_WAIT_RL and sm.px4_restarts == 0


def test_rl_full_mode_lands_without_handover(cfg):
    from dataclasses import replace as dc_replace

    full = dc_replace(cfg, landing_target=dc_replace(cfg.landing_target, final_mode="rl_full"))
    sm, snap = to_loiter(full)
    snap = take_over(sm, snap)
    lt = full.landing_target
    lat, lon = geo.local_ned_to_global(
        *geo.runway_point_to_ned(10.0, 0.0, lt.runway_heading_rad), lt.lat_deg, lt.lon_deg
    )
    t = snap.now_s + 0.05
    near = replace(snap, now_s=t, lat_deg=lat, lon_deg=lon, alt_amsl_m=HOME[2] + 1.0)
    low = RlCommandIn(
        stamp_s=t,
        receive_s=t,
        seq=900,
        obs_seq=900,
        session_id=sm.gate.session_id,
        course_rad=lt.runway_heading_rad,
        altitude_m=0.0,
    )
    acts = sm.step(near, commands=[low])
    fwd = [a for a in acts if isinstance(a, ForwardSetpoint)]
    assert fwd and fwd[0].setpoint.altitude_amsl_m == pytest.approx(HOME[2])  # floor bypassed below gate
    assert sm.state == S.RL_GUIDED_APPROACH
    sm.step(replace(near, now_s=t + 0.05, landed=True), commands=[replace(low, seq=901, stamp_s=t + 0.05)])
    assert sm.state == S.LANDED and sm.detail == "RL_FULL_TOUCHDOWN"


def test_status_snapshot(cfg):
    sm, _ = to_loiter(cfg)
    st = sm.status()
    assert st.state == S.LOITER_WAIT_RL and st.ready_for_rl and not st.rl_in_control


def _px4_land(cfg):
    return replace(cfg, profile="demo")


def _on_centreline(cfg, along_m, height_m, t, cross_m=0.0):
    lt = cfg.landing_target
    n, e = geo.runway_point_to_ned(along_m, cross_m, lt.runway_heading_rad)
    lat, lon = geo.local_ned_to_global(n, e, lt.lat_deg, lt.lon_deg)
    return ground_snap(
        t,
        armed=True,
        landed=False,
        nav_state=NAV_STATE_AUTO_MISSION,
        lat_deg=lat,
        lon_deg=lon,
        alt_amsl_m=HOME[2] + height_m,
        airspeed_eas_mps=15.0,
        vel_ned_mps=(0.0, 15.0, 0.0),
    )


def test_px4_land_holds_then_starts_mission_without_rl(cfg):
    cfg = _px4_land(cfg)
    sm, snap = to_loiter(cfg)
    assert sm.gate.session_id == ""
    sm.step(replace(snap, now_s=3.0), [RlRequestIn(3.0, RlRequestType.TAKEOVER, "anything")])
    assert sm.state == S.LOITER_WAIT_RL and not sm.takeover.active and not sm.ready_for_rl
    sm.step(replace(snap, now_s=11.0))
    assert sm.state == S.LOITER_WAIT_RL
    acts = sm.step(replace(snap, now_s=12.0))
    assert sm.state == S.APPROACH and sm.detail == "LOITER_HOLD_DONE"
    assert commands(acts, CMD_DO_SET_MISSION_CURRENT)
    mode = commands(acts, CMD_DO_SET_MODE)
    assert mode and mode[0].params[1] == 4.0 and mode[0].params[2] == 4.0
    assert not commands(acts, CMD_DO_LAND_START)


def test_px4_land_logs_rl_then_rtl_at_second_waypoint(cfg):
    cfg = _px4_land(cfg)
    sm, snap = to_loiter(cfg)
    sm.step(replace(snap, now_s=12.0))
    assert sm.state == S.APPROACH
    d1 = cfg.demo.wp1_distance_m
    d2 = cfg.demo.wp2_distance_m
    sm.step(_on_centreline(cfg, d1, 40.0, 20.0))
    assert sm._on_leg and not sm.ready_for_rl
    mid = (d1 + d2) / 2.0
    cmd = rl_cmd(sm, 25.0, 7)
    acts = sm.step(
        _on_centreline(cfg, mid, 35.0, 25.0),
        [RlRequestIn(25.0, RlRequestType.TAKEOVER, "nope")],
        commands=[cmd],
    )
    assert sm.state == S.APPROACH
    assert sm._rl_leg_n == 1 and sm._rl_last is cmd
    assert not sm.takeover.active and not sm.rl_in_control and not sm.ready_for_rl
    assert not any(isinstance(a, ForwardSetpoint) for a in acts)
    assert SetOffboardStream(True) not in acts
    # 20 m short of waypoint 2 is outside the 15 m trigger, and not yet past it.
    sm.step(_on_centreline(cfg, d2 + 20.0, 30.0, 30.0))
    assert sm.state == S.APPROACH
    acts = sm.step(_on_centreline(cfg, d2 + 10.0, 30.0, 40.0))
    assert sm.state == S.FAILSAFE_RTL and sm.detail == "WP2_REACHED"
    assert commands(acts, CMD_NAV_RETURN_TO_LAUNCH)
    assert not sm._on_leg


def test_px4_land_rtl_when_past_wp2_or_mission_advances(cfg):
    cfg = _px4_land(cfg)
    sm, snap = to_loiter(cfg)
    sm.step(replace(snap, now_s=12.0))
    d1 = cfg.demo.wp1_distance_m
    d2 = cfg.demo.wp2_distance_m
    sm.step(_on_centreline(cfg, d1, 40.0, 20.0))
    # 40 m off the centreline and 5 m past the along-track: outside 15 m, but passed.
    past = _on_centreline(cfg, d2 - 5.0, 30.0, 30.0, cross_m=40.0)
    acts = sm.step(past)
    assert sm.state == S.FAILSAFE_RTL and commands(acts, CMD_NAV_RETURN_TO_LAUNCH)

    sm, snap = to_loiter(cfg)
    sm.step(replace(snap, now_s=12.0))
    sm.step(_on_centreline(cfg, d1, 40.0, 20.0))
    early = _on_centreline(cfg, d2 + 40.0, 32.0, 30.0)
    acts = sm.step(replace(early, mission_seq=2))
    assert sm.state == S.FAILSAFE_RTL and commands(acts, CMD_NAV_RETURN_TO_LAUNCH)


# ---- final_mode rl_land: Offboard from takeover until the stop ---------------


def _rl_land(cfg):
    return replace(cfg, profile="rl", landing_target=replace(cfg.landing_target, final_mode="rl_land"))


def _near_touchdown(cfg, snap, t, along_m=-20.0, speed=8.0, **kw):
    lt = cfg.landing_target
    lat, lon = geo.local_ned_to_global(
        *geo.runway_point_to_ned(along_m, 0.0, lt.runway_heading_rad), lt.lat_deg, lt.lon_deg
    )
    return replace(
        snap, now_s=t, lat_deg=lat, lon_deg=lon, alt_amsl_m=HOME[2] + 0.2, vel_ned_mps=(0.0, speed, 0.0), **kw
    )


def _ground_cmd(sm, t, seq):
    return RlCommandIn(
        stamp_s=t,
        receive_s=t,
        seq=seq,
        obs_seq=seq,
        session_id=sm.gate.session_id,
        course_rad=math.pi / 2,
        height_rate_mps=-0.5,
        pitch_rad=math.radians(3.0),
        throttle=0.0,
    )


def test_rl_land_rollout_clamps_pitch_to_flare_floor(cfg):
    """Production check_command must pass phase= so GLOBAL −15° cannot through rollout."""
    land = _rl_land(cfg)
    sm, snap = to_loiter(land)
    snap = take_over(sm, snap)
    t = snap.now_s + 0.05
    sm.step(_near_touchdown(land, snap, t, landed=True), commands=[_ground_cmd(sm, t, 500)])
    assert sm.state == S.RL_ROLLOUT
    # −10° is legal under GLOBAL (−15…+30) and illegal under the ROLLOUT box (+2.5…+15).
    # Rate limit is 0.5°/step, so hold the request until the box (not the rate) is the floor.
    pitch = float("nan")
    for k in range(1, 30):
        tk = t + k * 0.05
        nose_down = replace(_ground_cmd(sm, tk, 500 + k), pitch_rad=math.radians(-10.0))
        acts = sm.step(
            _near_touchdown(land, snap, tk, landed=True),
            commands=[nose_down],
        )
        fwd = [a for a in acts if isinstance(a, ForwardSetpoint)]
        assert fwd, "rollout must still forward a setpoint"
        pitch = fwd[0].setpoint.pitch_rad
    assert pitch >= math.radians(2.5) - 1e-9


def test_rl_land_holds_offboard_through_rollout_then_disarms(cfg):
    land = _rl_land(cfg)
    sm, snap = to_loiter(land)
    snap = take_over(sm, snap)
    t = snap.now_s + 0.05
    # Touchdown: PX4 says landed. Offboard must stay on (no SetOffboardStream(False)).
    acts = sm.step(_near_touchdown(land, snap, t, landed=True), commands=[_ground_cmd(sm, t, 500)])
    assert sm.state == S.RL_ROLLOUT and sm.rl_in_control
    assert SetOffboardStream(False) not in acts
    # Ground roll: commands are still accepted and carry pitch + throttle to PX4.
    seq = 501
    for k in range(1, 20):
        tk = t + k * 0.05
        acts = sm.step(_near_touchdown(land, snap, tk, landed=True, speed=3.0), commands=[_ground_cmd(sm, tk, seq)])
        seq += 1
        fwd = [a for a in acts if isinstance(a, ForwardSetpoint)]
        assert fwd and fwd[0].setpoint.throttle == 0.0 and fwd[0].setpoint.pitch_rad > 0
    assert sm.state == S.RL_ROLLOUT
    # Stopped for less than the hold: no disarm yet.
    t0 = t + 1.0
    for k in range(0, 80):  # 4 s at 20 Hz
        tk = t0 + k * 0.05
        acts = sm.step(_near_touchdown(land, snap, tk, landed=True, speed=0.05), commands=[_ground_cmd(sm, tk, seq)])
        seq += 1
        assert not commands(acts, CMD_COMPONENT_ARM_DISARM)
    # Past the 5 s hold: disarm while still in Offboard.
    disarmed = False
    for k in range(80, 140):
        tk = t0 + k * 0.05
        acts = sm.step(_near_touchdown(land, snap, tk, landed=True, speed=0.05), commands=[_ground_cmd(sm, tk, seq)])
        seq += 1
        if commands(acts, CMD_COMPONENT_ARM_DISARM):
            disarmed = True
            break
    assert disarmed and sm.state == S.RL_ROLLOUT and sm.detail == "RL_STOPPED"
    acts = sm.step(_near_touchdown(land, snap, tk + 0.05, landed=True, speed=0.0, armed=False))
    assert SetOffboardStream(False) in acts and sm.state == S.LANDED and sm.detail == "RL_STOPPED_DISARMED"
    sm.step(_near_touchdown(land, snap, tk + 0.1, landed=True, speed=0.0, armed=False))
    assert sm.state == S.DISARMED


def test_rl_land_px4_leaving_offboard_on_ground_never_loiters(cfg):
    land = _rl_land(cfg)
    sm, snap = to_loiter(land)
    snap = take_over(sm, snap)
    t = snap.now_s + 0.05
    sm.step(_near_touchdown(land, snap, t, landed=True), commands=[_ground_cmd(sm, t, 500)])
    assert sm.state == S.RL_ROLLOUT
    acts = sm.step(_near_touchdown(land, snap, t + 0.05, landed=True, nav_state=NAV_STATE_AUTO_LOITER))
    assert sm.state == S.LANDED and sm.detail == "PX4_LEFT_OFFBOARD_ON_GROUND"
    assert SetOffboardStream(False) in acts and not commands(acts, CMD_DO_REPOSITION)


def test_rl_land_silent_rl_on_ground_goes_landed(cfg):
    land = _rl_land(cfg)
    sm, snap = to_loiter(land)
    snap = take_over(sm, snap)
    t = snap.now_s + 0.05
    sm.step(_near_touchdown(land, snap, t, landed=True), commands=[_ground_cmd(sm, t, 500)])
    sm.step(_near_touchdown(land, snap, t + 1.0, landed=True))
    assert sm.state == S.LANDED and sm.detail.startswith("RL_LOST_ON_GROUND")


def test_rl_land_stopped_without_land_flag_enters_rollout(cfg):
    land = _rl_land(cfg)
    sm, snap = to_loiter(land)
    snap = take_over(sm, snap)
    t = snap.now_s
    seq = 500
    for k in range(1, 120):  # 6 s stopped, landed flag never set
        tk = t + k * 0.05
        sm.step(_near_touchdown(land, snap, tk, landed=False, speed=0.0), commands=[_ground_cmd(sm, tk, seq)])
        seq += 1
        if sm.state == S.RL_ROLLOUT:
            break
    assert sm.state == S.RL_ROLLOUT and sm.detail == "RL_STOPPED_NO_LAND_FLAG"


def test_rl_land_release_on_ground_stops_stream(cfg):
    land = _rl_land(cfg)
    sm, snap = to_loiter(land)
    snap = take_over(sm, snap)
    t = snap.now_s + 0.05
    sm.step(_near_touchdown(land, snap, t, landed=True), commands=[_ground_cmd(sm, t, 500)])
    acts = sm.step(
        _near_touchdown(land, snap, t + 0.05, landed=True),
        [RlRequestIn(t + 0.05, RlRequestType.RELEASE, sm.gate.session_id)],
    )
    assert sm.state == S.LANDED and sm.detail == "RL_RELEASE_ON_GROUND" and SetOffboardStream(False) in acts


def _to_short_approach(cfg):
    sm = sm_factory(cfg)
    sm.step(ground_snap(0.0))
    sm.step(ground_snap(0.1))
    sm.step(ground_snap(0.2, armed=True, nav_state=NAV_STATE_AUTO_TAKEOFF))
    air = ground_snap(
        1.0,
        armed=True,
        landed=False,
        nav_state=NAV_STATE_AUTO_TAKEOFF,
        alt_amsl_m=HOME[2] + cfg.command_takeoff_alt_agl_m(),
    )
    sm.step(air)
    assert sm.state == S.APPROACH
    return sm, air


def _reset_then_restore(sm, snap, t0):
    """Latch, drop the link, restore. Must reach IDLE without a crash restart."""
    assert sm.request_reset() == "accepted"
    assert sm.request_reset() == "BUSY"
    before = sm.px4_restarts
    acts = sm.step(replace(snap, now_s=t0))
    assert not commands(acts, CMD_COMPONENT_ARM_DISARM)
    assert not commands(acts, CMD_NAV_RETURN_TO_LAUNCH)
    sm.step(replace(snap, now_s=t0 + 1.0, link_ok=False))
    assert sm.px4_restarts == before
    # Looks like a crash (was airborne, now on the ground and disarmed). The latch
    # has to win, or this would increment px4_restarts.
    sm.step(replace(snap, now_s=t0 + 2.0, link_ok=True, landed=True, armed=False))
    assert sm.state == S.IDLE
    assert sm.detail == "TRAINING_RESET"
    assert sm.px4_restarts == before


def test_defer_arm_holds_preflight_until_the_waiter_has_replied(cfg):
    """The reset poll is 50 ms. Leaving preflight in the same step misses it."""
    sm = sm_factory(cfg)
    sm.defer_arm = True
    sm.step(ground_snap(0.0))
    sm.step(ground_snap(1.0))
    assert sm.state == S.PREFLIGHT_CHECKS
    assert sm.detail == "ok"
    assert not commands(sm.step(ground_snap(1.1)))
    sm.defer_arm = False
    # The step that was waiting on the lock must not arm in the same turn.
    sm.step(ground_snap(1.2))
    assert sm.state == S.PREFLIGHT_CHECKS
    sm.step(ground_snap(1.3))
    assert sm.state == S.ARM


def test_reset_from_approach_is_not_a_refusal(cfg):
    sm, air = _to_short_approach(cfg)
    _reset_then_restore(sm, air, 5.0)


def test_reset_from_disarmed_is_not_a_refusal(cfg):
    sm, air = _to_short_approach(cfg)
    sm.step(replace(air, now_s=2.0, landed=True, nav_state=NAV_STATE_AUTO_MISSION))
    assert sm.state == S.LANDED
    down = replace(air, now_s=2.1, landed=True, armed=False, nav_state=NAV_STATE_AUTO_MISSION)
    sm.step(down)
    assert sm.state == S.DISARMED
    _reset_then_restore(sm, down, 5.0)


def test_cancel_reset_allows_another_accepted_request(cfg):
    """Wall-clock reset TIMEOUT must clear the latch or every later reset is BUSY."""
    sm = sm_factory(cfg)
    assert sm.request_reset() == "accepted"
    assert sm.request_reset() == "BUSY"
    sm.cancel_reset()
    assert sm.request_reset() == "accepted"


def test_cancel_reset_keeps_defer_arm(cfg):
    """TIMEOUT cleanup must not release the arm lock while the pad is half-ready."""
    sm = sm_factory(cfg)
    sm.defer_arm = True
    assert sm.request_reset() == "accepted"
    sm.cancel_reset()
    assert sm.defer_arm is True


def test_clear_ground_setup_request_is_public(cfg):
    sm = sm_factory(cfg)
    sm._ground_setup_requested = True
    sm.clear_ground_setup_request()
    assert sm._ground_setup_requested is False


def test_recover_from_step_error_aborts_on_ground(cfg):
    sm = sm_factory(cfg)
    snap = ground_snap(1.0, armed=False, landed=True)
    acts = sm.recover_from_step_error(snap, 1.0, "STEP_EXCEPTION")
    assert sm.state == S.ABORTED
    assert sm.detail == "STEP_EXCEPTION"
    assert SetOffboardStream(False) in acts


def test_recover_from_step_error_loiters_when_airborne(cfg):
    sm, snap = to_loiter(cfg)
    snap = take_over(sm, snap)
    air = replace(snap, now_s=snap.now_s + 0.1, landed=False, armed=True)
    acts = sm.recover_from_step_error(air, air.now_s, "STEP_EXCEPTION")
    assert sm.state == S.FAILSAFE_LOITER
    assert sm.detail == "STEP_EXCEPTION"
    assert SetOffboardStream(False) in acts
