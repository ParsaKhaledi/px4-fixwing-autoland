"""Reward weights, observation scales, and PPO hyperparameters.

The numbers are the ones from the extracted archive. A later commit may
add fields. It must not silently retune these weights.
"""

import math
from dataclasses import dataclass

# Plain floats, equal to math.radians(30) and math.radians(20). Dataclass
# defaults cannot call math.radians (ruff RUF009); the angles are unchanged.
_COURSE_OFFSET_30_DEG = math.radians(30.0)
_COURSE_TOLERANCE_20_DEG = math.radians(20.0)
# Two degrees. Reward starts once measured pitch is this close to a box edge.
_PITCH_MARGIN_2_DEG = math.radians(2.0)


@dataclass(frozen=True)
class RLConfig:
    # Observation
    # 15 guidance features plus the phase pitch box and the step limit.
    OBSERVATION_DIM: int = 18

    OBSERVATION_KEYS: tuple = (
        "runway_along_m",
        "runway_cross_m",
        "height_error_m",
        "distance_to_touchdown_m",
        "roll_rad",
        "pitch_rad",
        "yaw_error_rad",
        "course_error_rad",
        "roll_rate_rps",
        "pitch_rate_rps",
        "yaw_rate_rps",
        "groundspeed_mps",
        "airspeed_eas_mps",
        "wind_north_mps",
        "wind_east_mps",
        "pitch_limit_min_rad",
        "pitch_limit_max_rad",
        "pitch_rate_limit_rps",
    )

    OBSERVATION_SCALES: tuple = (
        1000.0,  # runway_along_m
        200.0,  # runway_cross_m
        200.0,  # height_error_m
        2000.0,  # distance_to_touchdown_m
        math.pi,  # roll_rad
        math.pi / 2,  # pitch_rad
        math.pi,  # yaw_error_rad
        math.pi,  # course_error_rad
        1.0,  # roll_rate_rps
        1.0,  # pitch_rate_rps
        1.0,  # yaw_rate_rps
        30.0,  # groundspeed_mps
        30.0,  # airspeed_eas_mps
        20.0,  # wind_north_mps
        20.0,  # wind_east_mps
        math.pi / 2,  # pitch_limit_min_rad
        math.pi / 2,  # pitch_limit_max_rad
        1.0,  # pitch_rate_limit_rps
    )

    # Action. The fourth channel is pitch, mapped into the phase box.
    ACTION_DIM: int = 4
    ACTION_LOW: float = -1.0
    ACTION_HIGH: float = 1.0

    # Action 0: course correction
    MAX_COURSE_OFFSET_RAD: float = _COURSE_OFFSET_30_DEG

    # Action 1: altitude correction around nominal glide path
    MAX_ALTITUDE_OFFSET_M: float = 15.0

    # Action 2: equivalent airspeed
    MIN_AIRSPEED_MPS: float = 12.0
    MAX_AIRSPEED_MPS: float = 20.0

    # Seconds assumed between pitch commands when the telemetry has no dt_s.
    # 20 Hz matches the observation rate the mission publishes.
    PITCH_STEP_DT_S: float = 0.05

    # Altitude command limits from mission configuration
    MIN_ALTITUDE_M: float = 15.0
    MAX_ALTITUDE_M: float = 200.0

    # Handover gate tolerances
    GATE_ALONG_TOLERANCE_M: float = 80.0
    GATE_CROSS_TOLERANCE_M: float = 25.0
    GATE_HEIGHT_TOLERANCE_M: float = 12.0
    GATE_COURSE_TOLERANCE_RAD: float = _COURSE_TOLERANCE_20_DEG

    # EAS validity range
    MIN_VALID_EAS_MPS: float = 12.0
    MAX_VALID_EAS_MPS: float = 20.0

    # Safety
    GEOFENCE_RADIUS_M: float = 2000.0
    MAX_EPISODE_STEPS: int = 2000

    # Reward weights
    PROGRESS_WEIGHT: float = 0.1
    CROSS_TRACK_WEIGHT: float = 0.01
    HEIGHT_ERROR_WEIGHT: float = 0.02
    COURSE_ERROR_WEIGHT: float = 2.0
    AIRSPEED_ERROR_WEIGHT: float = 0.1

    # Pitch shaping. These do not replace the weights above.
    # The policy is paid to stay off the edges, off a saturated command,
    # inside the measured box, and off large steps.
    PITCH_MARGIN_RAD: float = _PITCH_MARGIN_2_DEG
    PITCH_MARGIN_WEIGHT: float = 1.0
    PITCH_SATURATION_WEIGHT: float = 2.0
    PITCH_OVERSHOOT_WEIGHT: float = 4.0
    PITCH_STEP_WEIGHT: float = 3.0

    MAX_PROGRESS_PER_STEP_M: float = 20.0

    # Terminal rewards
    SUCCESS_REWARD: float = 100.0
    FAILURE_PENALTY: float = 100.0

    # Air-policy episode end. "approach_gate" is the archive behaviour.
    # "path_end" succeeds at the reference-path end (LEG / FINAL) and still
    # treats passing the touchdown point as touchdown_point_passed.
    TERMINAL_MODE: str = "approach_gate"

    # PPO hyperparameters
    LEARNING_RATE: float = 3e-4
    N_STEPS: int = 2048
    BATCH_SIZE: int = 64
    N_EPOCHS: int = 10
    GAMMA: float = 0.99
    GAE_LAMBDA: float = 0.95
    CLIP_RANGE: float = 0.2
    ENT_COEF: float = 0.0
    VF_COEF: float = 0.5

    def __post_init__(self):
        if len(self.OBSERVATION_KEYS) != self.OBSERVATION_DIM:
            raise ValueError("OBSERVATION_KEYS length must match OBSERVATION_DIM")

        if len(self.OBSERVATION_SCALES) != self.OBSERVATION_DIM:
            raise ValueError("OBSERVATION_SCALES length must match OBSERVATION_DIM")

        if any(scale <= 0 for scale in self.OBSERVATION_SCALES):
            raise ValueError("All observation scales must be positive")

        if self.ACTION_DIM != 4:
            raise ValueError("This environment currently requires 4 actions")

        if self.MIN_ALTITUDE_M >= self.MAX_ALTITUDE_M:
            raise ValueError("Invalid altitude limits")

        if self.MIN_AIRSPEED_MPS >= self.MAX_AIRSPEED_MPS:
            raise ValueError("Invalid airspeed limits")

        if self.TERMINAL_MODE not in ("approach_gate", "path_end"):
            raise ValueError("TERMINAL_MODE must be approach_gate or path_end")
