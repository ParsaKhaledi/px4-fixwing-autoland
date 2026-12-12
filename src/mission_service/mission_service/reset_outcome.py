"""How the mission node cleans up after a training-reset attempt fails.

Kept free of ROS so unit tests can pin the TIMEOUT vs FAILED policy without
spinning a node. The node applies these flags under its lock.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResetFailureActions:
    """Flags the node applies when ``/rl_landing/reset`` does not return ready."""

    clear_latch: bool
    clear_require_mavlink_home: bool
    clear_defer_arm: bool


def actions_for_reset_failure(message: str) -> ResetFailureActions:
    """Return cleanup for a non-ready reset reply (``FAILED``, ``BUSY``, ``TIMEOUT``).

    FAILED/BUSY: the old aircraft is still flying (or restored), so drop the
    latch, stop waiting for a new MAVLink home, and release ``defer_arm``.

    TIMEOUT: PX4 was shut down and the pad never became ready. Clear the latch
    so a later reset is not stuck BUSY, and clear the MAVLink-home gate, but
    keep ``defer_arm`` so preflight cannot arm a half-ready vehicle.
    """
    if message == "TIMEOUT":
        return ResetFailureActions(
            clear_latch=True,
            clear_require_mavlink_home=True,
            clear_defer_arm=False,
        )
    return ResetFailureActions(
        clear_latch=True,
        clear_require_mavlink_home=True,
        clear_defer_arm=True,
    )
