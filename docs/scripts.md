# Scripts

[scripts/](../scripts/README.md) is the operator entry point. Nothing here
changes the flight laws. The scripts start the stack, grade a run, or render
a log that already exists.

| Script | Use |
|---|---|
| `run.sh` | Compose up with a fresh `RUN_ID` |
| `gui_up.sh` | X11 display, then the gui profile |
| `ci_lint.sh` | ruff, mypy, shellcheck, hadolint, yamllint, README and coverage checks |
| `ci_unit.sh` | unit and contract tests |
| `ci_rl_unit.sh` | vendored `src/rl_agent` tests (numpy, gymnasium, no upload) |
| `ci_build.sh` | build the cpu and test images |
| `ci_image_build.sh` | Dockerfile path and build-args for the CI images |
| `ci_e2e.sh` | one headless SITL mode. `MODEL_SCALE≠1` needs a scaled `px4_sitl` rebuild first; see [model_scale.md](model_scale.md) |
| `run_autotune.sh` / `ci_scale_bake_live.sh` | live dual-speed Autotune and the S=10 CI bake |
| `ghcr_retain.py` | on a green `main` run, keep only that GHCR build |
| `e2e_runner.py` | timeout, crash detection, retries, artifact collection |
| `render_ulog_demo.py` | turn a ulog into the flight MP4, GIF, and stills |
| `make_demo_gif.py` | kinematic mock GIF in `docs/assets/`. Not a flight |
| `build_validation_report.py` | `docs/validation_report.md` to PDF |
| `build_guide.py` | the longer guide PDF |
| `check_readmes.py` | every folder has a README |
| `rl_land_spike.py` | §1.4 DDS capture, including Offboard across touchdown. Exit 2 when ROS is missing. See [plans/rl_land_spike.md](plans/rl_land_spike.md) |
| `ci_rl_land_spike.sh` | cpu-profile spike on a dispatch workflow. Tries `PX4_SIM_SPEED_FACTOR` 4, then 2, then 1 |
| `cleanup/` | prune old artifact directories and unused Docker data |

`e2e_runner.py` defaults to `--mode short` (`profile=short`, world `pad`)
and scales `fake_rl` to 0. `--mode px4_land` sets `profile=demo` and world
`demo`. RL modes set `profile=rl` and world `demo`. Other modes are
`nominal`, `integration`, and the failure scenarios `silent`, `dropout`,
`stale`, and `garbage`.
