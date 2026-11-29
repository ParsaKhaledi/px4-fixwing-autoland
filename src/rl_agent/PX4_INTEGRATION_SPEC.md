# PX4 SITL Integration Specification
## RL Landing Agent Package

**Document purpose:** Define the existing RL package contract and the requirements for implementing a separate PX4 SITL/Gazebo integration backend.

**Scope and safety boundary:** This specification is for software integration and testing in **PX4 SITL + Gazebo simulation only**. It is not an aircraft operating procedure, a flight-control design approval, or authorization to connect the learned policy to a real aircraft. Do not use this package to command real aircraft or hardware. Validate all behavior in simulation and retain the simulator's independent safety mechanisms.

---

## 1. Executive summary

This repository contains a simulator-independent reinforcement-learning core for a fixed-wing landing/approach research task.

The current software layers are:

```text
Stable-Baselines3 PPO
        |
        v
LandingPPOAgent                 rl_agent/agent.py
        |
        v
GymnasiumLandingEnv             rl_agent/gym_landing_env.py
        |
        +---- LandingEnv core   rl_agent/landing_env.py
        |
        v
LandingBackend protocol        rl_agent/gym_landing_env.py
        |
        v
[NOT IMPLEMENTED]
PX4 SITL backend / simulator adapter
        |
        v
PX4 SITL + Gazebo (simulation only)
```

The package deliberately does not contain ROS 2, MAVLink, PX4, Gazebo, socket, or hardware integration code. The integration task is to implement the missing backend without embedding transport-specific code in the PPO agent or RL core.

## 2. Existing files and responsibilities

| File | Existing responsibility |
|---|---|
| `rl_agent/agent.py` | Stable-Baselines3 PPO wrapper: model creation, training, saving, loading, prediction, and environment closing |
| `rl_agent/config.py` | Observation/action dimensions and scales, command bounds, reward weights, termination tolerances, and PPO defaults |
| `rl_agent/landing_env.py` | Simulator-independent RL core: telemetry validation, observation construction, action-to-guidance-command mapping, reward, termination, and transition bookkeeping |
| `rl_agent/gym_landing_env.py` | Gymnasium adapter and `LandingBackend` protocol; owns the standard Gymnasium `reset()` / `step()` interface |
| `rl_agent/tests/test_landing_env.py` | Unit tests for configuration, observation, action mapping, reward, termination, and transitions |
| `rl_agent/tests/test_gym_landing_env.py` | Gymnasium adapter contract test using a deterministic fake backend (not a flight simulator) |
| `requirements.txt` | Python dependencies for the current RL package |

There is currently **no** `train.py`, `evaluate.py`, concrete PX4 backend, simulator dynamics model, or PX4 launch/configuration implementation in this archive. `LandingPPOAgent.train()` exists, but it requires a concrete backend supplied by the caller.

## 3. Backend interface: required software contract

The `LandingBackend` protocol is declared in `rl_agent/gym_landing_env.py`.

Conceptually, a concrete backend must provide:

```python
class LandingBackend(Protocol):
    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ...

    def step(self, command: Mapping[str, float]) -> dict[str, Any]:
        ...

    def close(self) -> None:
        ...
```

### `reset()`

- Start or reset one **simulated** episode using the agreed PX4 SITL/Gazebo reset mechanism.
- Wait until the simulator is in a known, valid state and required telemetry is available.
- Return one telemetry dictionary matching Section 4.
- Do not return stale telemetry from the previous episode.
- Respect `seed` / `options` where the simulator setup supports them; document any unsupported options.
- Fail explicitly on timeout, failed reset, invalid state, or unavailable telemetry. Do not fabricate telemetry values.

### `step(command)`

- Receive the high-level command dictionary produced by the RL core.
- Apply the command through the project-approved PX4 SITL interface and wait for a corresponding fresh simulator state.
- Return the next telemetry dictionary matching Section 4.
- Define and document how a simulator time step is advanced and how command/telemetry synchronization is guaranteed.
- Do not calculate RL reward. Reward remains owned by `LandingEnv`.
- Do not silently substitute zero for missing or stale required telemetry.
- Report communication errors, timeouts, PX4 state errors, and simulator termination explicitly.

