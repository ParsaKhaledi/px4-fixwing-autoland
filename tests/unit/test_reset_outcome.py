"""Seam: actions_for_reset_failure — TIMEOUT vs FAILED cleanup policy."""

from mission_service.reset_outcome import actions_for_reset_failure


def test_timeout_keeps_defer_arm_and_clears_latch_and_home_gate():
    acts = actions_for_reset_failure("TIMEOUT")
    assert acts.clear_latch is True
    assert acts.clear_require_mavlink_home is True
    assert acts.clear_defer_arm is False


def test_failed_releases_defer_arm_and_clears_latch():
    acts = actions_for_reset_failure("FAILED")
    assert acts.clear_latch is True
    assert acts.clear_require_mavlink_home is True
    assert acts.clear_defer_arm is True


def test_busy_matches_failed_cleanup():
    assert actions_for_reset_failure("BUSY") == actions_for_reset_failure("FAILED")
