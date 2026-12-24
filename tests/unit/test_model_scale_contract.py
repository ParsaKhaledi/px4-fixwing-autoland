"""Scale contract: S range, span cap, and locked geometric factors."""

from __future__ import annotations

import math

import pytest

from scripts.model_scale.contract import (
    S_MAX,
    STOCK_WINGSPAN_M,
    ScaleError,
    ScaleFactors,
    baked_params_relpath,
    e2e_grade_bounds,
    factors_for,
    scale_tag,
    validate_scale,
)

pytestmark = pytest.mark.unit


def test_stock_wingspan_and_s_max_are_locked():
    assert STOCK_WINGSPAN_M == 1.0
    assert pytest.approx(10.0) == S_MAX
    assert pytest.approx(10.0) == STOCK_WINGSPAN_M * S_MAX


def test_default_scale_is_one():
    assert validate_scale(1.0) == 1.0


def test_rejects_span_above_ten_meters():
    with pytest.raises(ScaleError, match="span"):
        validate_scale(10.01)
    assert validate_scale(10.0) == 10.0


def test_rejects_non_positive_scale():
    with pytest.raises(ScaleError, match="positive"):
        validate_scale(0.0)
    with pytest.raises(ScaleError, match="positive"):
        validate_scale(-1.0)


def test_factors_at_s_equals_two_are_known_literals():
    f = factors_for(2.0)
    assert isinstance(f, ScaleFactors)
    assert f.length == 2.0
    assert f.area == 4.0
    assert f.mass == 8.0
    assert f.inertia == 32.0
    assert f.velocity == pytest.approx(math.sqrt(2.0))
    assert f.thrust == 8.0
    assert f.span_m == 2.0


def test_scale_tag_and_baked_params_relpath():
    assert scale_tag(5.0) == "s5"
    assert scale_tag(2.5) == "s2.5"
    assert baked_params_relpath(5) == "baked/s5.params"


def test_e2e_grade_bounds_scale_stock_gates_with_s():
    stock = e2e_grade_bounds(1.0)
    assert stock == {
        "span_m": 1.0,
        "along_m": 60.0,
        "cross_m": 30.0,
        "total_m": 60.0,
        "waypoint_pos_m": 30.0,
    }
    s5 = e2e_grade_bounds(5.0)
    assert s5["span_m"] == 5.0
    assert s5["along_m"] == 300.0
    assert s5["cross_m"] == 150.0
    assert s5["total_m"] == 300.0
    assert s5["waypoint_pos_m"] == 150.0
    s10 = e2e_grade_bounds(10.0)
    assert s10["span_m"] == 10.0
    assert s10["along_m"] == 600.0
    assert s10["cross_m"] == 300.0
    assert s10["total_m"] == 600.0
    assert s10["waypoint_pos_m"] == 300.0
