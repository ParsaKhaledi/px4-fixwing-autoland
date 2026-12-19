# px4_sitl image

**Build stage** (`ubuntu:24.04`):
- clones PX4 `v1.18.0` and the SITL submodules (Gazebo models, uXRCE-DDS client, mavlink, events, GPS drivers)
- installs a compiler and the Gazebo libraries the bridge includes (`libgz-transport13-dev`, `libgz-msgs10-dev`, `libgz-math7-dev`), not `Tools/setup/ubuntu.sh` and not the `gz-harmonic` metapackage
- no local patches: v1.18.0 already includes PX4#27488, so `PX4_SIM_SPEED_FACTOR` no longer zeroes Gazebo gravity (see `patches/README.md`)
- builds `make px4_sitl_default` only. The `px4_gz_plugins` target is an empty stub, so optical flow (OpenCV) and the GStreamer camera plugin are not compiled. The `gz_<model>` targets are not built: those launch the simulator

**Runtime stage**:
- Gazebo Harmonic runtime libraries (`gz-sim8-cli`, `gz-tools2`, `gz-transport13-cli`, `libgz-sim8-plugins`, DART, Ogre 1 and 2) and Mesa for software GL. `gz topic` and `gz service` come from the transport CLI; PX4's startup waits on them. No OpenCV and no GStreamer. The GUI also needs the Qt Quick modules `gz sim -g` imports (`qml-module-qtquick2`, Controls 1 and 2, Dialogs); they are not dependencies of `libgz-gui8`. Unversioned symlinks point at the versioned physics and render plugins, which is what `gz sim` asks to load
- `server.config` is the stock world plugins minus `OpticalFlowSystem` and `GstCameraSystem`
- the SITL build directory and the Gazebo models and worlds, at the same paths
  (`gz_env.sh` hard-codes `/px4/...`), plus `pad.sdf`, `demo.sdf` and
  `baylands.sdf` from `includes/gz/`. The default world is `pad`
- a `gz_assets` stage that downloads OpenRobotics Baylands v3 and Coast Water
  v3 (SHA-256 pinned) into `/opt/gz_models`. `GZ_SIM_RESOURCE_PATH` points
  there. `GZ_FUEL_CACHE_PATH=/tmp/gz_fuel` stays empty. `GZ_BAYLANDS=0` skips
  the download. Attribution: `gz_models_ATTRIBUTION.md` (CC-BY-4.0)

| File | Purpose |
|---|---|
| `Dockerfile` | the image |
| `entrypoint.sh` | turns `/px4_params/$PX4_PARAMS_NAME` into `PX4_PARAM_*` env vars (applied by `rcS`); resolves the agent's IP into `UXRCE_DDS_AG_IP`; starts Gazebo, then loops `px4 -d` (`PX4_GZ_STANDALONE=1`) so a training reset can shut PX4 down without stopping the world; copies ulogs on each PX4 exit |
| `sim_reset.py` | listens on port 4599. `RESET` holds the loop, runs POSIX `px4-shutdown`, deletes the cessna, and fails if `gz model --list` still shows it. It then records the next spawn name (`rc_cessna_1`, …) so the create path does not reuse a topic whose navsat publisher gz-sim 8.16 never drops, and releases the hold |
| `healthcheck.sh` | fails at once if `gz sim` is dead. A missing `vehicle_status` or uXRCE link is tolerated for 30 s after the last good check |
| `patches/` | reserved for future backports; none applied on v1.18.0 (see `patches/README.md`) |
| `gz_gui.sh` | `gz sim -g` GUI client for the `gui` profile (needs `DISPLAY`) |

The vehicle model keeps its stock sensors (IMU, GNSS, baro, mag). Airspeed is
simulated by PX4 (`SENS_EN_ARSPDSIM`). `MODEL_SCALE` is a build arg: `1.0`
keeps the stock 1.0 m span; a larger S overlays
`includes/gz/models/rc_cessna_scaled/s<S>/model.sdf`. How to rebuild and fly:
[../../docs/model_scale.md](../../docs/model_scale.md).
