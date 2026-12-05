"""RL interface contract, closed loop: state machine + fake RL + kinematic PX4 mock.

Every fake-RL failure case must end in the documented safe behaviour; the
nominal case must hand over at the gate and land near the touchdown point.
(The real PX4 behaviour is covered by the SITL integration/e2e tests.)
"""

from dataclasses import replace

import pytest

from mission_service.model import MissionState
from tests.support.harness import run_closed_loop, touchdown_error_m

pytestmark = pytest.mark.contract
S = MissionState


@pytest.fixture
def cfg(cfg):
    """The shipped profile is short and does not handshake. These tests fly RL."""
    return replace(cfg, profile="rl")


def path(result):
    return [t[2] for t in result.transitions]


def test_nominal_handshake_handover_and_landing(cfg):
    r = run_closed_loop(cfg, "nominal")
    assert path(r) == [
        "PREFLIGHT_CHECKS",
        "ARM",
        "TAKEOFF",
        "LOITER_WAIT_RL",
        "RL_GUIDED_APPROACH",
        "LANDING",
        "LANDED",
        "DISARMED",
    ]
    assert r.sm.gate.rejected == 0 and r.sm.gate.accepted > 100
    assert touchdown_error_m(r) < 30.0
    assert any("land_start" in c for c in r.px4_commands)


@pytest.mark.parametrize(
    "scenario,reason",
    [
        ("silent", "RL_TAKEOVER_TIMEOUT"),
        ("garbage", "RL_TAKEOVER_TIMEOUT"),
        ("stale", "RL_TAKEOVER_TIMEOUT"),
        ("too_early", "RL_TAKEOVER_TIMEOUT"),
        ("wrong_session", "RL_TAKEOVER_TIMEOUT"),
    ],
)
def test_rl_never_gets_control_keeps_loitering_then_rtl(cfg, scenario, reason):
    r = run_closed_loop(cfg, scenario)
    p = path(r)
    assert "RL_GUIDED_APPROACH" not in p  # the bad RL never got control
    rtl = next(t for t in r.transitions if t[2] == "FAILSAFE_RTL")
    assert rtl[3] == reason
    loiter_entry = next(t for t in r.transitions if t[2] == "LOITER_WAIT_RL")[0]
    assert rtl[0] - loiter_entry >= cfg.rl_interface.takeover_timeout_s  # kept loitering first
    assert r.final_state == S.DISARMED  # RTL used the landing pattern
    assert touchdown_error_m(r) < 30.0


def test_rejected_reasons_are_recorded(cfg):
    for scenario, reason in [("garbage", "BAD_RANGE"), ("stale", "STALE"), ("too_early", "NOT_IN_CONTROL")]:
        r = run_closed_loop(cfg, scenario, max_time_s=120)
        assert r.sm.last_reject_reason in (reason, "NOT_IN_CONTROL"), scenario


@pytest.mark.parametrize("scenario,reason", [("dropout", "RL_LOST:SILENT"), ("abort", "RL_ABORT")])
def test_rl_lost_mid_approach_loiter_then_rtl(cfg, scenario, reason):
    r = run_closed_loop(cfg, scenario)
    p = path(r)
    assert p[:5] == ["PREFLIGHT_CHECKS", "ARM", "TAKEOFF", "LOITER_WAIT_RL", "RL_GUIDED_APPROACH"]
    fl = next(t for t in r.transitions if t[2] == "FAILSAFE_LOITER")
    assert fl[3] == reason
    rtl = next(t for t in r.transitions if t[2] == "FAILSAFE_RTL")
    assert rtl[0] - fl[0] == pytest.approx(cfg.failsafe.rl_lost_loiter_s, abs=0.2)
    assert r.final_state == S.DISARMED


def test_rl_blip_recovers_on_new_session(cfg):
    r = run_closed_loop(cfg, "blip")
    p = path(r)
    assert "FAILSAFE_LOITER" in p and p[p.index("FAILSAFE_LOITER") + 1] == "RL_GUIDED_APPROACH"
    assert r.sm.rl_attempt == 2 and p[-3:] == ["LANDING", "LANDED", "DISARMED"]


def test_attempts_exhausted_goes_straight_to_rtl(cfg):
    one = replace(cfg, failsafe=replace(cfg.failsafe, max_rl_attempts=1))
    r = run_closed_loop(one, "blip")
    rtl = next(t for t in r.transitions if t[2] == "FAILSAFE_RTL")
    assert rtl[3] == "RL_ATTEMPTS_EXHAUSTED"


def test_no_rl_at_all(cfg):
    r = run_closed_loop(cfg, None)
    assert "RL_GUIDED_APPROACH" not in path(r) and r.final_state == S.DISARMED


def test_px4_link_blip_in_flight_is_survived(cfg):
    r = run_closed_loop(cfg, "nominal", link_drop=(60.0, 61.0))
    assert r.final_state == S.DISARMED and r.sm.px4_restarts == 0
