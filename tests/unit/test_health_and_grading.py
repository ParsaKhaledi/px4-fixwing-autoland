"""Health beacon (docker healthcheck) and SITL grading logic."""

import math

import pytest

from fake_rl.grading import (
    GradeResult,
    NavSample,
    ObsSample,
    RlEvidence,
    ShortResetSequence,
    StatusSample,
    Tolerances,
    fit_circle,
    grade,
    grade_short_pair,
    note_observation_receive,
    queued_after_clock_jump,
)
from mission_service.health import HealthBeacon, is_healthy

pytestmark = pytest.mark.unit


def test_health_beacon(tmp_path):
    p = tmp_path / "h.json"
    assert not is_healthy(p)
    b = HealthBeacon(p, period_s=0.0)
    b.beat(False, "IDLE")
    assert not is_healthy(p)
    b.beat(True, "LOITER_WAIT_RL")
    assert is_healthy(p)
    import json

    t = json.loads(p.read_text())["t"]
    assert not is_healthy(p, max_age_s=5, now=t + 10)


def test_fit_circle():
    pts = [(500 + 120 * math.cos(a / 10), 7 + 120 * math.sin(a / 10)) for a in range(63)]
    cx, cy, r = fit_circle(pts)
    assert (cx, cy, r) == pytest.approx((500, 7, 120), abs=1e-6)
    assert math.isnan(fit_circle([(0, 0)])[2])


def circle_obs(state, t0, n=200, r=120.0, h=80.0, delay=0.01):
    return [
        ObsSample(
            t0 + i * 0.05 + delay,
            t0 + i * 0.05,
            1000 + i,
            state,
            500 + r * math.cos(i / 20),
            -100 + r * math.sin(i / 20),
            h,
            600.0,
            0.0,
        )
        for i in range(n)
    ]


def statuses(*names, ready_at="LOITER_WAIT_RL"):
    return [StatusSample(float(i), s, s == ready_at) for i, s in enumerate(names)]


def test_grade_integration_pass_and_fail():
    st = statuses("IDLE", "PREFLIGHT_CHECKS", "ARM", "TAKEOFF", "LOITER_WAIT_RL")
    res = grade("integration", st, circle_obs("LOITER_WAIT_RL", 4.0), 120.0, 80.0, True, Tolerances())
    assert res.passed, res.checks
    bad = grade("integration", st, circle_obs("LOITER_WAIT_RL", 4.0, r=200.0), 120.0, 80.0, True, Tolerances())
    assert not bad.passed and not bad.checks["loiter_radius"]
    no_setup = grade("integration", st, circle_obs("LOITER_WAIT_RL", 4.0), 120.0, 80.0, False, Tolerances())
    assert not no_setup.checks["ground_setup_ok"]


def test_grade_nominal_touchdown_tolerances():
    st = statuses("IDLE", "TAKEOFF", "LOITER_WAIT_RL", "RL_GUIDED_APPROACH", "LANDING", "LANDED", "DISARMED")
    obs = circle_obs("LOITER_WAIT_RL", 2.0)
    obs.append(ObsSample(30.0, 29.99, 9999, "LANDED", 0, 0, 0, -20.0, 2.0))
    assert grade("nominal", st, obs, 120.0, 80.0, True, Tolerances()).passed
    # 40 m cross-track is outside Parsa's 30 m acceptance limit.
    obs[-1] = ObsSample(30.0, 29.99, 9999, "LANDED", 0, 0, 0, -35.0, 40.0)
    res = grade("nominal", st, obs, 120.0, 80.0, True, Tolerances())
    assert not res.passed and not res.checks["touchdown_cross"]
    assert Tolerances().touchdown_along_m == 60 and Tolerances().touchdown_total_m == 60
    assert Tolerances().touchdown_cross_m == 30
    tight = Tolerances.from_env({"E2E_TOUCHDOWN_ALONG_M": "20", "E2E_TOUCHDOWN_CROSS_M": "30"})
    assert tight.touchdown_along_m == 20 and tight.touchdown_cross_m == 30


