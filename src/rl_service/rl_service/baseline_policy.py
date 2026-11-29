"""Deterministic baseline landing policy (plan §3.1), packaged behind :class:`Policy`.

This is NOT a learned policy. It is the hand-written controller the trained
PPO has to beat (docs/plans/rl_integration_plan.md §3.1), shipped as a
versioned, hashed artifact so the RL service, the inference loop and the
``e2e-rl`` flight exercise the same load-and-run path a trained policy uses.

Phases (latched forward only, reset on a new session):

LEG      Takeover point (the loiter) to the extended centreline. Intercept a
         point ``intercept_extra_m`` beyond the approach gate, then track the
         centreline with a lookahead law and descend on the glide path,
         capped at ``cruise_height_m``. TECS flies pitch and throttle.
FINAL    Inside the approach gate and established (cross-track and course
         close): glide path aimed ``aim_before_touchdown_m`` short of the
         touchdown point, tighter lookahead, final EAS. Still TECS.
FLARE    Below ``flare_height_m``: exponential flare. The target sink is
         ``max(h / tau, min_sink)``; pitch is a base plus a gain on the sink
         error, boxed to the flare limits; throttle is direct (idle). Both
         pitch_direct and throttle_direct go to PX4 through the gate.
ROLLOUT  Mission state RL_ROLLOUT (PX4 reports landed): hold a small nose-up
         pitch and idle throttle on the runway heading until the mission
         sees the stop and disarms. The wheels are unbraked, so the stop is
         touchdown plus a coast.

Inputs come from ``RlObservation`` only; outputs are ``RlCommand`` fields.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields
from typing import Any

from .policy import STATE_RL_ROLLOUT, PolicyAction, PolicyObservation

LEG, FINAL, FLARE, ROLLOUT = "LEG", "FINAL", "FLARE", "ROLLOUT"
_ORDER = {LEG: 0, FINAL: 1, FLARE: 2, ROLLOUT: 3}


def wrap_pi(a: float) -> float:
    """Wrap an angle to [-pi, pi)."""
    return (a + math.pi) % (2 * math.pi) - math.pi


@dataclass(frozen=True)
class BaselineParams:
    """Tunables of the baseline. Loaded from the artifact's ``params.json``."""

    cruise_height_m: float
    intercept_extra_m: float
    lookahead_m: float
    final_lookahead_m: float
    eas_leg_mps: float
    eas_final_mps: float
    glide_slope_deg: float
    aim_before_touchdown_m: float
    final_max_cross_m: float
    aligned_deg: float
    flare_height_m: float
    flare_tau_s: float
    flare_min_sink_mps: float
    flare_pitch_base_deg: float
    flare_pitch_gain_deg_per_mps: float
    flare_pitch_min_deg: float
    flare_pitch_max_deg: float
    flare_throttle: float
    rollout_pitch_deg: float
    rollout_throttle: float
    ground_height_rate_mps: float

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BaselineParams:
        """Strict: every key required, no unknown keys, all finite numbers."""
        names = {f.name for f in fields(cls)}
        missing = sorted(names - set(data))
        unknown = sorted(set(data) - names)
        if missing or unknown:
            raise ValueError(f"baseline params: missing={missing} unknown={unknown}")
        values = {k: float(data[k]) for k in names}
        bad = [k for k, v in values.items() if not math.isfinite(v)]
        if bad:
            raise ValueError(f"baseline params not finite: {bad}")
        p = cls(**values)
        if not 0.0 <= p.flare_throttle <= 1.0 or not 0.0 <= p.rollout_throttle <= 1.0:
            raise ValueError("baseline params: throttles must be in [0, 1]")
        if p.flare_pitch_min_deg >= p.flare_pitch_max_deg:
            raise ValueError("baseline params: flare_pitch_min_deg must be < flare_pitch_max_deg")
        if p.flare_height_m <= 0 or p.flare_tau_s <= 0:
            raise ValueError("baseline params: flare height and tau must be > 0")
        return p


