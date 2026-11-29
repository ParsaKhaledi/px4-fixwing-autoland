"""
Gymnasium adapter for the simulator-independent LandingEnv core.

Place this file beside config.py and landing_env.py:
    src/rl_agent/gym_landing_env.py

The core LandingEnv remains responsible for observations, action mapping,
reward calculation and termination. This adapter only supplies the standard
Gymnasium reset/step API and delegates aircraft dynamics to a backend.

A backend is deliberately required. This package includes only the protocol,
not a simulator, ROS, PX4, network, or hardware implementation.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar, Protocol

import gymnasium as gym
import numpy as np
from gymnasium import spaces

try:
    from .landing_env import LandingEnv
except ImportError:  # direct execution from src/rl_agent
    from landing_env import LandingEnv


ObservationData = Mapping[str, Any]
CommandData = Mapping[str, float]


class LandingBackend(Protocol):
    """Minimal interface expected from a simulator/backend.

    reset() must return one raw telemetry dictionary in the format expected
    by LandingEnv.build_observation().

    step(command) must apply one high-level guidance command and return the
    next raw telemetry dictionary. It must not perform RL reward calculation.
    """

    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> dict[str, Any]: ...

    def step(self, command: CommandData) -> dict[str, Any]: ...

    def close(self) -> None: ...


class GymnasiumLandingEnv(gym.Env[np.ndarray, np.ndarray]):
    """Gymnasium-compatible wrapper around the existing LandingEnv core.

    Action space:
        Box(-1, 1, shape=(3,), float32)
        [course correction, altitude setpoint, desired EAS, pitch]

        Pitch is mapped into the phase box (-15 to +30 deg global, -15 to
        +15 deg on FINAL, +2.5 to +15 deg on flare and the ground phases)
        and then rate-limited. The box here stays [-1, 1].

    Observation space:
        Box(-1, 1, shape=(18,), float32)
        Fifteen guidance features plus the phase pitch limits and the rate.

    Episode success:
        Reaching the configured approach gate. It does NOT mean touchdown.
        This success condition does not represent a validated complete landing.
    """

    # Gymnasium reads this dict. ClassVar marks it as shared, not per-episode state.
    metadata: ClassVar[dict[str, list[str]]] = {"render_modes": []}

    def __init__(self, backend: LandingBackend, config: Any | None = None):
        """``config`` is an ``RLConfig``. None keeps the default config."""

        super().__init__()

        if backend is None:
            raise ValueError("A backend is required. Do not train PPO without a validated simulation backend.")

        self.backend = backend
        # C1: the wrapper forwards the config instead of always building a new one.
        self.core = LandingEnv(config=config)
        self.config = self.core.config

        obs_dim = int(self.config.OBSERVATION_DIM)
        action_dim = int(self.config.ACTION_DIM)

        if obs_dim != 18:
            raise ValueError(f"This environment expects 18 observation features, got {obs_dim}")
        if action_dim != 4:
            raise ValueError(f"This environment expects 4 action values, got {action_dim}")

        self.observation_space = spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(obs_dim,),
            dtype=np.float32,
        )
        self.action_space = spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(action_dim,),
            dtype=np.float32,
        )

        self._current_data: dict[str, Any] | None = None
        self._episode_done = True

    @staticmethod
    def _validate_data(data: Any, source: str) -> dict[str, Any]:
        if not isinstance(data, Mapping):
            raise TypeError(f"{source} must return a mapping/dict of telemetry fields")
        return dict(data)

    def _get_observation(self, data: dict[str, Any]) -> np.ndarray:
        observation = self.core.build_observation(data)
        observation = np.asarray(observation, dtype=np.float32)

        if observation.shape != self.observation_space.shape:
            raise ValueError(
                f"Invalid observation shape {observation.shape}; " f"expected {self.observation_space.shape}"
            )
        if not np.all(np.isfinite(observation)):
            raise ValueError("Observation contains NaN or infinity")
        if not self.observation_space.contains(observation):
            raise ValueError("Observation is outside the declared observation_space")

        return observation

    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        """Reset the core and backend; return (observation, info)."""

        super().reset(seed=seed)
        self.core.reset()

        raw_data = self.backend.reset(seed=seed, options=options)
        self._current_data = self._validate_data(
            raw_data,
            "backend.reset()",
        )

        observation = self._get_observation(self._current_data)
        self._episode_done = False

        info = {
            "episode_steps": 0,
            "success": False,
            "termination_reason": "running",
        }
        return observation, info

    def step(
        self,
        action: np.ndarray,
    ) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        """Apply one action and return the Gymnasium five-value tuple."""

        if self._current_data is None or self._episode_done:
            raise RuntimeError("Call reset() before step(), and reset again after an episode ends.")

        action_array = np.asarray(action, dtype=np.float32)

        if not self.action_space.contains(action_array):
            raise ValueError(f"Action must be finite, have shape {self.action_space.shape}, " "and lie within [-1, 1].")

        # Convert PPO action into the project's high-level guidance command.
        command = self.core.map_action(
            action_array,
            self._current_data,
        )

        # Backend applies the command and returns the next telemetry sample.
        next_data = self._validate_data(
            self.backend.step(command),
            "backend.step()",
        )

        # Reward and termination stay in the core. Pass the command already
        # mapped above so this step does not map the action a second time.
        (
            observation,
            _core_command,
            reward,
            terminated,
            truncated,
            core_info,
        ) = self.core.process_transition(
            self._current_data,
            action_array,
            next_data,
            command=command,
        )

        observation = np.asarray(observation, dtype=np.float32)
        if not self.observation_space.contains(observation):
            raise ValueError("Core returned an observation outside observation_space")

        self._current_data = next_data
        self._episode_done = bool(terminated or truncated)

        info = dict(core_info)
        info["command"] = dict(command)

        return (
            observation,
            float(reward),
            bool(terminated),
            bool(truncated),
            info,
        )

    def close(self) -> None:
        """Close the backend if it exposes close()."""

        close_method = getattr(self.backend, "close", None)
        if callable(close_method):
            close_method()