def test_grade_px4_land_reports_touchdown_and_waypoints():
    st = [
        StatusSample(0.0, "TAKEOFF", False),
        StatusSample(10.0, "LOITER_WAIT_RL", False, "LOITER_CAPTURED"),
        StatusSample(20.0, "LOITER_WAIT_RL", False, "LOITER_CAPTURED"),
        StatusSample(21.0, "APPROACH", False, "LOITER_HOLD_DONE"),
        StatusSample(60.0, "FAILSAFE_RTL", False, "WP2_REACHED"),
        StatusSample(90.0, "LANDED", False),
        StatusSample(92.0, "DISARMED", False),
    ]
    wps = [(700.0, 40.0), (320.0, 30.0)]
    obs = [
        ObsSample(30.0, 29.99, 100, "APPROACH", 0, 0, 41.0, 700.0, 2.0),
        ObsSample(40.0, 39.99, 200, "APPROACH", 0, 0, 31.0, 320.0, -1.0),
        ObsSample(90.0, 89.99, 300, "LANDED", 0, 0, 0.0, -12.0, 4.0),
    ]
    res = grade("px4_land", st, obs, 120.0, 80.0, True, Tolerances(), waypoints=wps, loiter_hold_s=10.0)
    assert res.passed, res.checks
    assert res.metrics["touchdown_total_m"] == pytest.approx(math.hypot(12.0, 4.0))
    assert res.metrics["wp1_pos_err_m"] == pytest.approx(2.0)
    assert res.metrics["wp1_alt_err_m"] == pytest.approx(1.0)
    assert res.metrics["wp2_pos_err_m"] == pytest.approx(1.0)
    assert res.metrics["wp2_alt_err_m"] == pytest.approx(1.0)
    # 40 m off the first waypoint fails the 30 m acceptance.
    obs[0] = ObsSample(30.0, 29.99, 100, "APPROACH", 0, 0, 40.0, 700.0, 40.0)
    missed = grade("px4_land", st, obs, 120.0, 80.0, True, Tolerances(), waypoints=wps)
    assert not missed.passed and not missed.checks["wp1_position"]
    # Total distance over 60 m fails even when along is inside 60 m and cross
    # is inside 30 m. hypot(55, 25) is about 60.4 m.
    obs[0] = ObsSample(30.0, 29.99, 100, "APPROACH", 0, 0, 41.0, 700.0, 2.0)
    obs[-1] = ObsSample(90.0, 89.99, 300, "LANDED", 0, 0, 0.0, -55.0, 25.0)
    wide = grade("px4_land", st, obs, 120.0, 80.0, True, Tolerances(), waypoints=wps)
    assert not wide.passed and not wide.checks["touchdown_total"]
    assert wide.checks["touchdown_along"] and wide.checks["touchdown_cross"]


def test_grade_failure_mode_only_checks_fallback():
    st = statuses("TAKEOFF", "LOITER_WAIT_RL", "RL_GUIDED_APPROACH", "FAILSAFE_LOITER", "FAILSAFE_RTL", "LANDED")
    res = grade("failure", st, circle_obs("FAILSAFE_RTL", 0.0, n=10, r=5000.0), 120.0, 80.0, None, Tolerances())
    assert res.passed, res.checks
    assert "loiter_radius" not in res.checks and "touchdown_along" not in res.checks
    aborted = grade(
        "failure", statuses("TAKEOFF", "ABORTED"), circle_obs("ABORTED", 0, n=5), 120, 80, None, Tolerances()
    )
    assert not aborted.passed


def _rl_land_nav(leave_at: float | None = None, stop: bool = True) -> list[NavSample]:
    """Offboard from t=0. Optional nav_state change. Slow samples cover the 5 s hold."""
    rows: list[NavSample] = []
    t = 0.0
    for _ in range(6):
        nav = 5 if leave_at is not None and t >= leave_at else 14
        rows.append(NavSample(t, nav, True, 16.0, False))
        t += 0.5
    if stop:
        # 11 * 0.5 s from first slow sample => 5.0 s >= STOP_HOLD_S.
        for _ in range(11):
            nav = 5 if leave_at is not None and t >= leave_at else 14
            rows.append(NavSample(t, nav, True, 0.05, True))
            t += 0.5
    return rows