class BaselinePolicy:
    """See module docstring. One instance per RL service; :meth:`reset` per session."""

    kind = "deterministic_baseline"

    def __init__(self, params: BaselineParams) -> None:
        self.p = params
        self.phase = LEG

    def reset(self) -> None:
        self.phase = LEG

    def _latch(self, phase: str) -> str:
        # LEG and FINAL may switch freely. FLARE and ROLLOUT only move forward:
        # never back to an air phase (no re-climb near the ground).
        if self.phase in (LEG, FINAL) or _ORDER[phase] > _ORDER[self.phase]:
            self.phase = phase
        return self.phase

    def _glide_height(self, along_m: float) -> float:
        return (along_m - self.p.aim_before_touchdown_m) * math.tan(math.radians(self.p.glide_slope_deg))

    def act(self, obs: PolicyObservation) -> PolicyAction:
        p = self.p
        rh = obs.runway_heading_rad
        along, cross, h = obs.runway_along_m, obs.runway_cross_m, obs.height_m
        aligned = math.isfinite(obs.course_rad) and abs(wrap_pi(obs.course_rad - rh)) < math.radians(p.aligned_deg)

        if obs.mission_state == STATE_RL_ROLLOUT:
            phase = self._latch(ROLLOUT)
        elif self.phase in (FLARE, ROLLOUT) or h < p.flare_height_m:
            phase = self._latch(FLARE)
        elif along <= obs.gate_along_m and abs(cross) <= p.final_max_cross_m and aligned:
            phase = self._latch(FINAL)
        else:
            # Not established inside the gate: LEG again, which climbs back
            # to the intercept (a go-around). Only air phases reach here.
            self.phase = LEG
            phase = LEG

        if phase == ROLLOUT:
            return PolicyAction(
                ROLLOUT,
                course_rad=wrap_pi(rh - math.atan2(cross, p.final_lookahead_m)),
                height_rate_mps=p.ground_height_rate_mps,
                pitch_rad=math.radians(p.rollout_pitch_deg),
                throttle=p.rollout_throttle,
            )
        if phase == FLARE:
            sink_target = max(max(h, 0.0) / p.flare_tau_s, p.flare_min_sink_mps)
            hdot_target = -sink_target
            hdot = -obs.velocity_down_mps if math.isfinite(obs.velocity_down_mps) else hdot_target
            # Sinking faster than the target -> positive error -> more nose-up.
            pitch_deg = p.flare_pitch_base_deg + p.flare_pitch_gain_deg_per_mps * (hdot_target - hdot)
            pitch_deg = min(p.flare_pitch_max_deg, max(p.flare_pitch_min_deg, pitch_deg))
            return PolicyAction(
                FLARE,
                course_rad=wrap_pi(rh - math.atan2(cross, p.final_lookahead_m)),
                height_rate_mps=hdot_target,
                pitch_rad=math.radians(pitch_deg),
                throttle=p.flare_throttle,
            )
        if phase == FINAL:
            return PolicyAction(
                FINAL,
                course_rad=wrap_pi(rh - math.atan2(cross, p.final_lookahead_m)),
                altitude_m=max(0.0, self._glide_height(along)),
                equivalent_airspeed_mps=p.eas_final_mps,
            )
        course, alt = self._leg(obs, aligned)
        return PolicyAction(LEG, course_rad=course, altitude_m=alt, equivalent_airspeed_mps=p.eas_leg_mps)

    def _leg(self, obs: PolicyObservation, aligned: bool) -> tuple[float, float]:
        """Intercept-then-lookahead to the centreline (same law as fake_rl.brain.guidance)."""
        p = self.p
        rh = obs.runway_heading_rad
        along, cross = obs.runway_along_m, obs.runway_cross_m
        intercept_along = obs.gate_along_m + p.intercept_extra_m
        established = along > obs.gate_along_m + 100.0 and abs(cross) < 120.0 and aligned
        glide = min(p.cruise_height_m, max(obs.gate_height_m, self._glide_height(along)))
        if not established and along < intercept_along + 400.0 and not (aligned and along > obs.gate_along_m):
            # Runway frame: forward (towards touchdown) = -along, right = +cross.
            d_along, d_cross = along - intercept_along, -cross
            course = wrap_pi(rh + math.atan2(d_cross, d_along))
            if math.hypot(d_along, d_cross) < 150.0:
                course = wrap_pi(rh - math.atan2(cross, p.lookahead_m))
            return course, p.cruise_height_m
        return wrap_pi(rh - math.atan2(cross, p.lookahead_m)), glide
