# tests/

| Folder | Marker | Needs |
|---|---|---|
| `unit/` | `unit`, `contract` | Python only |
| `integration/` | `integration` | Docker + `RUN_SITL=1` |
| `e2e/` | `e2e` (+ an offline `unit` test of the runner) | Docker + `RUN_SITL=1` |
| `support/` | – | kinematic PX4 mock + closed-loop harness |

`conftest.py` puts the packages on the path and provides `cfg` (the shipped
mission.yaml) and `root`. See [../docs/testing.md](../docs/testing.md) and
[../docs/coverage.md](../docs/coverage.md). Scaled short flights
(`MODEL_SCALE≠1`) are documented in
[../docs/model_scale.md](../docs/model_scale.md).
