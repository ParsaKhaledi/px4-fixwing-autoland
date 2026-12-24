# Testing

| Level | Marker | Needs | Command | Runs in CI |
|---|---|---|---|---|
| Unit | `unit` | Python 3.12 + pytest, pyyaml | `pytest -m unit` | always |
| Vendored RL | (none) | pytest, numpy 1.26, gymnasium | `scripts/ci_rl_unit.sh` | always (`rl-unit`) |
| Contract | `contract` | same | `pytest -m contract` | always |
| Scale bake (offline) | (shell) | Python 3.12 | `scripts/ci_scale_bake.sh 10.0 --dry-dual` | always (`unit` job) |
| Scale Autotune (SITL) | (shell) | Docker images | `scripts/ci_scale_bake_live.sh` / `MODEL_SCALE=10 scripts/run_autotune.sh` | soft `scale-bake` |
| SITL integration | `integration` | Docker, built images, `RUN_SITL=1` | `scripts/ci_e2e.sh integration` | `workflow_dispatch` (`e2e_mode=integration`), or locally |
| SITL e2e | `e2e` | same | `scripts/ci_e2e.sh` (short), `px4_land`, `nominal`, `failure dropout` | `short` on every push and pull request; other modes by `workflow_dispatch` |
| SITL e2e-scaled | `e2e` | Docker + live baked `s10.params`; rebuild `px4_sitl` | `MODEL_SCALE=10 docker compose build px4_sitl mission_service` then `MODEL_SCALE=10 scripts/ci_e2e.sh short` | soft `e2e-scaled` (needs live `scale-bake`). Gates 600/300/600 m and 300 m waypoints. How-to: [model_scale.md](model_scale.md) |

All SITL tests use the **headless cpu profile** plus the `test` profile. No test needs the GUI.

GitHub Actions runs `short` after the image build. The other SITL modes stay
local commands, or a `workflow_dispatch` of `.github/workflows/ci.yml`. The
old `RUN_SITL_E2E` variable is not read. See [ci.md](ci.md).

## Offline (no Docker, no ROS)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install pytest pytest-cov pyyaml ruff mypy types-PyYAML yamllint pre-commit numpy==1.26.4 'gymnasium==1.1.1'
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
scripts/ci_e2e.sh                           # gating short mission, twice, reset between them
scripts/ci_e2e.sh px4_land                  # demo: loiter, two waypoints, RTL landing
scripts/ci_e2e.sh integration               # takeoff -> loiter capture
scripts/ci_e2e.sh nominal                   # RL-guided landing, numeric tolerances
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
- **short** (gating): one full flight to `DISARMED`, then `/rl_landing/reset`, then a second full flight. Each flight is `TAKEOFF → APPROACH → LANDED → DISARMED`. No loiter, no failsafe, no Offboard. Waypoints and touchdown use the e2e gates. Sim duration from takeoff to disarm is at most 150 s on each flight. Speed factor is recorded only. The reset service still accepts a call in the air; this job calls it between the two flights. `ready` is wall time, capped at 60 s, and is not part of either flight's sim-time cap. Shutdown itself is under a second.
- **px4_land** (the demo, dispatch only): 10 s loiter, two centreline waypoints, then
  RTL. `ready_for_rl` stays false, `fake_rl` is not started, and any RL
  command on the leg is logged and not flown. Touchdown along-track,
  cross-track and straight-line distance, each within 30 m. Each waypoint's
  horizontal error and altitude error, also within 30 m.
- **integration**: loiter radius and altitude tolerance (circle fit), ground setup OK.
- **nominal** (secondary, RL-guided): the full state sequence, then touchdown along-track and
  cross-track error at the last `LANDED` sample. Both limits are 30 m
  (Parsa's acceptance limit: a touchdown within 30 m of the target passes;
  the grader is not tightened past that). The nominal run waits
  `FAKE_RL_TAKEOVER_DELAY_S` of 80 s after loiter capture so the circle fit
  sees a full orbit (one orbit at 120 m and 15 m/s is about 50 s) rather than
  the entry arc.
- **failure**: only that the mission reached the safe fallback and landed or held.
  The loiter and touchdown checks are skipped.
- **every mode**: observation delay ≥ 0 and bounded, PX4 timestamps monotonic,
  never ABORTED.

The tolerances can be overridden per job with the `E2E_*` variables.
`MODEL_SCALE≠1` writes stock×S along, cross, total, and waypoint position
into those keys. How to fly that case is in [model_scale.md](model_scale.md).

## What was run on this host

Unit and contract tests: 167 passed, 3 deselected. Coverage was last measured
at 98% before the later `px4_land` tests and was not remeasured. The nominal
SITL grade did not pass the 30 m along-track limit (stop −51.5 m). Integration
`20261121T184526Z` passed on the loiter checks only. `silent`, `dropout`, and
`stale` passed the safe-fallback grade and disarmed after RTL. `garbage`
exited 0 while still in `FAILSAFE_RTL` at the timeout and did not touch down.
`px4_land` `20261121T185816Z` landed via RTL. Waypoint errors were 1.41 m and
2.16 m. Touchdown was −54.6 m along and −2.1 m cross. Parsa accepts that
stop; the grader's 30 m check was not changed. Run-by-run numbers are in
[validation_report.md](validation_report.md). The README verification table
matches that report.
