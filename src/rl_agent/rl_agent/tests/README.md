# rl_agent tests

Contract tests that shipped inside `rl_agent.zip`. They check shapes,
reward arithmetic, and the Gymnasium adapter against a fake backend.
The fake backend is not an aircraft model.

| Test | Needs |
|---|---|
| `test_landing_env.py` | numpy |
| `test_gym_landing_env.py` | numpy, gymnasium |

Run them from the repository root with `src/rl_agent` on `PYTHONPATH`:

```bash
PYTHONPATH=src/rl_agent python3 -m pytest src/rl_agent/rl_agent/tests -q
```

CI collects them in the `rl-unit` job (`scripts/ci_rl_unit.sh`), once that
job exists. Until then, run the command above locally.

## Provenance

| Field | Value |
|---|---|
| sha256 of `rl_agent.zip` | `c12958df7ed31bd9c532c6e013768019653c2baae18669cb97f5ee2768cbdc60` |
| Source commit | `46703f7` |
| Archive date | 2026-11-28 |

The license of this code is still open. See
[the plan](../../../../docs/plans/rl_integration_plan.md).
