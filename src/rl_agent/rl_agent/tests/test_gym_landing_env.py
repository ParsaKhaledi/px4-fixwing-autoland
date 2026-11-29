"""Small contract test for GymnasiumLandingEnv.

Run from the project root:
    python src/rl_agent/test_gym_landing_env.py
"""

from __future__ import annotations

import numpy as np

from rl_agent.gym_landing_env import GymnasiumLandingEnv


class FakeBackend:
    """Deterministic interface stub; not an aircraft dynamics simulator."""

    def __init__(self) -> None:
        self.data = None
        self.closed = False

    @staticmethod
    def _sample(along: float) -> dict:
        return {
            "runway_along_m": along,
            "runway_cross_m": 20.0,
            "height_above_touchdown_m": 36.0,
            "distance_to_touchdown_m": max(along, 1.0),
            "roll_rad": 0.0,
            "pitch_rad": 0.0,
            "yaw_rad": np.pi / 2,
            "course_rad": np.pi / 2,
            "angular_velocity_frd_rps": [0.0, 0.0, 0.0],
            "groundspeed_mps": 15.0,
            "airspeed_eas_mps": 15.0,
            "airspeed_tas_mps": 16.0,
            "wind_ne_mps": [0.0, 0.0],
            "runway_heading_rad": np.pi / 2,
            "gate_along_m": 400.0,
            "gate_height_m": 35.0,
            "position_valid": True,
        }

    def reset(self, *, seed=None, options=None):
        self.data = self._sample(700.0)
        return dict(self.data)

    def step(self, command):
        # This only checks the backend contract. It does not model flight.
        self.data = self._sample(self.data["runway_along_m"] - 10.0)
        return dict(self.data)

    def close(self):
        self.closed = True


def main() -> None:
    backend = FakeBackend()
    env = GymnasiumLandingEnv(backend)

    observation, info = env.reset(seed=7)
    assert observation.shape == (18,)
    assert observation.dtype == np.float32
    assert env.observation_space.contains(observation)
    assert info["termination_reason"] == "running"

    action = np.zeros(4, dtype=np.float32)
    next_observation, reward, terminated, truncated, step_info = env.step(action)

    assert next_observation.shape == (18,)
    assert env.observation_space.contains(next_observation)
    assert isinstance(reward, float)
    assert isinstance(terminated, bool)
    assert isinstance(truncated, bool)
    assert "command" in step_info
    assert np.isfinite(step_info["command"]["course_rad"])
    assert np.isfinite(step_info["command"]["altitude_m"])
    assert np.isfinite(step_info["command"]["equivalent_airspeed_mps"])

    env.close()
    assert backend.closed

    print("Gymnasium adapter contract test: PASSED")
    print("Observation shape:", observation.shape)
    print("Action shape:", env.action_space.shape)
    print("Reward:", reward)
    print("Terminated:", terminated)
    print("Truncated:", truncated)


def test_gymnasium_adapter_contract() -> None:
    """Pytest collects this. The assertions stay in ``main()``."""
    main()


if __name__ == "__main__":
    main()
