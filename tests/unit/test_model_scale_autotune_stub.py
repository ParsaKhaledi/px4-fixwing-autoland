"""Autotune bake runner stub: MAVLink command contract without SITL."""

from __future__ import annotations

import pytest

from scripts.model_scale.autotune_runner import (
    MAV_CMD_DO_AUTOTUNE_ENABLE,
    AutotuneBakePlan,
    build_bake_plan,
)

pytestmark = pytest.mark.unit


def test_autotune_command_id_matches_px4():
    assert MAV_CMD_DO_AUTOTUNE_ENABLE == 212


def test_bake_plan_lists_one_then_four_then_compare():
    plan = build_bake_plan(scale=2.0)
    assert isinstance(plan, AutotuneBakePlan)
    assert plan.scale == 2.0
    assert plan.speed_factors == (1, 4)
    assert plan.uses_mission_service is False
    assert any("Hold" in s for s in plan.steps)
    assert any("AUTOTUNE" in s or "212" in s for s in plan.steps)
    assert any("compare" in s.lower() for s in plan.steps)
