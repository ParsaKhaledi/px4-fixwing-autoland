"""Ground-phase environment for flare, touchdown, rollout, and taxi.

This is C4. It is separate from ``LandingEnv`` because the air policy's
episode ends at the flare point (C5). Nothing here flies a vehicle: a
backend, when one is attached, only returns telemetry.

The plan text says "14 dims". The feature list in that same paragraph is
15 scalars, because the phase one-hot (flare, ground, taxi) is three
values plus the ground-contact flag. This module keeps every listed
feature and sets the original list to 15. Three pitch-limit channels
are appended, so ``OBSERVATION_DIM`` is 18. No listed feature is dropped.

Sign convention, stated so a backend does not flip it:
``along_to_stop_m`` is metres still short of the stop point. Positive
means the aircraft has not reached the target. Negative means it has
gone past and cannot reverse. ``vertical_speed_mps`` is ENU, positive up,
matching ``FixedWingLongitudinalSetpoint.height_rate``. Sink rate at
contact is ``max(0, -vertical_speed_mps)``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, ClassVar, Protocol

import numpy as np

from mission_service.pitch_limits import (
    bounds_rad,
    canonical_phase,
    clamp_pitch_command,
    default_rate_rad_s,
    pitch_penalty_terms,
)

# Flare / touchdown / rollout box. Same numbers as rl_gate. The action in
# [-1, 1] is mapped into this box, then the step limit runs.
_PITCH_MIN_RAD, _PITCH_MAX_RAD = bounds_rad("FLARE")
_THROTTLE_MAX = 0.35
_COURSE_OFFSET_MAX_RAD = math.radians(10.0)
_PITCH_MARGIN_RAD = math.radians(2.0)
_ROLL_LIMIT_RAD = math.radians(10.0)
# Assumed step when a caller maps an action without telemetry dt.
_DEFAULT_DT_S = 0.05

# The listed features, in observation order. 2 + 2 + 2 + 5 + 1 + 3 = 15.
OBSERVATION_NAMES: tuple[str, ...] = (
    "along_to_stop_m",
    "cross_m",
    "height_agl_m",
    "vertical_speed_mps",
    "groundspeed_mps",
    "airspeed_eas_mps",
    "pitch_rad",
    "roll_rad",
    "yaw_error_rad",
    "pitch_rate_rps",
    "roll_rate_rps",
    "ground_contact",
    "phase_flare",
    "phase_ground",
    "phase_taxi",
    # Current phase box and the step limit, so the policy sees the constraint.
    "pitch_limit_min_rad",
    "pitch_limit_max_rad",
    "pitch_rate_limit_rps",
)

# Divisors that bring a normal flare/rollout sample into about [-1, 1].
_OBSERVATION_SCALES: tuple[float, ...] = (
    100.0,
    30.0,
    15.0,
    5.0,
    20.0,
    25.0,
    math.pi / 2.0,
    math.pi / 2.0,
    math.pi,
    1.0,
    1.0,
    1.0,
    1.0,
    1.0,
    1.0,
    math.pi / 2.0,
    math.pi / 2.0,
    1.0,
)

PHASES: tuple[str, ...] = ("flare", "ground", "taxi")


@dataclass(frozen=True)
class TouchdownConfig:
    """Weights and limits for the ground policy. Not a tuned flight law.

    ``A_COAST_MPS2`` is ``v^2 / (2 d)`` for the plan's 13 m/s coast of 25 m
    (169 / 50 = 3.38). It is a starting number for the reward, not a
    system-identification result.
    """

    OBSERVATION_DIM: int = 18
    ACTION_DIM: int = 3
    ACTION_LOW: float = -1.0
    ACTION_HIGH: float = 1.0

    PITCH_MIN_RAD: float = _PITCH_MIN_RAD
    PITCH_MAX_RAD: float = _PITCH_MAX_RAD
    THROTTLE_MAX: float = _THROTTLE_MAX
    COURSE_OFFSET_MAX_RAD: float = _COURSE_OFFSET_MAX_RAD

    # v_ref(d) = sqrt(2 * a_coast * d), d = max(along_to_stop, 0).
    A_COAST_MPS2: float = 3.38
    SINK_CONTACT_WEIGHT: float = 10.0
    PITCH_BAND_WEIGHT: float = 5.0
    BOUNCE_PENALTY: float = 25.0
    COAST_SPEED_WEIGHT: float = 0.5
    # The plan's terminal term is -|e_stop|, so this weight is 1.
    STOP_ERROR_WEIGHT: float = 1.0
    OVERRUN_WEIGHT: float = 8.0
    CROSS_TRACK_WEIGHT: float = 0.02
    THROTTLE_WEIGHT: float = 0.05
    # Extra pitch and ground-throttle terms. The band weight still pays the
    # measured overshoot. These pay the approach, the saturated command, the
    # requested step, and throttle that is useless on the ground.
    PITCH_MARGIN_WEIGHT: float = 1.0
    PITCH_SATURATION_WEIGHT: float = 2.0
    PITCH_STEP_WEIGHT: float = 3.0
    THROTTLE_MISUSE_WEIGHT: float = 1.0

    STOP_SPEED_MPS: float = 0.2
    STOP_HOLD_S: float = 2.0
    SUCCESS_ALONG_M: float = 3.0
    SUCCESS_CROSS_M: float = 3.0
    SUCCESS_SINK_MPS: float = 1.0
    FAIL_SINK_MPS: float = 2.0
    OVERRUN_FAIL_M: float = 10.0
    CROSS_FAIL_M: float = 15.0
    BOUNCE_HEIGHT_M: float = 0.5
    ROLL_HEIGHT_M: float = 2.0
    MAX_EPISODE_STEPS: int = 800

    def __post_init__(self) -> None:
        if len(OBSERVATION_NAMES) != self.OBSERVATION_DIM:
            raise ValueError("observation dimension does not match the feature list")
        if len(_OBSERVATION_SCALES) != self.OBSERVATION_DIM:
            raise ValueError("observation scales do not match the feature list")
        if self.A_COAST_MPS2 <= 0:
            raise ValueError("A_COAST_MPS2 must be positive")
        if self.THROTTLE_MAX < 0 or self.THROTTLE_MAX > 1:
            raise ValueError("THROTTLE_MAX must lie in [0, 1]")


CommandData = Mapping[str, float]


class TouchdownBackend(Protocol):
    """reset/step contract for a ground-phase simulator. Not an implementation."""

    def reset(self, *, seed: int | None = None, options: dict[str, Any] | None = None) -> dict[str, Any]: ...

    def step(self, command: CommandData) -> dict[str, Any]: ...

    def close(self) -> None: ...


class TouchdownEnv:
    """Flare-through-stop core: observation, action map, reward, termination.

    The mission, not this class, forces throttle to 0 past the target.
    The action map can still emit a positive throttle. Overrun is penalised
    here and is also a failure past 10 m while the aircraft is moving.
    """

    def __init__(self, config: TouchdownConfig | None = None) -> None:
        self.config = config or TouchdownConfig()
        self.reset()

    def reset(self) -> None:
        """Clear contact, bounce, sink, and the stop timer. No simulator call."""
        self.episode_steps = 0
        self.had_contact = False
        self.bounced = False
        self.bounce_penalized = False
        # Positive-down sink at the first ground-contact sample. None until then.
        self.touchdown_sink_mps: float | None = None
        self.slow_time_s = 0.0
        # Step limit state. None means the next command is measured from 0.
        self._last_pitch_rad: float | None = None

    @staticmethod
    def _finite(value: Any, name: str) -> float:
        try:
            result = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name} must be numeric") from exc
        if not math.isfinite(result):
            raise ValueError(f"{name} must be finite")
        return result

    def validate(self, data: Mapping[str, Any]) -> None:
        """Require the telemetry this core reads. EAS may be zero on the ground."""
        required = (
            "along_to_stop_m",
            "cross_m",
            "height_agl_m",
            "vertical_speed_mps",
            "groundspeed_mps",
            "airspeed_eas_mps",
            "pitch_rad",
            "roll_rad",
            "yaw_error_rad",
            "pitch_rate_rps",
            "roll_rate_rps",
            "ground_contact",
            "phase",
            "dt_s",
        )
        missing = [key for key in required if key not in data]
        if missing:
            raise ValueError(f"Missing touchdown fields: {missing}")
        for key in required:
            if key in ("ground_contact", "phase"):
                continue
            self._finite(data[key], key)
        if data["phase"] not in PHASES:
            raise ValueError(f"phase must be one of {PHASES}")
        if self._finite(data["dt_s"], "dt_s") <= 0:
            raise ValueError("dt_s must be positive")
        if self._finite(data["airspeed_eas_mps"], "airspeed_eas_mps") < 0:
            raise ValueError("airspeed_eas_mps cannot be negative")

    def build_observation(self, data: Mapping[str, Any]) -> np.ndarray:
        """Normalized float32 vector in the order of ``OBSERVATION_NAMES``."""
        self.validate(data)
        phase = str(data["phase"])
        raw = np.array(
            [
                self._finite(data["along_to_stop_m"], "along_to_stop_m"),
                self._finite(data["cross_m"], "cross_m"),
                self._finite(data["height_agl_m"], "height_agl_m"),
                self._finite(data["vertical_speed_mps"], "vertical_speed_mps"),
                self._finite(data["groundspeed_mps"], "groundspeed_mps"),
                self._finite(data["airspeed_eas_mps"], "airspeed_eas_mps"),
                self._finite(data["pitch_rad"], "pitch_rad"),
                self._finite(data["roll_rad"], "roll_rad"),
                self._finite(data["yaw_error_rad"], "yaw_error_rad"),
                self._finite(data["pitch_rate_rps"], "pitch_rate_rps"),
                self._finite(data["roll_rate_rps"], "roll_rate_rps"),
                1.0 if bool(data["ground_contact"]) else 0.0,
                1.0 if phase == "flare" else 0.0,
                1.0 if phase == "ground" else 0.0,
                1.0 if phase == "taxi" else 0.0,
                bounds_rad(phase)[0],
                bounds_rad(phase)[1],
                default_rate_rad_s(),
            ],
            dtype=np.float32,
        )
        scales = np.asarray(_OBSERVATION_SCALES, dtype=np.float32)
        observation = np.clip(raw / scales, -1.0, 1.0).astype(np.float32)
        if observation.shape != (self.config.OBSERVATION_DIM,):
            raise RuntimeError("unexpected touchdown observation shape")
        return observation

    def map_action(self, action: Any, current_data: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Map a Box(3) action to pitch, throttle, and course offset.

        Index 0 is pitch, from +2.5 deg to +15 deg (flare, touchdown, rollout).
        Index 1 is throttle, from 0 to 0.35.
        Index 2 is course offset, from -10 deg to +10 deg.
        The pitch that leaves this method is also step-limited.
        ``current_data`` supplies the phase and ``dt_s`` for that limit.
        """
        values = np.asarray(action, dtype=np.float32)
        if values.shape != (self.config.ACTION_DIM,):
            raise ValueError(f"Expected action shape ({self.config.ACTION_DIM},), got {values.shape}")
        if not np.all(np.isfinite(values)):
            raise ValueError("Action contains NaN or infinity")
        values = np.clip(values, self.config.ACTION_LOW, self.config.ACTION_HIGH)
        # (action + 1) / 2 maps [-1, 1] onto [0, 1].
        unit = (float(values[1]) + 1.0) / 2.0
        phase = "flare"
        dt_s = _DEFAULT_DT_S
        if current_data is not None:
            phase = str(current_data.get("phase", "flare"))
            if "dt_s" in current_data:
                dt_s = float(current_data["dt_s"])
        pitch_lo, pitch_hi = bounds_rad(phase)
        pitch_unit = (float(values[0]) + 1.0) / 2.0
        requested = pitch_lo + pitch_unit * (pitch_hi - pitch_lo)
        previous = 0.0 if self._last_pitch_rad is None else self._last_pitch_rad
        # Same limiter the command gate uses, including the first step from 0.
        pitch, limited = clamp_pitch_command(
            requested,
            phase=phase,
            previous_rad=self._last_pitch_rad,
            dt_s=dt_s,
            enabled=True,
        )
        self._last_pitch_rad = pitch
        return {
            "pitch_rad": float(pitch),
            "pitch_requested_rad": float(requested),
            "pitch_previous_rad": float(previous),
            "pitch_limited": bool(limited),
            "pitch_phase": canonical_phase(phase),
            "throttle": float(unit * self.config.THROTTLE_MAX),
            "course_offset_rad": float(values[2]) * self.config.COURSE_OFFSET_MAX_RAD,
        }

    def reward_terms(
        self,
        current: Mapping[str, Any],
        nxt: Mapping[str, Any],
        command: Mapping[str, Any],
        *,
        first_contact: bool,
        bounce_now: bool,
    ) -> dict[str, float]:
        """One named term per plan bullet. The sum is the step reward.

        ``current`` is unused by the terms themselves (progress is versus
        the coast-speed profile, not versus the previous along-track). It
        stays in the signature so a transition is explicit.
        """
        del current
        cfg = self.config
        along = self._finite(nxt["along_to_stop_m"], "along_to_stop_m")
        # Distance still available for the coast profile. Past the target it is 0.
        distance = max(along, 0.0)
        v_ref = math.sqrt(2.0 * cfg.A_COAST_MPS2 * distance)
        speed = self._finite(nxt["groundspeed_mps"], "groundspeed_mps")
        pitch = self._finite(nxt["pitch_rad"], "pitch_rad")
        phase = canonical_phase(str(nxt.get("phase", "flare")))
        lo, hi = bounds_rad(phase)
        outside = max(0.0, pitch - hi) + max(0.0, lo - pitch)
        requested = float(command.get("pitch_requested_rad", command["pitch_rad"]))
        previous = float(command.get("pitch_previous_rad", 0.0))
        penalties = pitch_penalty_terms(
            measured_rad=pitch,
            commanded_rad=float(command["pitch_rad"]),
            requested_rad=requested,
            previous_rad=previous,
            lo_rad=lo,
            hi_rad=hi,
            margin_rad=_PITCH_MARGIN_RAD,
        )
        on_ground = bool(nxt.get("ground_contact")) or str(nxt.get("phase")) in ("ground", "taxi")
        throttle = float(command["throttle"])
        misuse = 0.0
        if on_ground and speed < 1.0 and throttle > 0.05:
            # Prop thrust while already stopped does not taxi this model.
            misuse += throttle
        if on_ground and along < 0.0 and throttle > 0.0:
            misuse += throttle
        sink = 0.0
        if first_contact:
            # ENU vertical speed: descending is negative, sink rate is positive down.
            sink = max(0.0, -self._finite(nxt["vertical_speed_mps"], "vertical_speed_mps"))
        overrun = abs(along) if along < 0.0 else 0.0
        terms = {
            "coast_speed": -cfg.COAST_SPEED_WEIGHT * abs(speed - v_ref),
            "cross_track": -cfg.CROSS_TRACK_WEIGHT * abs(self._finite(nxt["cross_m"], "cross_m")),
            "throttle_use": -cfg.THROTTLE_WEIGHT * float(command["throttle"]),
            "pitch_band": -cfg.PITCH_BAND_WEIGHT * outside,
            "pitch_margin": -cfg.PITCH_MARGIN_WEIGHT * penalties["margin"],
            "pitch_saturation": -cfg.PITCH_SATURATION_WEIGHT * penalties["saturation"],
            "pitch_step": -cfg.PITCH_STEP_WEIGHT * penalties["step"],
            "throttle_misuse": -cfg.THROTTLE_MISUSE_WEIGHT * misuse,
            "sink_contact": -cfg.SINK_CONTACT_WEIGHT * sink,
            "bounce": -cfg.BOUNCE_PENALTY if bounce_now else 0.0,
            "overrun": -cfg.OVERRUN_WEIGHT * overrun,
        }
        return terms

    def _update_contact(self, data: Mapping[str, Any]) -> tuple[bool, bool]:
        """Return (first_contact, bounce_now) and store sink, contact, bounce."""
        contact = bool(data["ground_contact"])
        height = self._finite(data["height_agl_m"], "height_agl_m")
        first_contact = contact and not self.had_contact
        if first_contact:
            self.touchdown_sink_mps = max(0.0, -self._finite(data["vertical_speed_mps"], "vertical_speed_mps"))
        # Bounce is a later sample above 0.5 m, not the contact sample itself.
        bounce_now = self.had_contact and height > self.config.BOUNCE_HEIGHT_M and not self.bounce_penalized
        if contact:
            self.had_contact = True
        if bounce_now:
            self.bounced = True
            self.bounce_penalized = True
        return first_contact, bounce_now

    def check_termination(self, data: Mapping[str, Any]) -> tuple[bool, bool, str]:
        """Success and the failure reasons from the plan. Time limit is truncation."""
        along = self._finite(data["along_to_stop_m"], "along_to_stop_m")
        cross = self._finite(data["cross_m"], "cross_m")
        speed = self._finite(data["groundspeed_mps"], "groundspeed_mps")
        height = self._finite(data["height_agl_m"], "height_agl_m")
        pitch = self._finite(data["pitch_rad"], "pitch_rad")
        roll = self._finite(data["roll_rad"], "roll_rad")
        phase = str(data["phase"])
        cfg = self.config

        if self.touchdown_sink_mps is not None and self.touchdown_sink_mps > cfg.FAIL_SINK_MPS:
            return True, False, "touchdown_sink"
        # "Still moving" uses the stop-speed threshold. A halt past the
        # target is stop_outside_tolerance, not overrun.
        if along < -cfg.OVERRUN_FAIL_M and speed >= cfg.STOP_SPEED_MPS:
            return True, False, "overrun"
        if abs(cross) > cfg.CROSS_FAIL_M:
            return True, False, "runway_excursion"
        on_ground = bool(data["ground_contact"]) or phase in ("ground", "taxi")
        # Nose below the flare/rollout floor. The old -3 deg check is gone.
        if on_ground and pitch < bounds_rad(phase)[0]:
            return True, False, "pitch_on_ground"
        if height < cfg.ROLL_HEIGHT_M and abs(roll) > _ROLL_LIMIT_RAD:
            return True, False, "roll_low"

        if speed < cfg.STOP_SPEED_MPS:
            self.slow_time_s += self._finite(data["dt_s"], "dt_s")
        else:
            self.slow_time_s = 0.0
        if self.slow_time_s >= cfg.STOP_HOLD_S:
            stopped_clean = (
                abs(along) <= cfg.SUCCESS_ALONG_M
                and abs(cross) <= cfg.SUCCESS_CROSS_M
                and self.touchdown_sink_mps is not None
                and self.touchdown_sink_mps <= cfg.SUCCESS_SINK_MPS
                and not self.bounced
            )
            if stopped_clean:
                return True, True, "stopped"
            return True, False, "stop_outside_tolerance"
        return False, False, "running"

    def process_transition(
        self,
        current: Mapping[str, Any],
        action: Any,
        nxt: Mapping[str, Any],
        command: Mapping[str, Any] | None = None,
    ) -> tuple[np.ndarray, dict[str, Any], float, bool, bool, dict[str, Any]]:
        """One transition. Maps the action only when ``command`` is omitted."""
        self.validate(current)
        self.validate(nxt)
        if command is None:
            mapped = self.map_action(action, current)
        else:
            mapped = dict(command)

        first_contact, bounce_now = self._update_contact(nxt)
        terms = self.reward_terms(current, nxt, mapped, first_contact=first_contact, bounce_now=bounce_now)
        reward = float(sum(terms.values()))
        terminated, success, reason = self.check_termination(nxt)
        if terminated:
            # Terminal -|e_stop|, once, on every termination. Truncation has none.
            along = self._finite(nxt["along_to_stop_m"], "along_to_stop_m")
            stop_term = -self.config.STOP_ERROR_WEIGHT * abs(along)
            terms["stop_error"] = stop_term
            reward += stop_term

        self.episode_steps += 1
        truncated = self.episode_steps >= self.config.MAX_EPISODE_STEPS and not terminated
        if truncated:
            reason = "time_limit"

        info = {
            "success": success,
            "termination_reason": reason,
            "episode_steps": self.episode_steps,
            "reward_terms": terms,
            "touchdown_sink_mps": self.touchdown_sink_mps,
            "bounced": self.bounced,
            "slow_time_s": self.slow_time_s,
            "pitch_limited": bool(mapped.get("pitch_limited", False)),
        }
        return (
            self.build_observation(nxt),
            mapped,
            reward,
            bool(terminated),
            bool(truncated),
            info,
        )