### `close()`

- Release backend-owned resources cleanly.
- Stop only resources owned by the backend; do not unexpectedly terminate unrelated services.
- Be safe to call during normal shutdown and error cleanup.

The backend should be the only layer that knows the selected PX4 transport and simulator-specific message types. The RL core and PPO agent must not import ROS 2, MAVLink, PX4, or Gazebo packages.

## 4. Telemetry dictionary required by the existing RL core

`LandingEnv.validate_observation_data()` currently requires these fields:

| Key | Expected meaning | Unit / representation |
|---|---|---|
| `runway_along_m` | Signed along-runway coordinate used by this environment | metres |
| `runway_cross_m` | Cross-track coordinate relative to runway reference | metres |
| `height_above_touchdown_m` | Height relative to touchdown reference | metres |
| `distance_to_touchdown_m` | Distance to touchdown reference | metres |
| `roll_rad` | Roll attitude | radians |
| `pitch_rad` | Pitch attitude | radians |
| `yaw_rad` | Yaw attitude | radians |
| `course_rad` | Ground-track/course angle used by this environment | radians |
| `angular_velocity_frd_rps` | Three angular-rate components in the expected FRD ordering | rad/s, length 3 |
| `groundspeed_mps` | Ground speed | m/s |
| `airspeed_eas_mps` | Equivalent airspeed | m/s; must be finite and positive |
| `runway_heading_rad` | Runway reference heading | radians |
| `gate_along_m` | Approach-gate along-runway coordinate | metres; must be positive |
| `gate_height_m` | Approach-gate height above touchdown reference | metres; must be non-negative |
| `position_valid` | Whether the position/reference solution is valid | boolean |

Optional field:

| Key | Expected meaning | Unit / representation |
|---|---|---|
| `wind_ne_mps` | Wind vector in `[north, east]` order | m/s, length 2 |

If `wind_ne_mps` is absent, malformed, or non-finite, the current core substitutes `[0, 0]`. This behavior must be understood and explicitly considered during integration; it must not be mistaken for a measured calm-wind condition.

### Coordinate-frame and reference requirements

The current code specifies units and some ordering, but it does **not** fully define the PX4-to-environment coordinate transformation or the runway-relative origin/sign convention. The integrator must resolve these from the simulator scenario and existing project conventions, document them, and add tests. Do not guess:

- North/east/down versus east/north/up conventions.
- Sign of `runway_along_m` and `runway_cross_m`.
- Whether `course_rad` is ground track, course-over-ground, or another angle.
- Reference point and datum for height and touchdown distance.
- FRD angular-rate axis order and sign.
- Wind direction convention.

All angles supplied to the core must be radians; all distances must be metres; all speeds must be metres per second.

## 5. Observation contract

The current observation is a normalized `float32` vector of shape `(18,)`, clipped to `[-1, 1]`. The last three channels are the phase pitch limits and the pitch-rate limit.

Feature order is fixed by `RLConfig.OBSERVATION_KEYS`:

| Index | Feature | Source / calculation | Scale |
|---:|---|---|---:|
| 0 | `runway_along_m` | telemetry | 1000.0 |
| 1 | `runway_cross_m` | telemetry | 200.0 |
| 2 | `height_error_m` | actual height minus nominal reference glide-path height | 200.0 |
| 3 | `distance_to_touchdown_m` | telemetry | 2000.0 |
| 4 | `roll_rad` | telemetry | pi |
| 5 | `pitch_rad` | telemetry | pi/2 |
| 6 | `yaw_error_rad` | wrapped `yaw_rad - runway_heading_rad` | pi |
| 7 | `course_error_rad` | wrapped `course_rad - runway_heading_rad` | pi |
| 8 | `roll_rate_rps` | first item of `angular_velocity_frd_rps` | 1.0 |
| 9 | `pitch_rate_rps` | second item of `angular_velocity_frd_rps` | 1.0 |
| 10 | `yaw_rate_rps` | third item of `angular_velocity_frd_rps` | 1.0 |
| 11 | `groundspeed_mps` | telemetry | 30.0 |
| 12 | `airspeed_eas_mps` | telemetry | 30.0 |
| 13 | `wind_north_mps` | first item of `wind_ne_mps` | 20.0 |
| 14 | `wind_east_mps` | second item of `wind_ne_mps` | 20.0 |