def test_grade_rl_land_fails_when_nav_state_leaves_offboard():
    st = statuses("TAKEOFF", "RL_GUIDED_APPROACH", "LANDING", "LANDED", "DISARMED")
    obs = [ObsSample(1.0, 1.0, 10, "RL_GUIDED_APPROACH", 0, 0, 20, 40, 0)]
    held = grade("rl_land", st, obs, 120, 80, True, Tolerances(), nav=_rl_land_nav())
    assert held.passed, held.checks
    assert held.checks["offboard_held_until_stopped"]
    assert held.checks["reached_stopped"]
    # AUTO_RTL (5) while still fast, before the stop hold completes.
    left = grade("rl_land", st, obs, 120, 80, True, Tolerances(), nav=_rl_land_nav(leave_at=1.0))
    assert not left.passed
    assert left.checks["offboard_takeover"]
    assert not left.checks["offboard_held_until_stopped"]
    # A mode change after the stop hold does not fail the nominal window.
    after = _rl_land_nav()
    after.append(NavSample(after[-1].t + 1.0, 5, False, 0.0, True))
    still = grade("rl_land", st, obs, 120, 80, True, Tolerances(), nav=after)
    assert still.passed, still.checks
    assert still.checks["offboard_held_until_slow"]
    # Under 0.5 m/s for 5 s, still above the 0.2 m/s stop. A mode change after
    # that slow window fails the stop check and passes the flap window.
    slow_rows: list[NavSample] = [NavSample(0.0, 14, True, 16.0, False)]
    t = 0.5
    for _ in range(11):
        slow_rows.append(NavSample(t, 14, True, 0.4, False))
        t += 0.5
    slow_rows.append(NavSample(t, 4, True, 0.4, False))
    slow = grade("rl_land", st, obs, 120, 80, True, Tolerances(), nav=slow_rows)
    assert slow.checks["offboard_held_until_slow"]
    assert not slow.checks["offboard_held_until_stopped"]
    assert not slow.checks["reached_stopped"]
    # The same leave, but while still fast, fails the 0.5 m/s window too.
    fast_leave = grade("rl_land", st, obs, 120, 80, True, Tolerances(), nav=_rl_land_nav(leave_at=1.0))
    assert not fast_leave.checks["offboard_held_until_slow"]
    never = grade("rl_land", st, obs, 120, 80, True, Tolerances(), nav=[NavSample(0.0, 4, True, 12.0, False)])
    assert not never.checks["offboard_takeover"]
    assert not never.passed


def test_grade_accepts_a_single_subsecond_delay():
    # Run 47391356033: short flight max 0.504 s, rl_land max 0.708 s.
    st = statuses("TAKEOFF", "LOITER_WAIT_RL")
    slow = circle_obs("LOITER_WAIT_RL", 0.0, delay=0.708)
    assert grade("integration", st, slow, 120, 80, True, Tolerances()).checks["obs_delay_bounded"]


def _sample(receive: float, stamp: float) -> ObsSample:
    return ObsSample(receive, stamp, 1, "RL_GUIDED_APPROACH", 0.0, 0.0, 30.0, 400.0, 0.0)


def test_queue_drained_after_a_clock_jump_is_not_observation_delay():
    # 13b3df0 e2e-rl: grader clock already at 125.6, oldest queued stamp 123.8.
    # The first callback has the stall's wall gap. The rest share the wake.
    samples: list[ObsSample] = []
    now = 125.608
    first = note_observation_receive(samples, now, 123.800, wall_gap_s=0.454)
    samples.append(_sample(first, 123.800))
    assert first == pytest.approx(125.608)
    for stamp in (123.852, 124.000, 124.252):
        got = note_observation_receive(samples, now, stamp, wall_gap_s=0.001)
        samples.append(_sample(got, stamp))
        assert got == pytest.approx(stamp)
    # The head is rewritten once the next callback shows this wake is a drain.
    assert samples[0].t_receive == pytest.approx(123.800)
    assert max(s.t_receive - s.t_stamp for s in samples) == pytest.approx(0.0)
    # A late stamp on a steady cadence is still late. The cap stays 1 s.
    assert not queued_after_clock_jump(1.808, 0.012)
    steady: list[ObsSample] = []
    late = note_observation_receive(steady, 125.608, 123.800, wall_gap_s=0.012)
    assert late == pytest.approx(125.608)


def test_grade_timestamp_checks():
    st = statuses("TAKEOFF", "LOITER_WAIT_RL")
    late = circle_obs("LOITER_WAIT_RL", 0.0, delay=2.0)
    assert not grade("integration", st, late, 120, 80, True, Tolerances()).checks["obs_delay_bounded"]
    early = circle_obs("LOITER_WAIT_RL", 0.0, delay=-0.5)
    assert not grade("integration", st, early, 120, 80, True, Tolerances()).checks["obs_delay_non_negative"]
    # First sample arrived before /clock (t_receive=0, stamp already at 73.6 s),
    # as on the v1.18 e2e run. The rest of the stream is on time and must pass.
    zero_clock = circle_obs("LOITER_WAIT_RL", 4.0)
    zero_clock.insert(0, ObsSample(0.0, 73.652, 1, "LOITER_WAIT_RL", 500.0, -100.0, 80.0, 600.0, 0.0))
    assert grade("integration", st, zero_clock, 120, 80, True, Tolerances()).checks["obs_delay_non_negative"]
    back = circle_obs("LOITER_WAIT_RL", 0.0)
    back[50].px4_us = 1
    assert not grade("integration", st, back, 120, 80, True, Tolerances()).checks["px4_time_monotonic"]
    assert isinstance(grade("weird", st, back, 120, 80, True, Tolerances()), GradeResult)


