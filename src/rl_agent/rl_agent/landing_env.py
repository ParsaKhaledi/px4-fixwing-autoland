"""Framework-independent landing guidance core.

No ROS, PX4, or simulator imports. The observation order is
``RLConfig.OBSERVATION_KEYS``. Without path endpoints, the nominal glide
path is the straight line through the touchdown origin and
``(gate_along_m, gate_height_m)``. When all four ``path_*`` fields are
present, the line through those two points is used instead.
"""

import math

import numpy as np

try:
    from .config import RLConfig
except ImportError:  # direct script execution
    from config import RLConfig

from mission_service.pitch_limits import (
    bounds_rad,
    canonical_phase,
    clamp_pitch_command,
    default_rate_rad_s,
    pitch_penalty_terms,
)


class LandingEnv:
    """
    Core logic for the RL landing-guidance environment.

    This class has no external communication or simulator dependency.

    Responsibilities:
        - Validate incoming observations
        - Build normalized observation vectors
        - Convert PPO actions into high-level guidance commands
        - Calculate rewards
        - Check success and failure conditions
        - Process one environment transition

    This class computes RL-side values only. It does not actuate or
    control an aircraft.
    """

    def __init__(self, config=None):
        self.config = config or RLConfig()
        # Previous pitch command after the step limit. None until the first one.
        self._last_pitch_rad: float | None = None

        self.previous_observation = None
        self.previous_action = None
        self.episode_steps = 0

    # =========================================================
    # Utility functions
    # =========================================================

    @staticmethod
    def wrap_angle(angle):
        """Wrap angle to [-pi, pi)."""
        return (float(angle) + math.pi) % (2.0 * math.pi) - math.pi

    @staticmethod
    def finite_float(value, name):
        """
        Convert a value to float.

        Unlike the previous safe_float implementation, this method
        does not silently replace invalid telemetry with zero.
        """
        try:
            result = float(value)
        except (TypeError, ValueError) as exc:
            # Chain the original error so a bad field is not reported as a
            # bug inside this converter.
            raise ValueError(f"{name} must be numeric") from exc

        if not math.isfinite(result):
            raise ValueError(f"{name} must be finite")

        return result

    @staticmethod
    def optional_vector(data, key, expected_length):
        """
        Read an optional vector.

        Missing or invalid wind estimates are represented as zeros.
        Wind is an optional observation, unlike core flight telemetry.
        """
        value = data.get(key)

        if value is None:
            return np.zeros(expected_length, dtype=np.float32)

        try:
            vector = np.asarray(value, dtype=np.float32)
        except (TypeError, ValueError):
            return np.zeros(expected_length, dtype=np.float32)

        if vector.shape != (expected_length,):
            raise ValueError(f"{key} must contain {expected_length} values")

        if not np.all(np.isfinite(vector)):
            return np.zeros(expected_length, dtype=np.float32)

        return vector

    def validate_observation_data(self, data):
        """Validate the telemetry required by the environment."""

        required = (
            "runway_along_m",
            "runway_cross_m",
            "height_above_touchdown_m",
            "distance_to_touchdown_m",
            "roll_rad",
            "pitch_rad",
            "yaw_rad",
            "course_rad",
            "angular_velocity_frd_rps",
            "groundspeed_mps",
            "airspeed_eas_mps",
            "runway_heading_rad",
            "gate_along_m",
            "gate_height_m",
            "position_valid",
        )

        missing = [key for key in required if key not in data]

        if missing:
            raise ValueError(f"Missing observation fields: {missing}")

        if not bool(data["position_valid"]):
            raise ValueError("Position is not valid")

        for key in (
            "runway_along_m",
            "runway_cross_m",
            "height_above_touchdown_m",
            "distance_to_touchdown_m",
            "roll_rad",
            "pitch_rad",
            "yaw_rad",
            "course_rad",
            "groundspeed_mps",
            "runway_heading_rad",
            "gate_along_m",
            "gate_height_m",
        ):
            self.finite_float(data[key], key)

        eas = self.finite_float(
            data["airspeed_eas_mps"],
            "airspeed_eas_mps",
        )

        if eas <= 0:
            raise ValueError("EAS must be positive and valid")

        rates = np.asarray(
            data["angular_velocity_frd_rps"],
            dtype=np.float64,
        )

        if rates.shape != (3,):
            raise ValueError("angular_velocity_frd_rps must have 3 values")

        if not np.all(np.isfinite(rates)):
            raise ValueError("Angular velocity contains invalid values")

        if self.finite_float(data["gate_along_m"], "gate_along_m") <= 0:
            raise ValueError("gate_along_m must be positive")

        if self.finite_float(data["gate_height_m"], "gate_height_m") < 0:
            raise ValueError("gate_height_m cannot be negative")

    # Optional C2 endpoints. All four or none. They are not required fields.
    _PATH_FIELDS = (
        "path_start_along_m",
        "path_start_height_m",
        "path_end_along_m",
        "path_end_height_m",
    )

    # =========================================================
    # Glide path
    # =========================================================

    def reference_path(self, data):
        """Return ``(start_along, start_height, end_along, end_height)`` or None.

        None keeps the original line through the touchdown origin. A partial
        set of ``path_*`` fields is an error, not a silent fallback.
        """

        present = [key for key in self._PATH_FIELDS if key in data and data[key] is not None]
        if not present:
            return None
        if len(present) != len(self._PATH_FIELDS):
            raise ValueError(
                "A reference path needs path_start_along_m, path_start_height_m, "
                "path_end_along_m and path_end_height_m together"
            )
        start_along = self.finite_float(data["path_start_along_m"], "path_start_along_m")
        start_height = self.finite_float(data["path_start_height_m"], "path_start_height_m")
        end_along = self.finite_float(data["path_end_along_m"], "path_end_along_m")
        end_height = self.finite_float(data["path_end_height_m"], "path_end_height_m")
        if start_along == end_along:
            raise ValueError("path_start_along_m and path_end_along_m must differ")
        return (start_along, start_height, end_along, end_height)

    def get_nominal_glide_height(self, runway_along_m, gate_along_m, gate_height_m, path=None):
        """
        Nominal height on the reference path.

        With ``path`` set, the line passes through the two endpoints and is
        not forced through the touchdown origin. That height is not clipped:
        a final segment may legally end below ``MIN_ALTITUDE_M``.

        Without ``path``, the line passes through the origin and
        ``(gate_along, gate_height)``, then is clipped to the configured
        altitude limits. That is the original behaviour.
        """

        if path is not None:
            start_along, start_height, end_along, end_height = path
            span = end_along - start_along
            if span == 0.0:
                raise ValueError("path endpoints must differ in along-track")
            return float(start_height + (runway_along_m - start_along) / span * (end_height - start_height))

        if gate_along_m <= 0:
            raise ValueError("gate_along_m must be positive")

        nominal_height = (gate_height_m / gate_along_m) * runway_along_m

        return float(
            np.clip(
                nominal_height,
                self.config.MIN_ALTITUDE_M,
                self.config.MAX_ALTITUDE_M,
            )
        )

    def get_height_error(self, data):
        """Actual height minus nominal glide-path height."""

        along = self.finite_float(
            data["runway_along_m"],
            "runway_along_m",
        )

        gate_along = self.finite_float(
            data["gate_along_m"],
            "gate_along_m",
        )

        gate_height = self.finite_float(
            data["gate_height_m"],
            "gate_height_m",
        )

        actual_height = self.finite_float(
            data["height_above_touchdown_m"],
            "height_above_touchdown_m",
        )

        nominal_height = self.get_nominal_glide_height(
            along,
            gate_along,
            gate_height,
            self.reference_path(data),
        )

        return actual_height - nominal_height

    # =========================================================
    # Observation
    # =========================================================

    def build_observation(self, data):
        """
        Build a normalized observation vector.

        The last three channels are the phase pitch box and the step limit,
        so the policy can see the constraint it is being trained to respect.

        All angles are expected in radians.
        Angular velocity is expected in rad/s.
        Wind vector order is [north, east].
        """

        self.validate_observation_data(data)

        along = self.finite_float(
            data["runway_along_m"],
            "runway_along_m",
        )

        cross = self.finite_float(
            data["runway_cross_m"],
            "runway_cross_m",
        )

        distance = self.finite_float(
            data["distance_to_touchdown_m"],
            "distance_to_touchdown_m",
        )

        roll = self.finite_float(data["roll_rad"], "roll_rad")
        pitch = self.finite_float(data["pitch_rad"], "pitch_rad")
        yaw = self.finite_float(data["yaw_rad"], "yaw_rad")
        course = self.finite_float(data["course_rad"], "course_rad")

        runway_heading = self.finite_float(
            data["runway_heading_rad"],
            "runway_heading_rad",
        )

        groundspeed = self.finite_float(
            data["groundspeed_mps"],
            "groundspeed_mps",
        )

        eas = self.finite_float(
            data["airspeed_eas_mps"],
            "airspeed_eas_mps",
        )

        height_error = self.get_height_error(data)

        yaw_error = self.wrap_angle(yaw - runway_heading)
        course_error = self.wrap_angle(course - runway_heading)

        rates = np.asarray(
            data["angular_velocity_frd_rps"],
            dtype=np.float32,
        )

        roll_rate = float(rates[0])
        pitch_rate = float(rates[1])
        yaw_rate = float(rates[2])

        wind = self.optional_vector(
            data,
            "wind_ne_mps",
            2,
        )

        phase = canonical_phase(data.get("phase"))
        pitch_lo, pitch_hi = bounds_rad(phase)
        rate_limit = default_rate_rad_s()

        raw_observation = np.array(
            [
                along,
                cross,
                height_error,
                distance,
                roll,
                pitch,
                yaw_error,
                course_error,
                roll_rate,
                pitch_rate,
                yaw_rate,
                groundspeed,
                eas,
                float(wind[0]),
                float(wind[1]),
                pitch_lo,
                pitch_hi,
                rate_limit,
            ],
            dtype=np.float32,
        )

        scales = np.asarray(
            self.config.OBSERVATION_SCALES,
            dtype=np.float32,
        )

        observation = raw_observation / scales
        observation = np.clip(observation, -1.0, 1.0)

        if observation.shape != (self.config.OBSERVATION_DIM,):
            raise RuntimeError("Unexpected observation shape")

        if not np.all(np.isfinite(observation)):
            raise ValueError("Observation contains NaN or infinity")

        return observation.astype(np.float32)

    # =========================================================
    # Action mapping
    # =========================================================

    def map_action(self, action, current_data):
        """
        Convert PPO actions to high-level guidance commands.

        Action:
            action[0]: course correction
            action[1]: altitude correction around glide path
            action[2]: target equivalent airspeed
            action[3]: pitch, mapped into the phase box and then rate-limited

        Command fields not used by this policy are NaN.
        """

        action = np.asarray(action, dtype=np.float32)

        if action.shape != (self.config.ACTION_DIM,):
            raise ValueError(f"Expected action shape " f"({self.config.ACTION_DIM},), got {action.shape}")

        if not np.all(np.isfinite(action)):
            raise ValueError("Action contains NaN or infinity")

        action = np.clip(
            action,
            self.config.ACTION_LOW,
            self.config.ACTION_HIGH,
        )

        runway_heading = self.finite_float(
            current_data["runway_heading_rad"],
            "runway_heading_rad",
        )

        # Action 0: course correction
        course_offset = float(action[0]) * self.config.MAX_COURSE_OFFSET_RAD

        desired_course = self.wrap_angle(runway_heading + course_offset)

        # Action 1: bounded correction around nominal glide path
        along = self.finite_float(
            current_data["runway_along_m"],
            "runway_along_m",
        )

        gate_along = self.finite_float(
            current_data["gate_along_m"],
            "gate_along_m",
        )

        gate_height = self.finite_float(
            current_data["gate_height_m"],
            "gate_height_m",
        )

        path = self.reference_path(current_data)
        nominal_height = self.get_nominal_glide_height(
            along,
            gate_along,
            gate_height,
            path,
        )

        altitude_offset = float(action[1]) * self.config.MAX_ALTITUDE_OFFSET_M

        # The origin-line command stays inside the configured altitude box.
        # An explicit path may extend that box down to its own endpoints so
        # a segment that ends at flare height can still be commanded.
        alt_low = self.config.MIN_ALTITUDE_M
        alt_high = self.config.MAX_ALTITUDE_M
        if path is not None:
            alt_low = min(alt_low, path[1], path[3])
            alt_high = max(alt_high, path[1], path[3])

        desired_altitude = np.clip(
            nominal_height + altitude_offset,
            alt_low,
            alt_high,
        )

        # Action 2: equivalent airspeed
        desired_airspeed = self.config.MIN_AIRSPEED_MPS + (float(action[2]) + 1.0) / 2.0 * (
            self.config.MAX_AIRSPEED_MPS - self.config.MIN_AIRSPEED_MPS
        )

        # Pitch action in [-1, 1] fills the phase box. The step limit then
        # runs the same way rl_gate does, from the previous command (or 0).
        phase = canonical_phase(current_data.get("phase"))
        pitch_lo, pitch_hi = bounds_rad(phase)
        pitch_unit = (float(action[3]) + 1.0) / 2.0
        requested_pitch = pitch_lo + pitch_unit * (pitch_hi - pitch_lo)
        dt_s = current_data.get("dt_s", self.config.PITCH_STEP_DT_S)
        try:
            dt_value = float(dt_s)
        except (TypeError, ValueError):
            dt_value = self.config.PITCH_STEP_DT_S
        previous = 0.0 if self._last_pitch_rad is None else self._last_pitch_rad
        commanded_pitch, limited = clamp_pitch_command(
            requested_pitch,
            phase=phase,
            previous_rad=self._last_pitch_rad,
            dt_s=dt_value,
            enabled=True,
        )
        self._last_pitch_rad = commanded_pitch

        return {
            "course_rad": float(desired_course),
            "airspeed_direction_rad": math.nan,
            "lateral_accel_mps2": math.nan,
            "altitude_m": float(desired_altitude),
            "height_rate_mps": math.nan,
            "equivalent_airspeed_mps": float(desired_airspeed),
            "pitch_rad": float(commanded_pitch),
            "pitch_requested_rad": float(requested_pitch),
            "pitch_previous_rad": float(previous),
            "pitch_limited": bool(limited),
            "pitch_phase": phase,
        }

    # =========================================================
    # Reward
    # =========================================================

    def calculate_reward(self, current_data, next_data, command):
        """
        Calculate the reward for one transition.

        The reward encourages:
            - Progress toward the approach gate
            - Low cross-track error
            - Following the nominal glide path
            - Course alignment with runway
            - Tracking the commanded EAS
        """

        previous_along = self.finite_float(
            current_data["runway_along_m"],
            "current runway_along_m",
        )

        next_along = self.finite_float(
            next_data["runway_along_m"],
            "next runway_along_m",
        )

        progress = previous_along - next_along

        progress = float(
            np.clip(
                progress,
                -self.config.MAX_PROGRESS_PER_STEP_M,
                self.config.MAX_PROGRESS_PER_STEP_M,
            )
        )

        cross_error = abs(
            self.finite_float(
                next_data["runway_cross_m"],
                "runway_cross_m",
            )
        )

        height_error = abs(self.get_height_error(next_data))

        course_error = abs(
            self.wrap_angle(
                self.finite_float(
                    next_data["course_rad"],
                    "course_rad",
                )
                - self.finite_float(
                    next_data["runway_heading_rad"],
                    "runway_heading_rad",
                )
            )
        )

        actual_eas = self.finite_float(
            next_data["airspeed_eas_mps"],
            "airspeed_eas_mps",
        )

        target_eas = self.finite_float(
            command["equivalent_airspeed_mps"],
            "command equivalent_airspeed_mps",
        )

        speed_error = abs(actual_eas - target_eas)

        # Keep reward coefficients in RLConfig as the single source of truth.
        # Terminal rewards are applied exactly once in process_transition().
        cfg = self.config
        reward = (
            cfg.PROGRESS_WEIGHT * progress
            - cfg.CROSS_TRACK_WEIGHT * cross_error
            - cfg.HEIGHT_ERROR_WEIGHT * height_error
            - cfg.COURSE_ERROR_WEIGHT * course_error
            - cfg.AIRSPEED_ERROR_WEIGHT * speed_error
        )
        # Pitch terms train the policy. The gate clamp is not this signal.
        if "pitch_rad" in command and "pitch_requested_rad" in command:
            phase = str(command.get("pitch_phase", next_data.get("phase", "GLOBAL")))
            lo, hi = bounds_rad(phase)
            measured = self.finite_float(next_data["pitch_rad"], "pitch_rad")
            terms = pitch_penalty_terms(
                measured_rad=measured,
                commanded_rad=float(command["pitch_rad"]),
                requested_rad=float(command["pitch_requested_rad"]),
                previous_rad=float(command.get("pitch_previous_rad", 0.0)),
                lo_rad=lo,
                hi_rad=hi,
                margin_rad=cfg.PITCH_MARGIN_RAD,
            )
            reward -= cfg.PITCH_MARGIN_WEIGHT * terms["margin"]
            reward -= cfg.PITCH_SATURATION_WEIGHT * terms["saturation"]
            reward -= cfg.PITCH_OVERSHOOT_WEIGHT * terms["overshoot"]
            reward -= cfg.PITCH_STEP_WEIGHT * terms["step"]
        return float(reward)

    # =========================================================
    # Termination
    # =========================================================

    def check_termination(self, data):
        """
        Check episode termination.

        Success means reaching the configured approach gate within
        the configured tolerances. It does not mean a complete landing.
        """

        if not bool(data.get("position_valid", False)):
            return True, False, "invalid_position"

        try:
            along = self.finite_float(
                data["runway_along_m"],
                "runway_along_m",
            )

            cross = self.finite_float(
                data["runway_cross_m"],
                "runway_cross_m",
            )

            distance = self.finite_float(
                data["distance_to_touchdown_m"],
                "distance_to_touchdown_m",
            )

            course = self.finite_float(
                data["course_rad"],
                "course_rad",
            )

            runway_heading = self.finite_float(
                data["runway_heading_rad"],
                "runway_heading_rad",
            )

            eas = self.finite_float(
                data["airspeed_eas_mps"],
                "airspeed_eas_mps",
            )

            height_error = self.get_height_error(data)

            gate_along = self.finite_float(
                data["gate_along_m"],
                "gate_along_m",
            )

        except (KeyError, ValueError):
            return True, False, "invalid_telemetry"

        if distance < 0:
            return True, False, "invalid_distance"

        if distance > self.config.GEOFENCE_RADIUS_M:
            return True, False, "geofence_violation"

        course_error = abs(self.wrap_angle(course - runway_heading))
        cfg = self.config
        in_corridor = (
            abs(cross) <= cfg.GATE_CROSS_TOLERANCE_M
            and abs(height_error) <= cfg.GATE_HEIGHT_TOLERANCE_M
            and course_error <= cfg.GATE_COURSE_TOLERANCE_RAD
            and cfg.MIN_VALID_EAS_MPS <= eas <= cfg.MAX_VALID_EAS_MPS
        )

        # C5. The air episode can end at the path end instead of the gate.
        # touchdown_point_passed stays a failure for this air policy.
        if cfg.TERMINAL_MODE == "path_end":
            path = self.reference_path(data)
            end_along = gate_along if path is None else path[2]
            if along < 0:
                return True, False, "touchdown_point_passed"
            if along < (end_along - cfg.GATE_ALONG_TOLERANCE_M):
                return True, False, "path_end_missed"
            if abs(along - end_along) <= cfg.GATE_ALONG_TOLERANCE_M and in_corridor:
                return True, True, "path_end_reached"
            return False, False, "running"

        # Original order: a gate miss is reported before touchdown_point_passed.
        if along < (gate_along - cfg.GATE_ALONG_TOLERANCE_M):
            return True, False, "approach_gate_missed"

        if along < 0:
            return True, False, "touchdown_point_passed"

        if abs(along - gate_along) <= cfg.GATE_ALONG_TOLERANCE_M and in_corridor:
            return True, True, "approach_gate_reached"

        return False, False, "running"

    # =========================================================
    # Reset
    # =========================================================

    def reset(self):
        """
        Reset internal environment bookkeeping only.
        Simulator reset will be handled by the integration layer.
        """

        self.previous_observation = None
        self.previous_action = None
        self.episode_steps = 0
        # A new episode starts the step limit from level pitch, not the last landing.
        self._last_pitch_rad = None

    # =========================================================
    # Transition
    # =========================================================

    def process_transition(
        self,
        current_data,
        action,
        next_data,
        command=None,
    ):
        """
        Process one transition.

        Pass ``command`` when the caller already mapped the action (the
        Gymnasium adapter does this before it asks the backend to step).
        Omitting it maps the action once here. The same action is never
        mapped twice in one call.

        Returns:
            observation,
            command,
            reward,
            terminated,
            truncated,
            info
        """

        self.validate_observation_data(current_data)
        self.validate_observation_data(next_data)

        if command is None:
            command = self.map_action(
                action,
                current_data,
            )
        else:
            command = dict(command)

        observation = self.build_observation(next_data)

        reward = self.calculate_reward(
            current_data,
            next_data,
            command,
        )

        terminated, success, reason = self.check_termination(next_data)

        # Terminal reward is applied once when the episode ends.
        if terminated:
            if success:
                reward += self.config.SUCCESS_REWARD
            else:
                reward -= self.config.FAILURE_PENALTY

        self.episode_steps += 1

        truncated = self.episode_steps >= self.config.MAX_EPISODE_STEPS and not terminated

        if truncated:
            reason = "max_episode_steps"

        self.previous_observation = observation.copy()
        self.previous_action = np.asarray(
            action,
            dtype=np.float32,
        ).copy()

        info = {
            "success": success,
            "termination_reason": reason,
            "episode_steps": self.episode_steps,
            "progress_m": (float(current_data["runway_along_m"]) - float(next_data["runway_along_m"])),
            "height_error_m": self.get_height_error(next_data),
            "cross_track_error_m": float(next_data["runway_cross_m"]),
            "pitch_limited": bool(command.get("pitch_limited", False)),
        }

        return (
            observation,
            command,
            float(reward),
            bool(terminated),
            bool(truncated),
            info,
        )
