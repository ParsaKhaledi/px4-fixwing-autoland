# tests/e2e

- `test_e2e_sitl.py`: full SITL runs (cpu + test profiles). A nominal landing
  graded on tolerances, and an RL-dropout run graded only on the safe fallback.
  Skipped unless Docker is present and `RUN_SITL=1`.
- `test_e2e_runner_unit.py`: offline tests of `scripts/e2e_runner.py` (world
  reset, crash detection, timeout, bounded retry), with docker mocked.
