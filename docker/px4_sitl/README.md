# px4_sitl image

**Build stage** (`ubuntu:24.04`):
- clones PX4 `v1.17.0` and the SITL submodules (Gazebo models, uXRCE-DDS client, mavlink, events, GPS drivers)
- installs a compiler and the Gazebo libraries the bridge includes (`libgz-transport13-dev`, `libgz-msgs10-dev`, `libgz-math7-dev`), not `Tools/setup/ubuntu.sh` and not the `gz-harmonic` metapackage
- applies `patches/*.patch` to the PX4 tree before the compile (v1.17 backports; see `patches/README.md`). 0001 stops `PX4_SIM_SPEED_FACTOR` from zeroing Gazebo gravity
- builds `make px4_sitl_default` only. The `px4_gz_plugins` target is an empty stub, so optical flow (OpenCV) and the GStreamer camera plugin are not compiled. The `gz_<model>` targets are not built: those launch the simulator

**Runtime stage**:
- Gazebo Harmonic runtime libraries (`gz-sim8-cli`, `gz-tools2`, `gz-transport13-cli`, `libgz-sim8-plugins`, DART, Ogre 1 and 2) and Mesa for software GL. `gz topic` and `gz service` come from the transport CLI; PX4's startup waits on them. No OpenCV and no GStreamer. The GUI also needs the Qt Quick modules `gz sim -g` imports (`qml-module-qtquick2`, Controls 1 and 2, Dialogs); they are not dependencies of `libgz-gui8`. Unversioned symlinks point at the versioned physics and render plugins, which is what `gz sim` asks to load
- `server.config` is the stock world plugins minus `OpticalFlowSystem` and `GstCameraSystem`
- the SITL build directory and the Gazebo models and worlds, at the same paths
  (`gz_env.sh` hard-codes `/px4/...`), plus `runway.sdf` and `baylands.sdf`
  from `includes/gz/`. Default world is stock `default` (grey plane); GUI
  scripts set `PX4_GZ_WORLD=baylands`
- a `gz_assets` stage that downloads OpenRobotics Baylands v3 and Coast Water
  v3 (SHA-256 pinned) into `/opt/gz_models`. `GZ_SIM_RESOURCE_PATH` points
  there. `GZ_FUEL_CACHE_PATH=/tmp/gz_fuel` stays empty. `GZ_BAYLANDS=0` skips
  the download. Attribution: `gz_models_ATTRIBUTION.md` (CC-BY-4.0)

| File | Purpose |
|---|---|
| `Dockerfile` | the image |
| `entrypoint.sh` | turns `/px4_params/$PX4_PARAMS_NAME` into `PX4_PARAM_*` env vars (applied by `rcS`); resolves the agent's IP into `UXRCE_DDS_AG_IP`; starts `px4 -d` from `rootfs/` (so `gz_env.sh` is found) with airframe 4003 `gz_rc_cessna` headless; copies ulogs to `artifacts/$RUN_ID/ulog` on exit (best-effort: the process stays the image uid, and a host-owned directory must not abort SITL) |
| `healthcheck.sh` | healthy when `gz sim` runs, `vehicle_status` is published and the uXRCE client is "Running, connected" |
| `patches/` | upstream PX4 fixes backported onto v1.17.0, applied with `git apply` at build time |
| `gz_gui.sh` | `gz sim -g` GUI client for the `gui` profile (needs `DISPLAY`) |

The vehicle model keeps its stock sensors (IMU, GNSS, baro, mag). Airspeed is
simulated by PX4 (`SENS_EN_ARSPDSIM`).