The core computes `height_error_m` from a straight reference line.

If the telemetry does not include path endpoints, the line goes through the touchdown origin and `(gate_along_m, gate_height_m)`, and the nominal height is clipped to the configured altitude bounds before the error is calculated:

```text
nominal_height = (gate_height_m / gate_along_m) * runway_along_m
height_error   = height_above_touchdown_m - nominal_height
```

If all four of `path_start_along_m`, `path_start_height_m`, `path_end_along_m`, and `path_end_height_m` are present (C2), the line goes through those two points and is not forced through the origin. That geometric height is not clipped to `MIN_ALTITUDE_M`. The altitude *command* is still clipped, and the clip box is expanded to include the two endpoint heights so a path that ends below `MIN_ALTITUDE_M` can be commanded. A partial set of `path_*` fields is rejected. This is the LEG and FINAL reference (WP1→WP2, then WP2→flare point). It is not a touchdown-point line.

The normalized vector is:

```text
observation = clip(raw_features / OBSERVATION_SCALES, -1, 1)
```

Important:
- Preserve the exact feature order and shape `(18,)`.
- Output dtype must be `numpy.float32`.
- Every output value must be finite.
- Do not change observation meanings or order in the PX4 backend.
- If the observation contract needs to change, treat that as a coordinated RL interface change and update tests and documentation.

## 6. Action contract

The Gymnasium action space is:

```text
Box(low=-1.0, high=1.0, shape=(3,), dtype=float32)
```

The current RL core interprets the three normalized policy outputs as follows:

| Index | Policy output | Existing core interpretation |
|---:|---|---|
| 0 | `action[0]` in `[-1, 1]` | Course offset around runway heading, scaled by `MAX_COURSE_OFFSET_RAD` (currently 30 degrees) |
| 1 | `action[1]` in `[-1, 1]` | Altitude correction around the nominal reference path, scaled by `MAX_ALTITUDE_OFFSET_M` (currently 15 m) |
| 2 | `action[2]` in `[-1, 1]` | Linear mapping to configured equivalent-airspeed interval (currently 12 to 20 m/s) |

`LandingEnv.map_action()` returns a high-level dictionary with these keys:

- `course_rad`
- `altitude_m`
- `equivalent_airspeed_mps`
- `airspeed_direction_rad`
- `lateral_accel_mps2`
- `height_rate_mps`

The last three values are currently `NaN` placeholders and are explicitly documented in the source as fields not used by this policy. **They are not valid numeric commands.** The PX4 backend must not forward these placeholders as setpoints. It must explicitly validate and handle only the supported command fields, and reject unsupported or non-finite fields rather than guessing their meaning.

The existing policy outputs high-level guidance setpoints, not actuator-level commands. The precise PX4-side interpretation and supported control interface are not specified by this RL archive. The integration developer must inspect the target PX4 SITL project and agree on a safe, simulation-only adapter contract before implementing it. Do not silently reinterpret the policy outputs as actuator commands.

## 7. Reward contract

Reward is calculated in `LandingEnv.calculate_reward(current_data, next_data, command)`.

The current per-transition reward is:

```text
progress       = clip(current.runway_along_m - next.runway_along_m,
                      -MAX_PROGRESS_PER_STEP_M,
                       MAX_PROGRESS_PER_STEP_M)

cross_error    = abs(next.runway_cross_m)
height_error   = abs(next height error)
course_error   = abs(wrap(next.course_rad - next.runway_heading_rad))
speed_error    = abs(next.airspeed_eas_mps - command.equivalent_airspeed_mps)

reward =
    PROGRESS_WEIGHT       * progress
  - CROSS_TRACK_WEIGHT   * cross_error
  - HEIGHT_ERROR_WEIGHT  * height_error
  - COURSE_ERROR_WEIGHT  * course_error
  - AIRSPEED_ERROR_WEIGHT * speed_error
```

