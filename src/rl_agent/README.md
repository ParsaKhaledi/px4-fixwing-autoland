# Simulator-independent RL package

This folder contains only the reinforcement-learning side of the project.

## Included

- `rl_agent/config.py`: observation/action dimensions, normalization scales,
  episode limits, reward coefficients, and PPO hyperparameters.
- `rl_agent/landing_env.py`: framework-independent RL core:
  input validation, observation construction, action mapping, reward,
  termination, and transition bookkeeping.
- `rl_agent/gym_landing_env.py`: Gymnasium adapter and the abstract
  `LandingBackend` protocol.
- `rl_agent/agent.py`: Stable-Baselines3 PPO wrapper, model save/load,
  prediction, and static environment contract checks.
- `rl_agent/tests/`: core and Gymnasium contract tests.

## Deliberately excluded

There is no ROS 2 code, PX4 code, MAVLink code, mission-service code,
DDS/topic code, socket/network client, Docker integration, Compose file,
or concrete simulator backend in this package. The old connection modules
were removed rather than adapted.

## Architecture boundary

```text
PPO (agent.py)
    |
    v
GymnasiumLandingEnv
    |
    v
LandingEnv (observation / action / reward / termination)
    |
    v
LandingBackend protocol (interface only; no implementation)
```

`LandingBackend` is a Python protocol describing the two methods a future
isolated simulator adapter must provide: `reset()` returns a telemetry
mapping, and `step(command)` returns the next telemetry mapping. It does
not open connections or control anything.

## Important: training is not self-contained yet

This archive intentionally does not contain aircraft dynamics or a simulator.
The included fake backend in the Gymnasium contract test only checks shapes
and method contracts. It is not a physics model and must never be treated as
training data or evidence of policy performance.

Before PPO training, implement and validate a separate repeatable simulator
backend. Do not connect this package directly to real aircraft hardware.
A later integration should be a separate module/package and should not modify
the RL core's observation/action/reward contract without updating its tests.

## Install

From the directory containing `requirements.txt`:

```bash
python -m pip install -r requirements.txt
```

## Run core tests

From the directory containing this README:

```bash
python -m pytest rl_agent/tests/test_landing_env.py -q
```

The Gymnasium adapter test additionally requires the packages in
`requirements.txt`:

```bash
python -m pytest rl_agent/tests/test_gym_landing_env.py -q
```

## Existing RL contract

- Observation: 15 normalized `float32` values in `[-1, 1]`.
- Action: 3 `float32` values in `[-1, 1]`.
- Action meanings and conversion are defined only in `LandingEnv.map_action`.
- Episode success is the existing approach-gate condition in
  `LandingEnv.check_termination`; it is not proof of a complete landing.
- Reward terms and thresholds remain in `RLConfig`.

The values above are preserved from the supplied archive. They have not been
validated against a flight-physics simulator or real-world aircraft.

## Provenance

Extracted from `rl_agent.zip` in the same commit that deletes the zip.

| Field | Value |
|---|---|
| sha256 | `c12958df7ed31bd9c532c6e013768019653c2baae18669cb97f5ee2768cbdc60` |
| Source commit | `46703f7` (`46703f7be9d59562f6cfd33149418809b0cb6a76`, "Add RL agent and PX4 integration specification") |
| Archive date | 2026-11-28 (zip member timestamps and that commit's date) |

The layout inside the zip is preserved under `src/rl_agent/`. `NOTICE.txt`
and `PX4_INTEGRATION_SPEC.md` came from the archive. The RL license is
still an open question in `docs/plans/rl_integration_plan.md`.
