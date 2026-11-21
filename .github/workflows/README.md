# CI workflow

`ci.yml` runs these jobs:

| Job | When | What |
|---|---|---|
| `lint` | every push and PR | `scripts/ci_lint.sh` (ruff, mypy, shellcheck, hadolint, yamllint, README and coverage checks) |
| `unit` | every push and PR | `scripts/ci_unit.sh` (unit + contract tests, JUnit + coverage uploaded) |
| `build` | needs lint+unit, and repo variable `RUN_SITL_E2E == 'true'` | builds the cpu/test images with the GitHub Actions layer cache |
| `sitl` (matrix) | needs build, same gate | headless SITL: integration, nominal e2e, failure e2e (RL dropout); artifacts uploaded |

- CI uses only the headless `cpu` + `test` profiles. The GUI profiles are never started.
- The SITL jobs are gated, not removed, because a PX4 + Gazebo build takes a long
  time on free runners. Turn them on with *Settings → Variables → `RUN_SITL_E2E` = `true`*.
- Not run yet: this workflow has never run on GitHub.