class GymnasiumTouchdownEnv:
    """Gymnasium adapter. Same rule as the air env: map each action once.

    This is not a ``gym.Env`` subclass on purpose when gymnasium's generic
    base is optional for the core tests. ``reset`` and ``step`` still return
    the Gymnasium tuples, and the spaces match the core.
    """

    metadata: ClassVar[dict[str, list[str]]] = {"render_modes": []}

    def __init__(self, backend: TouchdownBackend, config: TouchdownConfig | None = None) -> None:
        if backend is None:
            raise ValueError("A backend is required.")
        self.backend = backend
        self.core = TouchdownEnv(config=config)
        self.config = self.core.config
        # Local import keeps a missing gymnasium from breaking LandingEnv tests
        # that never import this class. The rl-unit job installs gymnasium.
        from gymnasium import spaces

        self.observation_space = spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(self.config.OBSERVATION_DIM,),
            dtype=np.float32,
        )
        self.action_space = spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(self.config.ACTION_DIM,),
            dtype=np.float32,
        )
        self._current: dict[str, Any] | None = None
        self._done = True

    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        self.core.reset()
        raw = self.backend.reset(seed=seed, options=options)
        if not isinstance(raw, Mapping):
            raise TypeError("backend.reset() must return a mapping")
        self._current = dict(raw)
        self._done = False
        return self.core.build_observation(self._current), {"termination_reason": "running", "success": False}

    def step(self, action: np.ndarray) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        if self._current is None or self._done:
            raise RuntimeError("Call reset() before step(), and reset again after an episode ends.")
        if not self.action_space.contains(np.asarray(action, dtype=np.float32)):
            raise ValueError("Action must be finite, shape (3,), and inside [-1, 1].")
        command = self.core.map_action(action, self._current)
        raw = self.backend.step(command)
        if not isinstance(raw, Mapping):
            raise TypeError("backend.step() must return a mapping")
        nxt = dict(raw)
        observation, returned, reward, terminated, truncated, info = self.core.process_transition(
            self._current,
            action,
            nxt,
            command=command,
        )
        self._current = nxt
        self._done = bool(terminated or truncated)
        info["command"] = dict(returned)
        return observation, float(reward), bool(terminated), bool(truncated), info

    def close(self) -> None:
        close_method = getattr(self.backend, "close", None)
        if callable(close_method):
            close_method()
