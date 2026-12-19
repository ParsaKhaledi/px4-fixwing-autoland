# tests/e2e

- `test_e2e_sitl.py`: full SITL runs (cpu + test profiles). A nominal landing
  graded on tolerances, and an RL-dropout run graded only on the safe fallback.
  Skipped unless Docker is present and `RUN_SITL=1`.
- `test_e2e_runner_unit.py`: offline tests of `scripts/e2e_runner.py` (world
  reset, crash detection, timeout, bounded retry), with docker mocked.

The gating flight is `short` at `MODEL_SCALE=1`. A scaled short uses
stock×S spatial gates; commands and the gate table are in
[../../docs/model_scale.md](../../docs/model_scale.md).
