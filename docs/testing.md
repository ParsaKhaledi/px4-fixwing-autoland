# Testing

| Level | Marker | Needs | Command | Runs in CI |
|---|---|---|---|---|
| Unit | `unit` | Python 3.12 + pytest, pyyaml | `pytest -m unit` | always |
| Contract | `contract` | same | `pytest -m contract` | always |
| SITL integration | `integration` | Docker, built images, `RUN_SITL=1` | `scripts/ci_e2e.sh integration` | when `RUN_SITL_E2E=true` |
| SITL e2e | `e2e` | same | `scripts/ci_e2e.sh nominal` / `scripts/ci_e2e.sh failure dropout` | when `RUN_SITL_E2E=true` |

All SITL tests use the **headless cpu profile** plus the `test` profile. No test needs the GUI.

## Offline (no Docker, no ROS)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install pytest pytest-cov pyyaml ruff mypy types-PyYAML yamllint pre-commit
scripts/ci_unit.sh          # unit + contract, JUnit + coverage in artifacts/unit
scripts/ci_lint.sh          # ruff, mypy, shellcheck, hadolint, yamllint, README + coverage checks
pre-commit install          # same checks on every commit
```

- The **contract** tests close the loop: the real state machine, the real fake-RL
  brain, and `tests/support/kinematic_mock.py` standing in for PX4.
- They prove the handshake and every failure path end in the documented safe
  state, in about 15 s for all scenarios.
- The mock is kinematic, not dynamic. Flight-quality numbers are only graded in SITL.

## SITL (Docker host)

```bash
scripts/ci_build.sh                         # images for cpu + test
scripts/ci_e2e.sh integration               # takeoff -> loiter capture
scripts/ci_e2e.sh nominal                   # full landing, numeric tolerances
scripts/ci_e2e.sh failure dropout           # RL drops out -> loiter -> RTL landing
```

For each attempt, `scripts/e2e_runner.py`:
1. resets the world (`compose down -v`), then
2. runs `up --exit-code-from e2e_grader` with a timeout,
3. collects `compose.log`, `exit_codes.json` and the grader JSON into `artifacts/<run_id>/`,
4. detects crashes of the core services (non-zero exit or a signal), and
5. retries at most `E2E_MAX_RETRIES` times, and **only** on a crash or timeout.
   A failed grade is final.

The grader (`fake_rl/grading.py`) checks:
- **integration**: loiter radius and altitude tolerance (circle fit), ground setup OK.
- **nominal**: the full state sequence, then touchdown along/cross error at the
  last `LANDED` sample.
- **failure**: only that the mission reached the safe fallback and landed or held.
  The loiter and touchdown checks are skipped.
- **every mode**: observation delay ≥ 0 and bounded, PX4 timestamps monotonic,
  never ABORTED.

The tolerances can be overridden per job with the `E2E_*` variables.

## What was run when this repo was built

See the "Verification status" section of the top-level README.
