"""Autotune gain compare: prefer 4× when within tolerance, else keep 1×."""

from __future__ import annotations

import pytest

from scripts.model_scale.gain_compare import compare_autotune_gains

pytestmark = pytest.mark.unit



def test_identical_gains_prefer_four_x():
    g = {"FW_RR_P": 0.4, "FW_PR_P": 0.9, "FW_YR_P": 1.3}
    result = compare_autotune_gains(g, g, relative_tol=0.05)
    assert result.prefer_four_x is True
    assert result.within_tolerance is True
    assert result.diverged == ()


def test_small_relative_delta_still_prefers_four_x():
    one = {"FW_RR_P": 0.40, "FW_PR_P": 0.90, "FW_YR_P": 1.30}
    four = {"FW_RR_P": 0.41, "FW_PR_P": 0.92, "FW_YR_P": 1.32}  # <= 5%
    result = compare_autotune_gains(one, four, relative_tol=0.05)
    assert result.prefer_four_x is True
    assert result.within_tolerance is True


def test_large_delta_keeps_one_x_and_lists_diverged():
    one = {"FW_RR_P": 0.40, "FW_PR_P": 0.90, "FW_YR_P": 1.30}
    four = {"FW_RR_P": 0.60, "FW_PR_P": 0.90, "FW_YR_P": 1.30}  # 50% on RR_P
    result = compare_autotune_gains(one, four, relative_tol=0.05)
    assert result.prefer_four_x is False
    assert result.within_tolerance is False
    assert "FW_RR_P" in result.diverged