Current configured values in `RLConfig`:

| Parameter | Value |
|---|---:|
| `PROGRESS_WEIGHT` | 0.1 |
| `CROSS_TRACK_WEIGHT` | 0.01 |
| `HEIGHT_ERROR_WEIGHT` | 0.02 |
| `COURSE_ERROR_WEIGHT` | 2.0 |
| `AIRSPEED_ERROR_WEIGHT` | 0.1 |
| `MAX_PROGRESS_PER_STEP_M` | 20.0 |
| `SUCCESS_REWARD` | 100.0 |
| `FAILURE_PENALTY` | 100.0 |

On a terminal transition, `process_transition()` adds `SUCCESS_REWARD` for success or subtracts `FAILURE_PENALTY` for failure. Time-limit truncation does not receive either terminal bonus or penalty.

These values are the current code configuration, **not validated or tuned reward parameters**. Do not claim that they produce safe, stable, or successful landing behavior. Any reward redesign must be done as a separate, reviewed change with tests.

## 8. Episode termination contract

`LandingEnv.check_termination()` currently defines success as reaching the configured **approach gate**, not completing touchdown or landing.

Current failure/termination reasons include:
- `invalid_position`
- `invalid_telemetry`
- `invalid_distance`
- `geofence_violation`
- `approach_gate_missed`
- `touchdown_point_passed`

Success reason:
- `approach_gate_reached` when `RLConfig.TERMINAL_MODE` is `approach_gate` (the default)

`TERMINAL_MODE = "path_end"` (C5) is the air-policy episode for LEG and FINAL. Success reason is `path_end_reached` when the aircraft is inside the existing gate tolerances of the path end (`path_end_along_m` when the four path fields are present, otherwise `gate_along_m`). Passing that end outside the along tolerance is `path_end_missed`. `touchdown_point_passed` is still returned when `runway_along_m < 0`, and it is checked before the path-end miss, so the air policy still fails if it flies past the touchdown point. This mode does not mean the aircraft has landed. The ground phase is `TouchdownEnv`.

Success is evaluated using the configured tolerances for along-runway position, cross-track position, height error, course alignment, and equivalent airspeed.

The Gymnasium adapter also reports `truncated=True` when `MAX_EPISODE_STEPS` is reached without termination. The current configured maximum is 2000 steps.

## 8a. TouchdownEnv (C4)

`rl_agent/touchdown_env.py` is the ground-phase core for flare through stop. It is not the air policy.

The plan's feature list is 15 scalars (position 2, vertical 2, speed 2, attitude 5, ground contact 1, phase one-hot 3). The same paragraph says "14 dims". The implementation uses 15 and does not drop a listed feature. `vertical_speed_mps` is ENU, positive up. `along_to_stop_m` is positive while the aircraft is still short of the stop point.

Action `Box(3)` in `[-1, 1]` maps to pitch +2.5°…+15° (flare, touchdown, and rollout), throttle 0…0.35, and course offset ±10°. The air policy's fourth action maps into the global box (−15°…+30°) or the FINAL box (−15°…+15°). Both then apply the 10°/s step limit.

Reward terms are named in `reward_terms`: sink at the contact transition, pitch outside the command band, bounce (once), coast-speed error against `sqrt(2 a_coast d)`, terminal `-STOP_ERROR_WEIGHT * |along|` with the weight at 1, overrun while past the target, cross-track, and throttle. `A_COAST_MPS2` defaults to 3.38 from the plan's 13 m/s over 25 m. That is not a system-identification fit.

