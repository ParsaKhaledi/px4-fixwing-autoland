# Docker and Compose

Images and the Compose file live in [docker/](../docker/README.md). The root
[compose.yaml](../compose.yaml) includes [docker/compose.yaml](../docker/compose.yaml).
Run Compose from the repository root so `.env` is read.

| Image | What it contains |
|---|---|
| `fwrl/micro_xrce_agent:0.1.0` | Micro XRCE-DDS Agent v2.4.3, UDP port 8888 |
| `fwrl/px4_sitl:0.1.0` | PX4 v1.18.0 SITL and Gazebo Harmonic, airframe 4003 `gz_rc_cessna` |
| `fwrl/ros_apps:0.1.0` | ROS 2 Jazzy, `mission_service`, `fake_rl`, and the grader |
| `fwrl/qgc:0.1.0` | QGroundControl v5.1.5 |

Those names are the local default:
`${IMAGE_REGISTRY:-fwrl}/<image>:${IMAGE_TAG:-0.1.0}`. CI publishes the same
four images as `ghcr.io/parsakhaledi/<image>:<commit sha>` and, after a green
flight on `main`, also tags that digest `latest`. See [ci.md](ci.md).

| Service | Profile | Role |
|---|---|---|
| `micro_xrce_agent` | cpu, gui, gpu | DDS bridge between PX4 and ROS 2 |
| `px4_sitl` | cpu, gui, gpu | Firmware and the Gazebo server, headless |
| `clock_bridge` | cpu, gui, gpu | `ros_gz_bridge` for Gazebo `/clock` to ROS 2 `/clock`, in `px4_sitl`'s network namespace. Every ROS node runs on it when `USE_SIM_TIME=true` (default) |
| `mission_service` | cpu, gui, gpu | Mission state machine |
| `fake_rl` | test | Reference RL client, or a fault injection |
| `e2e_grader` | test, e2e | Records the flight and writes `grade_<mode>.json`. Profile `e2e` is the default local short dual-flight (no fake_rl) |
| `gz_gui` | gui | Gazebo GUI, software GL |
| `qgc` | gui, gpu | QGroundControl |
| `gz_gui_gpu` | gpu | Gazebo GUI with an NVIDIA device reservation. Not tested |

`.env.example` sets `COMPOSE_PROFILES=cpu,e2e`, `E2E_MODE=short`, and
`PX4_SIM_SPEED_FACTOR=4`. The default local command (Compose has no YAML for
`--exit-code-from`) is:

```bash
docker compose up --abort-on-container-exit --exit-code-from e2e_grader
```

That flies two `short` missions with `/rl_landing/reset` between the disarms
and exits with the grader code. Stack without the grader:
`COMPOSE_PROFILES=cpu docker compose up`. CI keeps
`docker compose --profile cpu --profile test up --exit-code-from e2e_grader`
via `scripts/ci_e2e.sh` / `scripts/e2e_runner.py`.

Scaled vehicle (`MODEL_SCALE≠1`): rebuild `px4_sitl` and `mission_service`,
then the same compose up. Live-tuned S=10 (CI scale, 10.0 m span):

```bash
MODEL_SCALE=10 docker compose build px4_sitl mission_service
MODEL_SCALE=10 docker compose up --abort-on-container-exit --exit-code-from e2e_grader
```

Default `.env` `MODEL_SCALE=1.0` keeps the stock airframe. Steps, Autotune,
and stock×S grades: [model_scale.md](model_scale.md).

Health checks start the agent, then PX4, then the mission service. The test
and e2e services start after the mission service is healthy. One network,
`fwrl_simnet`.

`PX4_HOME_ALT` is 0. PX4 v1.17 does not absorb a large origin step in TECS,
so the home altitude is left at 0 m. The GUI profile is documented in
[gui.md](gui.md). On the host used for the accepted flight, the Gazebo camera
stays in the terrain and the QGC image has no runnable binary.

## Offline Gazebo assets

`PX4_GZ_WORLD=baylands` uses `includes/gz/baylands.sdf`. That file includes
`model://baylands` and `model://coast_water`. The `gz_assets` stage of
`docker/px4_sitl/Dockerfile` downloads both from Gazebo Fuel at build time:

| Model | Fuel version | SHA-256 of the zip |
|---|---|---|
| OpenRobotics/baylands | 3 | `a6576c36823b61566b408a8cee2df97e9c926c3a004f1be6855680ace67f8f9b` |
| OpenRobotics/Coast Water | 3 | `41235ac0fec648ef6e31f392c06400daa39177eb5a5e5fa26bc346b93142059d` |

They unpack to `/opt/gz_models`. `GZ_SIM_RESOURCE_PATH=/opt/gz_models`.
`GZ_FUEL_CACHE_PATH=/tmp/gz_fuel` is empty and stays empty, because no Fuel
URI remains. Both models are CC-BY-4.0; the image carries
`/opt/gz_models/ATTRIBUTION.md` (source:
`docker/px4_sitl/gz_models_ATTRIBUTION.md`). The copied world keeps the
PX4-gazebo-models BSD-3 notice.

The park mesh is rotated 180° and shifted (`315 -181.7 -0.58 0 0 π`) so the
cessna, still spawned at world `0 0 0`, sits on a flat strip. Home lat/lon
are unchanged. On the build host the image grew by 145 MB stored (the models
are 407 MB in the container; Docker compresses the layer). The cessna rested
at z 0.093 m. Details are in
[plans/baylands_offline_world.md](plans/baylands_offline_world.md).

`GZ_BAYLANDS=0` builds the image without the meshes (about 400 MB smaller).
Baylands then fails to load. CI and the GUI default to `PX4_GZ_WORLD=pad`.

Offline check (Gazebo alone, no network):

```bash
docker run --rm --network none --entrypoint bash fwrl/px4_sitl:0.1.0 -c '
  source /px4/build/px4_sitl_default/rootfs/gz_env.sh
  export GZ_SIM_SERVER_CONFIG_PATH=$PX4_GZ_SERVER_CONFIG
  timeout 90 gz sim -s -r -v 4 --iterations 200 $PX4_GZ_WORLDS/baylands.sdf'
```

Full stack with no egress (the agent must still be reachable by name):

```bash
PX4_GZ_WORLD=baylands docker compose \
  -f compose.yaml -f docker/compose.offline.yaml --profile cpu up
```

Build the cpu and test images with `scripts/ci_build.sh`. CI builds those and
`qgc` with Buildx ([ci.md](ci.md)).
