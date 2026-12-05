"""Closed loop of the short and demo profiles against the kinematic mock."""

from dataclasses import replace

import pytest

from mission_service.model import MissionState
from tests.support.harness import run_closed_loop

pytestmark = pytest.mark.unit


def test_short_reaches_disarmed_without_loiter_or_rtl(cfg):
    result = run_closed_loop(cfg, None)
    assert result.final_state == MissionState.DISARMED, result.states
    labels = " ".join(result.px4_commands)
    assert "loiter" not in labels
    assert "rtl" not in labels


def test_demo_holds_then_rtl(cfg):
    demo = replace(cfg, profile="demo")
    result = run_closed_loop(demo, None)
    assert result.final_state == MissionState.DISARMED, result.states
    labels = " ".join(result.px4_commands)
    assert "loiter" in labels
    assert "rtl" in labels