Termination reasons: `touchdown_sink` (sink > 2 m/s), `overrun` (more than 10 m past while groundspeed ≥ 0.2 m/s), `runway_excursion` (|cross| > 15 m), `pitch_on_ground` (pitch < −3° with contact or phase ground/taxi), `roll_low` (|roll| > 10° below 2 m), `stopped` (success: held < 0.2 m/s for 2 s, |along| ≤ 3, |cross| ≤ 3, contact sink ≤ 1 m/s, no bounce), `stop_outside_tolerance` (the hold completed without those conditions). The step limit sets `truncated` and reason `time_limit`. It is not a successful stop.

`GymnasiumTouchdownEnv(backend, config=None)` maps each action once, same as C3.

**Do not describe `approach_gate_reached` or `path_end_reached` as a successful landing.** If the project objective is to learn the complete landing sequence, the task definition, observations, reward, terminal conditions, and test scenarios will need a separate design and validation phase.

## 9. Gymnasium interaction lifecycle

`GymnasiumLandingEnv` implements the Gymnasium API:

```python
env = GymnasiumLandingEnv(backend, config=None)
observation, info = env.reset(seed=..., options=...)
observation, reward, terminated, truncated, info = env.step(action)
env.close()
```

`config` is an `RLConfig`. `None` uses `RLConfig()`. The same object is what `LandingEnv` stores (C1).

Expected lifecycle:

1. `reset()` resets the RL core and calls `backend.reset()`.
2. The backend returns fresh telemetry.
3. The adapter validates the telemetry and builds the initial observation.
4. PPO supplies one normalized action.
5. The adapter maps that action to the existing high-level command format.
6. The backend applies the supported command in the simulator and returns fresh next-state telemetry.
7. The core calculates reward and checks termination/truncation.
8. The adapter returns the Gymnasium five-element step tuple.
9. After `terminated` or `truncated`, the caller must reset before another step.

The backend must not calculate reward or alter the PPO action/observation dimensions.

## 10. PX4 SITL integration requirements

Implement the PX4 integration as a separate concrete backend in a clearly named module/package (for example, `rl_agent/backends/px4_sitl_backend.py`). This is a suggested location, not an existing file.

Requirements:

- Simulation-only: target PX4 SITL and the selected Gazebo simulation.
- Keep ROS 2 / MAVLink / PX4-specific imports inside the backend or its support modules.
- Do not add transport code to `agent.py`, `config.py`, or `landing_env.py`.
- Implement the `LandingBackend` protocol exactly.
- Make reset and step synchronization explicit and deterministic enough for repeatable testing.
- Associate each returned telemetry sample with the simulator state after the corresponding action; avoid stale or out-of-order samples.
- Add bounded timeouts and clear exceptions for unavailable telemetry, simulator failures, and command failures.
- Validate units, coordinate frames, message validity, and finite values before returning telemetry.
- Never pass NaN placeholder command fields to PX4.
- Document the exact PX4 SITL launch assumptions, service dependencies, topics/messages or MAVLink endpoints selected, and how the backend is started/stopped.
- Do not assume a PX4 topic, message, port, or command interface from this document. Those details must be verified against the actual target PX4 repository and running SITL configuration.
- Do not introduce a real-hardware connection path.
- Keep simulator reset ownership clear: there must be one authoritative reset mechanism, with no duplicate reset/arming/mission-start actions from multiple layers.

## 11. Known integration questions that this archive does not answer

The following must be resolved from the target PX4/Gazebo project before the backend can be considered complete:

1. Which PX4 SITL vehicle model and Gazebo world are used?
2. Which existing ROS 2 or MAVLink interface is the project's approved simulation interface?
3. What is the authoritative simulator reset mechanism?
4. What is the exact runway coordinate frame, origin, and sign convention?
5. How are runway-relative along/cross-track position and touchdown-relative height derived?
6. Which telemetry source provides course/ground track, EAS, wind, and FRD angular rates?
7. How is each action synchronized with the next simulation state?
8. What happens when PX4 rejects a setpoint, loses telemetry, or exits offboard/mission state?
9. What scenario initialization and randomized episode conditions are supported?
10. What independent simulator-side failsafes and episode-abort conditions are enabled?

Do not invent answers. Record the selected answers in the backend README/configuration and add automated tests.

## 12. Existing implementation issues to review