def _rl_pipeline_run(**over):
    """A passing rl_land run with rl_service evidence; ``over`` replaces RlEvidence fields."""
    st = statuses("TAKEOFF", "LOITER_WAIT_RL", "RL_GUIDED_APPROACH", "RL_ROLLOUT", "LANDED", "DISARMED")
    obs = [
        ObsSample(1.0, 1.0, 10, "RL_GUIDED_APPROACH", 0, 0, 20, 40, 0),
        ObsSample(3.0, 3.0, 20, "RL_ROLLOUT", 0, 0, 0.3, 5.0, 1.0),  # touchdown 5 m short
        ObsSample(6.5, 6.5, 30, "DISARMED", 0, 0, 0.3, -12.0, 2.0),  # stopped 12 m past
    ]
    ev = RlEvidence(
        policy_names=["baseline_v1@sha256:9ef5680dc37f"],
        command_times=[i * 0.05 for i in range(180)],  # 20 Hz over the ~9 s stop-hold window
        accepted_max=140,
        rejected_max=2,
        direct_pitch_n=60,
        direct_throttle_n=60,
    )
    for k, v in over.items():
        setattr(ev, k, v)
    return grade("rl_land", st, obs, 120, 80, True, Tolerances(), nav=_rl_land_nav(), rl=ev)


def test_grade_rl_land_pipeline_pass(monkeypatch):
    monkeypatch.delenv("E2E_EXPECTED_POLICY_LABEL", raising=False)
    res = _rl_pipeline_run()
    assert res.passed, res.checks
    for k in ("policy_loaded", "inference_rate", "commands_accepted", "direct_pitch_forwarded"):
        assert res.checks[k]
    assert res.checks["rl_land_sequence"] and res.checks["stop_along"] and res.checks["stop_cross"]
    assert res.metrics["inference_rate_hz"] == pytest.approx(20.0, rel=0.1)
    assert res.metrics["touchdown_along_m"] == 5.0 and res.metrics["stop_along_m"] == -12.0


def test_grade_rl_land_policy_loaded_matches_expected_label(monkeypatch):
    """Substring ``sha256:`` is not enough when the runner pins the digest label."""
    label = "baseline_v1@sha256:9ef5680dc37f"
    monkeypatch.setenv("E2E_EXPECTED_POLICY_LABEL", label)
    assert _rl_pipeline_run().checks["policy_loaded"]
    spoof = _rl_pipeline_run(policy_names=["attacker@sha256:deadbeef0000"])
    assert not spoof.checks["policy_loaded"]
    assert not spoof.passed


@pytest.mark.parametrize(
    ("over", "check"),
    [
        ({"policy_names": ["baseline_v1"]}, "policy_loaded"),  # no verified hash
        ({"command_times": [i * 0.5 for i in range(14)]}, "inference_rate"),  # 2 Hz
        ({"accepted_max": 50}, "commands_accepted"),
        ({"rejected_max": 20}, "commands_accepted"),  # > 5 % rejected
        ({"direct_pitch_n": 0}, "direct_pitch_forwarded"),
        ({"direct_throttle_n": 0}, "direct_throttle_forwarded"),
    ],
)
def test_grade_rl_land_pipeline_each_gate_fails(over, check, monkeypatch):
    monkeypatch.delenv("E2E_EXPECTED_POLICY_LABEL", raising=False)
    res = _rl_pipeline_run(**over)
    assert not res.checks[check]
    assert not res.passed


def test_grade_rl_land_pipeline_needs_rollout_and_stop_near_target(monkeypatch):
    monkeypatch.delenv("E2E_EXPECTED_POLICY_LABEL", raising=False)
    st = statuses("TAKEOFF", "LOITER_WAIT_RL", "RL_GUIDED_APPROACH", "LANDING", "LANDED", "DISARMED")
    far = [ObsSample(6.5, 6.5, 30, "DISARMED", 0, 0, 0.3, -90.0, 2.0)]
    ev = RlEvidence(["p@sha256:abc"], [i * 0.05 for i in range(140)], 140, 0, 5, 5)
    res = grade("rl_land", st, far, 120, 80, True, Tolerances(), nav=_rl_land_nav(), rl=ev)
    assert not res.checks["rl_land_sequence"]  # PX4 LANDING instead of RL_ROLLOUT
    assert not res.checks["stop_along"]
    # Without rl evidence (the spike) the pipeline checks are not added.
    spike = grade("rl_land", st, far, 120, 80, True, Tolerances(), nav=_rl_land_nav())
    assert "policy_loaded" not in spike.checks


