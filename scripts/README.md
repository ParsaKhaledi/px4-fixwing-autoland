# scripts/

| Script | Purpose |
|---|---|
| `run.sh <profiles…>` | start the stack with a fresh `RUN_ID` (`scripts/run.sh cpu`, `scripts/run.sh cpu test`). Sets `HOST_UID`/`HOST_GID` from `id` when creating `.env` |
| `gui_up.sh` | local GUI: `xhost +local:docker`, `DISPLAY` check, software GL, then `run.sh gui` |
| `ci_lint.sh` | all static checks |
| `ci_unit.sh` | unit + contract tests with JUnit and coverage |
| `ci_rl_unit.sh` | vendored RL tests under `src/rl_agent/rl_agent/tests` |
| `ci_build.sh` | build the cpu + test images. Writes this user's uid into a new `.env` so the image user matches |
| `ci_image_build.sh` | the CI Dockerfile path and build-args for one image. The workflow calls it; a local build does not. Honours `MODEL_SCALE` for `px4_sitl` |
| `ci_scale_bake.sh` | bake scaled SDF + pre-tune params; `--dry-dual` runs fake 1×/4× Autotune merge into artifacts |
| `run_autotune.sh` | local/CI dual-speed Autotune via compose `fw_autotune` (no mission_service) |
| `ci_scale_bake_live.sh` | thin wrapper → `run_autotune.sh` |
| `model_scale/` | scale contract (including stock×S e2e grades), SDF scaler, param bake, gain compare, Autotune runner + `service.py`. How-to: [docs/model_scale.md](../docs/model_scale.md) |
| `ci_e2e.sh <mode> [scenario]` | headless SITL run through `e2e_runner.py`. Sets `HOST_UID`/`HOST_GID` from `id` before compose |
| `ghcr_retain.py` | point GHCR `latest` at a commit sha and delete older versions |
| `e2e_runner.py` | world reset, timeout, crash detection, bounded retries, artifact collection |
| `make_demo_gif.py` | renders `docs/assets/demo.gif` from the kinematic mock (illustrative, not a flight) |
| `render_ulog_demo.py` | animates a real PX4 ulog into `docs/media/demo.mp4` and a GIF. Labelled as a plot, not a Gazebo view |
| `build_guide.py` | renders the PDF guide (HTML → headless Chrome) |
| `build_validation_report.py` | renders `docs/validation_report.md` to PDF the same way |
| `check_readmes.py` | every folder has a README |
| `rl_land_spike.py` | record the §1.4 Offboard ground experiments, including whether Offboard survives touchdown; writes no numbers when ROS is absent |
| `ci_rl_land_spike.sh` | dispatch-only cpu-profile runner for that spike (`PX4_SIM_SPEED_FACTOR` 4 only; a manual dispatch can fly 2 or 1). See [docs/plans/rl_land_spike.md](../docs/plans/rl_land_spike.md) |
| `check_coverage_table.py` | every row in docs/coverage.md names an existing test |
| `cleanup/` | modular Python cleanup (`python3 -m scripts.cleanup --help`) |
