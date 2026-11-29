"""Policy interface shared by every policy the RL service can load.

The service never talks to PX4. It turns one ``RlObservation`` into one
``RlCommand`` per tick; the mission's ``rl_gate`` validates, clamps and
forwards it. Every policy kind (the deterministic baseline today, an approved
PPO later) implements :class:`Policy` so the node, the inference loop and the
e2e grading stay the same when the artifact changes.

No ROS imports: unit tests run on a host without ROS.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

NAN = float("nan")

# RlStatus / MissionState values the policies care about (stable API).
STATE_RL_GUIDED_APPROACH = 5
STATE_RL_ROLLOUT = 14


@dataclass(frozen=True)
class PolicyObservation:
    """The subset of ``RlObservation`` the policies read (runway frame, SI units).

    ``runway_along_m`` is metres BEFORE touchdown (negative = past it),
    ``runway_cross_m`` metres right of the centreline, heights above the
    touchdown point, NED velocity (down positive).
    """

    seq: int
    stamp_s: float
    mission_state: int
    runway_along_m: float
    runway_cross_m: float
    height_m: float
    course_rad: float
    groundspeed_mps: float
    airspeed_eas_mps: float
    pitch_rad: float
    velocity_down_mps: float
    runway_heading_rad: float
    gate_along_m: float
    gate_height_m: float

    def is_finite(self) -> bool:
        """True when every geometric field a policy needs is a real number."""
        return all(
            math.isfinite(v)
            for v in (
                self.runway_along_m,
                self.runway_cross_m,
                self.height_m,
                self.course_rad,
                self.runway_heading_rad,
                self.gate_along_m,
                self.gate_height_m,
            )
        )


@dataclass(frozen=True)
class PolicyAction:
    """One policy output, in RlCommand units. NaN = field not commanded.

    ``phase`` is a label for logs and tests (LEG, FINAL, FLARE, ROLLOUT).
    """

    phase: str
    course_rad: float
    altitude_m: float = NAN
    height_rate_mps: float = NAN
    equivalent_airspeed_mps: float = NAN
    pitch_rad: float = NAN
    throttle: float = NAN


class Policy(Protocol):
    """What the inference loop calls. Implementations must be deterministic per call."""

    def reset(self) -> None:
        """Forget latched phases (called on every new RL session)."""

    def act(self, obs: PolicyObservation) -> PolicyAction:
        """Map one observation to one action."""
        ...