These are observations from the current source, not a request to silently rewrite the RL design during integration:

- `GymnasiumLandingEnv.step()` maps the action once and passes that command into `core.process_transition(..., command=...)`. `process_transition` maps only when no command was passed (C3). A unit test counts `map_action` calls on one `step()` and expects exactly one.
- The `info["progress_m"]` value is computed from raw along-runway telemetry. Reward progress is clipped per step; these are intentionally/actually different values in the current code.
- Wind data is optional and can silently become zero when malformed. Decide whether that is acceptable for the chosen simulation experiments; if not, change validation deliberately and update tests.
- The environment's success condition is approach-gate handover only. It is not a full landing success condition.
- The current `validate_environment()` in `agent.py` performs static space checks only; it does not prove that the simulator backend can reset, step, or return valid telemetry.
- The current tests use synthetic telemetry and a fake backend. They verify software contracts only; they do not validate aircraft dynamics, PX4 behavior, or landing performance.

## 13. Required test plan and acceptance criteria

The integration is not complete merely because a process starts or a ROS topic exists.

### A. Backend contract tests

- `reset()` returns all required telemetry fields with correct types, units, frames, and finite values.
- `step()` returns fresh telemetry corresponding to the action just processed.
- Timeouts and communication failures raise explicit errors.
- Missing required telemetry is rejected.
- NaN placeholder command fields are never forwarded.
- `close()` releases backend-owned resources.

### B. Gymnasium contract tests

- `reset()` returns `(observation, info)`.
- `step()` returns `(observation, reward, terminated, truncated, info)`.
- Observation shape is `(18,)`, dtype is `float32`, values are finite and within the declared space.
- Action shape is `(3,)`, dtype is `float32`, and values are within `[-1, 1]`.
- `step()` before reset and `step()` after episode end are rejected.
- A reset begins a new episode without stale state from the previous episode.

### C. SITL integration tests

- Launch the documented PX4 SITL/Gazebo scenario.
- Confirm backend reset completes and valid telemetry is received.
- Confirm one bounded simulation step can be completed and its returned telemetry is fresh.
- Confirm the environment can execute a short, controlled software-in-the-loop interaction test.
- Confirm simulator/backend failure is detected and causes the episode to stop rather than continuing with fabricated data.
- Confirm repeated resets do not create duplicate simulator processes or duplicate mission/reset triggers.

### D. Acceptance gate

Before any PPO training run:
- All unit and backend contract tests pass.
- Gymnasium environment checking passes where compatible with the backend's reset/step semantics.
- SITL integration tests pass.
- Observation and action units, frames, ordering, and synchronization are documented.
- No unresolved NaN command fields or silent telemetry fallbacks remain.
- The team explicitly agrees whether the learning task is approach-gate handover or complete landing.

A successful software integration test is not evidence of real-world flight safety or readiness.

## 14. How to run the existing tests

From the repository root, install `requirements.txt`, then run:

```bash
python -m pytest rl_agent/tests/test_landing_env.py -q
python -m pytest rl_agent/tests/test_gym_landing_env.py -q
```

The second test uses `FakeBackend`; it does not launch PX4 or simulate aircraft dynamics.

## 15. Developer handoff instructions

Please inspect the complete target PX4/Gazebo repository and this RL package before writing integration code.

Implement only the missing simulation backend and the minimum necessary integration glue. Preserve the existing RL contracts unless a concrete incompatibility is found and discussed.

Before changing an RL contract:
1. Identify the exact incompatibility.
2. Explain the proposed contract change.
3. Update this document and the relevant unit tests.
4. Keep transport-specific details out of the RL core.

Deliver:
- The concrete PX4 SITL backend.
- Any small launch/configuration files required for SITL-only integration.
- Automated backend and Gymnasium integration tests.
- A concise backend README documenting launch assumptions, data sources, coordinate conventions, synchronization, reset, shutdown, and known limitations.
- A report listing changed files, test commands, test results, and any unresolved issues.

Do not claim full landing capability unless the complete landing task and its success criteria have actually been implemented and validated in simulation.
