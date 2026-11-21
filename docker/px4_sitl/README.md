# px4_sitl image

**Build stage** (`ubuntu:24.04`):
- clones PX4 `v1.17.0` and the SITL submodules (Gazebo models, uXRCE-DDS client, mavlink, events, GPS drivers)
- runs `Tools/setup/ubuntu.sh --no-nuttx`
- builds `make px4_sitl_default` and the `px4_gz_plugins` target (no `gz_<model>` run target)

**Runtime stage**:
- Gazebo Harmonic (OSRF apt repo) and Mesa for software GL
- the SITL build directory and the Gazebo models and worlds, at the same paths
  (`gz_env.sh` hard-codes `/px4/...`)

| File | Purpose |
|---|---|
| `Dockerfile` | the image |
| `entrypoint.sh` | turns `/px4_params/$PX4_PARAMS_NAME` into `PX4_PARAM_*` env vars (applied by `rcS`); resolves the agent's IP into `UXRCE_DDS_AG_IP`; starts `px4 -d` from `rootfs/` (so `gz_env.sh` is found) with airframe 4003 `gz_rc_cessna` headless; copies ulogs to `artifacts/$RUN_ID/ulog` on exit |
| `healthcheck.sh` | healthy when `gz sim` runs, `vehicle_status` is published and the uXRCE client is "Running, connected" |
| `gz_gui.sh` | `gz sim -g` GUI client for the `gui` profile (needs `DISPLAY`) |

The vehicle model keeps its stock sensors (IMU, GNSS, baro, mag). Airspeed is
simulated by PX4 (`SENS_EN_ARSPDSIM`).
