"""
PPO agent for the fixed-wing RL landing project.

Architecture:
    PPO Agent -> GymnasiumLandingEnv -> abstract LandingBackend

This package contains no concrete simulator, ROS, PX4, network,
or hardware integration. A separate validated simulator backend
must be implemented before training.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.monitor import Monitor

try:
    from .config import RLConfig
except ImportError:
    from config import RLConfig

try:
    from .gym_landing_env import GymnasiumLandingEnv, LandingBackend
except ImportError:  # direct execution: python src/rl_agent/agent.py
    from gym_landing_env import GymnasiumLandingEnv, LandingBackend


# ============================================================
# PPO CONFIGURATION
# ============================================================


@dataclass
class PPOConfig:
    policy: str = "MlpPolicy"

    learning_rate: float = RLConfig.LEARNING_RATE

    n_steps: int = RLConfig.N_STEPS

    batch_size: int = RLConfig.BATCH_SIZE

    n_epochs: int = RLConfig.N_EPOCHS

    gamma: float = RLConfig.GAMMA

    gae_lambda: float = RLConfig.GAE_LAMBDA

    clip_range: float = RLConfig.CLIP_RANGE

    ent_coef: float = RLConfig.ENT_COEF

    vf_coef: float = RLConfig.VF_COEF

    max_grad_norm: float = 0.5

    total_timesteps: int = 100_000

    seed: int = 42

    verbose: int = 1

    device: str = "auto"

    model_dir: str = "models/ppo_landing"

    tensorboard_log: str = "logs/tensorboard"


# ============================================================
# PPO AGENT
# ============================================================


class LandingPPOAgent:
    def __init__(
        self,
        backend: LandingBackend,
        config: PPOConfig | None = None,
    ) -> None:
        if backend is None:
            raise ValueError(
                "A validated simulator backend must be provided. " "No built-in aircraft dynamics are included."
            )

        self.config = config or PPOConfig()

        self.backend = backend

        self.base_env = GymnasiumLandingEnv(backend=self.backend)

        # SB3 Monitor wrapper
        self.env = Monitor(self.base_env)

        self.model: PPO | None = None

        self.model_dir = Path(self.config.model_dir)

        self.model_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        Path(self.config.tensorboard_log).mkdir(
            parents=True,
            exist_ok=True,
        )

    # ========================================================
    # ENVIRONMENT VALIDATION
    # ========================================================

    def validate_environment(self) -> None:
        # Static checks only. Dynamic reset/step validation belongs in isolated
        # simulator tests, not in this constructor.
        env = self.base_env
        if env.observation_space.shape != (18,) or env.action_space.shape != (4,):
            raise RuntimeError("Unexpected RL observation/action dimensions")
        if not np.all(np.isfinite(env.observation_space.low)) or not np.all(np.isfinite(env.observation_space.high)):
            raise RuntimeError("Observation space bounds must be finite")
        if not np.all(np.isfinite(env.action_space.low)) or not np.all(np.isfinite(env.action_space.high)):
            raise RuntimeError("Action space bounds must be finite")

        print("\nStatic environment contract validation PASSED (no live reset/step was performed).")

        print(
            "Observation space:",
            self.base_env.observation_space,
        )

        print(
            "Action space:",
            self.base_env.action_space,
        )

    # ========================================================
    # BUILD PPO MODEL
    # ========================================================

    def build_model(self) -> PPO:
        print("\nBuilding PPO model...")

        self.model = PPO(
            policy=self.config.policy,
            env=self.env,
            learning_rate=self.config.learning_rate,
            n_steps=self.config.n_steps,
            batch_size=self.config.batch_size,
            n_epochs=self.config.n_epochs,
            gamma=self.config.gamma,
            gae_lambda=self.config.gae_lambda,
            clip_range=self.config.clip_range,
            ent_coef=self.config.ent_coef,
            vf_coef=self.config.vf_coef,
            max_grad_norm=self.config.max_grad_norm,
            seed=self.config.seed,
            verbose=self.config.verbose,
            device=self.config.device,
            tensorboard_log=self.config.tensorboard_log,
        )

        print("PPO model created successfully.")

        return self.model

    # ========================================================
    # TRAIN
    # ========================================================

    def train(
        self,
        total_timesteps: int | None = None,
        validate: bool = True,
    ) -> None:
        if validate:
            self.validate_environment()

        if self.model is None:
            self.build_model()

        timesteps = total_timesteps if total_timesteps is not None else self.config.total_timesteps

        print("\nStarting PPO training...")

        print("Total timesteps:", timesteps)

        self.model.learn(
            total_timesteps=timesteps,
            progress_bar=False,
        )

        print("\nTraining completed.")

    # ========================================================
    # SAVE MODEL
    # ========================================================

    def save(
        self,
        filename: str = "ppo_landing",
    ) -> Path:
        if self.model is None:
            raise RuntimeError("No PPO model exists. Build or train the model first.")

        save_path = self.model_dir / filename

        self.model.save(str(save_path))

        print("\nModel saved to:", save_path)

        return save_path

    # ========================================================
    # LOAD MODEL
    # ========================================================

    def load(
        self,
        model_path: str | Path,
        *,
        approvals: str | Path | None = None,
        allow_unapproved: bool = False,
    ) -> None:
        """Load SB3 weights. Pickle inside the zip requires approval by default.

        Looks for ``APPROVED.json`` next to the weight file unless ``approvals``
        points elsewhere. Pass ``allow_unapproved=True`` only for trusted local
        training save/load on the same machine that just wrote the zip.
        """
        try:
            from .weight_guard import ensure_weights_approved, resolve_approvals_path
        except ImportError:  # direct execution
            from weight_guard import ensure_weights_approved, resolve_approvals_path

        model_path = Path(model_path)

        if not model_path.exists() and not Path(str(model_path) + ".zip").exists():
            raise FileNotFoundError(f"PPO model not found: {model_path}")

        if not allow_unapproved:
            ensure_weights_approved(model_path, resolve_approvals_path(model_path, approvals))

        self.model = PPO.load(
            str(model_path),
            env=self.env,
            device=self.config.device,
        )

        print("\nPPO model loaded:", model_path)

    # ========================================================
    # PREDICT
    # ========================================================

    def predict(
        self,
        observation: np.ndarray,
        deterministic: bool = True,
    ) -> tuple[np.ndarray, Any]:
        if self.model is None:
            raise RuntimeError("PPO model is not initialized.")

        observation = np.asarray(
            observation,
            dtype=np.float32,
        )

        if observation.shape != self.base_env.observation_space.shape:
            raise ValueError(
                f"Invalid observation shape: {observation.shape}. " f"Expected: {self.base_env.observation_space.shape}"
            )

        action, state = self.model.predict(
            observation,
            deterministic=deterministic,
        )

        return action, state

    # ========================================================
    # CLOSE ENVIRONMENT
    # ========================================================

    def close(self) -> None:
        if self.env is not None:
            self.env.close()

        print("Environment closed.")


if __name__ == "__main__":
    print("RL PPO module loaded.")
    print("No simulator backend is bundled; training is intentionally not started.")
