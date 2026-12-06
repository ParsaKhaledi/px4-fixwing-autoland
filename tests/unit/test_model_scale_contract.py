"""Scale contract: S range, span cap, and locked geometric factors."""

from __future__ import annotations

import math

import pytest

from scripts.model_scale.contract import (
    STOCK_WINGSPAN_M,
    S_MAX,
    ScaleError,
    ScaleFactors,
    factors_for,
    validate_scale,
)

pytestmark = pytest.mark.unit


def test_stock_wingspan_and_s_max_are_locked():
    assert STOCK_WINGSPAN_M == 1.0
    assert S_MAX == pytest.approx(5.0)
    assert STOCK_WINGSPAN_M * S_MAX == pytest.approx(5.0)


def test_default_scale_is_one():
    assert validate_scale(1.0) == 1.0


def test_rejects_span_above_five_meters():
    with pytest.raises(ScaleError, match="span"):
        validate_scale(5.01)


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