def _short_flight(t0: float) -> tuple[list[StatusSample], list[ObsSample], list[NavSample]]:
    # WP1 along 1343 m, WP2 along 343 m, both at 30 m. Touchdown near the mark.
    st = [
        StatusSample(t0, "TAKEOFF", False),
        StatusSample(t0 + 5, "APPROACH", False),
        StatusSample(t0 + 20, "LANDED", False),
        StatusSample(t0 + 22, "DISARMED", False),
    ]
    obs = [
        ObsSample(t0 + 6, t0 + 5.99, 100, "APPROACH", 0, 0, 30.0, 1343.0, 1.0),
        ObsSample(t0 + 12, t0 + 11.99, 200, "APPROACH", 0, 0, 30.0, 343.0, 1.0),
        ObsSample(t0 + 21, t0 + 20.99, 300, "LANDED", 0, 0, 0.0, -10.0, 2.0),
    ]
    return st, obs, []


def test_short_reset_waits_for_disarm_then_records_the_second_flight():
    seq = ShortResetSequence()
    assert not seq.request_reset("APPROACH")
    assert not seq.finished("APPROACH")
    assert seq.request_reset("DISARMED")
    first = _short_flight(10.0)
    seq.on_reset_sent(*first)
    assert seq.phase == "resetting"
    assert not seq.recording()
    assert not seq.finished("IDLE")
    seq.on_reset_result(True, "ready")
    assert seq.recording()
    assert not seq.finished("TAKEOFF")
    assert seq.finished("DISARMED")
    seq.capture_second(*_short_flight(200.0))
    res = grade_short_pair(seq.flights, 120, 80, True, Tolerances(), waypoints=[(1343.0, 30.0), (343.0, 30.0)])
    assert res.passed, res.checks
    assert res.checks["flight1_short_sequence"] and res.checks["flight2_short_sequence"]
    assert res.metrics["flight1_flight_duration_s"] == pytest.approx(22.0)
    assert res.metrics["flight2_flight_duration_s"] == pytest.approx(22.0)


def test_short_reset_failure_does_not_pass_on_one_flight():
    seq = ShortResetSequence()
    seq.on_reset_sent(*_short_flight(10.0))
    seq.on_reset_result(False, "TIMEOUT")
    assert seq.finished("DISARMED")
    assert seq.note == "training reset TIMEOUT"
    res = grade_short_pair(seq.flights, 120, 80, True, Tolerances(), waypoints=[(1343.0, 30.0), (343.0, 30.0)])
    assert not res.passed
    assert not res.checks["two_flights"]


def test_short_first_flight_failsafe_does_not_ask_for_reset():
    seq = ShortResetSequence()
    assert not seq.request_reset("FAILSAFE_RTL")
    assert seq.finished("FAILSAFE_RTL")
    assert seq.phase == "failed"
    assert "before disarm" in seq.note


def test_short_no_failsafe_sees_px4_failsafe_flag():
    """Mission may stay out of FAILSAFE_* while PX4 itself enters failsafe."""
    st, obs, _ = _short_flight(10.0)
    nav = [
        NavSample(10.0, 3, True, 16.0, False, failsafe=False),
        NavSample(15.0, 3, True, 16.0, False, failsafe=True),
        NavSample(21.0, 3, False, 0.0, True, failsafe=False),
    ]
    res = grade("short", st, obs, 120, 80, True, Tolerances(), nav=nav)
    assert not res.checks["no_failsafe"]


def test_short_touchdown_uses_first_landed_not_stop_point():
    st = [
        StatusSample(10.0, "TAKEOFF", False),
        StatusSample(15.0, "APPROACH", False),
        StatusSample(20.0, "LANDED", False),
        StatusSample(25.0, "DISARMED", False),
    ]
    obs = [
        ObsSample(16.0, 15.99, 100, "APPROACH", 0, 0, 30.0, 400.0, 1.0),
        ObsSample(20.5, 20.49, 200, "LANDED", 0, 0, 0.2, 5.0, 2.0),
        ObsSample(24.0, 23.99, 300, "DISARMED", 0, 0, 0.0, -40.0, 3.0),
    ]
    res = grade("short", st, obs, 120, 80, True, Tolerances())
    assert res.metrics["touchdown_along_m"] == pytest.approx(5.0)
    assert res.metrics["stop_along_m"] == pytest.approx(-40.0)
