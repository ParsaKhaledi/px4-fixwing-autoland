# rl_agent package

Simulator-independent landing core. The modules are the ones extracted
from `rl_agent.zip`. Behaviour changes after that extraction are separate
commits (format and comments, then C1–C5).

| Module | Role |
|---|---|
| `config.py` | Observation and action sizes, scales, reward weights, PPO hyperparameters |
| `landing_env.py` | Validation, observation, action mapping, reward, termination. Optional two-point reference path |
| `gym_landing_env.py` | Gymnasium adapter (`GymnasiumLandingEnv(backend, config=None)`) and the `LandingBackend` protocol. One `step` maps the action once |
| `touchdown_env.py` | C4 ground policy for flare through stop. 15 observation features (the plan's list; the "14" count does not match that list) |
| `agent.py` | Stable-Baselines3 PPO wrapper. No simulator is bundled |

`LandingEnv` terminal mode `path_end` (C5) ends the air episode at the
reference-path end. `touchdown_point_passed` remains a failure for that
air policy. The default mode is still `approach_gate`.

`tests/` holds the archive's contract tests. They use synthetic telemetry.
They are not evidence of a landing.

## Provenance

| Field | Value |
|---|---|
| sha256 of `rl_agent.zip` | `c12958df7ed31bd9c532c6e013768019653c2baae18669cb97f5ee2768cbdc60` |
| Source commit | `46703f7` (2026-11-28) |
| Archive date | 2026-11-28 |

The parent [README](../README.md) is the archive's own README plus the
same provenance. The license of this code is still open.
