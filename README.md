# PX4 fixed-wing RL landing simulation (GPS-only)

![Accepted flight](docs/media/demo.gif)

*Animated plot of the accepted `px4_land` ulog `20261121T185816Z`. It is not a
Gazebo or QGroundControl view. The track is takeoff, a 10 s loiter, waypoint 1,
waypoint 2, then RTL. The aircraft stops past the red landing target. Video:
[docs/media/demo.mp4](docs/media/demo.mp4).*

A Docker Compose simulation of a fixed-wing landing for an external
reinforcement-learning service. PX4 v1.18 SITL flies the `gz_rc_cessna` in
Gazebo Harmonic. ROS 2 Jazzy talks to PX4 through Micro XRCE-DDS. The RL
policy is not in this repository yet: `src/rl_service` flies a
deterministic baseline policy behind the RL interface (the `rl_land` e2e),
and a fake RL covers the fault tests.

The mission service is the only component that commands the aircraft.

A short human-language report of the project from the first commit, the
architecture, and how a flight works is in
[docs/project_report.md](docs/project_report.md)
([PDF](docs/project_report.pdf)).

How that service runs, when an RL client can take Offboard, what the two
policies see and command, how training is planned, and what you can run
today are in
[docs/rl_mission_and_training_guide.md](docs/rl_mission_and_training_guide.md).
There is no trained policy in this repository yet. How the RL connects to
the simulation, with the commands for the baseline, a custom policy and the
`rl_land` e2e, is in
[docs/rl_simulation_connection.md](docs/rl_simulation_connection.md).

## Default mission

The shipped profile is `short`. It does not loiter, does not enter Offboard,
and does not hand the aircraft to the RL. The spawn heading is east. The five
mission items are takeoff, waypoint 1 at 400 m east and 30 m, waypoint 2 at
1400 m east and 30 m, a 5° final, and a land about 1743 m east of spawn. The
world is `pad`.

`demo` is the earlier loiter-then-RTL flight: 10 s in the 120 m loiter,
waypoint 1 about 700 m before the landing point at 40 m, waypoint 2 about
320 m before it at 30 m, then RTL. `rl` is the Offboard landing. Select a
profile with `MISSION_CFG__PROFILE`.

`/rl_landing/reset` is valid in the air. It shuts PX4 down, deletes the
cessna, and spawns it again at the pad. Gazebo stays up and `/clock` is not
rewound. The gating e2e flies `short` twice, with one reset between the two
disarms. `ready` waits on the wall clock (cap 60 s) for the new autopilot's
preflight. Shutdown and the model delete themselves are under a second.

The accepted `px4_land` flight below is the demo profile, not the shipped
default. The e2e runner can still grade it and does not start `fake_rl` for
that mode.

The accepted flight, `20261121T185816Z`, returned on an 80 m threshold, about
79 m short of waypoint 2. The source now returns at 15 m, or once the
aircraft has passed waypoint 2, or once PX4's mission index moves past it.
That later trigger was not flown. `NAV_ACC_RAD` is not set in the parameter
files. The v1.17 source default is 10 m. The accepted ulog already read 15.0
from the firmware.

## Accepted results

Run `20261121T185816Z`. Parsa accepts the touchdown as it is. The grader's
30 m check was not loosened, so `grade_px4_land.json` is still exit 1.

| Check | Result |
|---|---|
| Waypoint 1 position error | 1.41 m |
| Waypoint 2 position error | 2.16 m |
| Loiter hold | 9.5 s |
| RL commands on the leg | 0 |
| Touchdown | 54.6 m short (along −54.6 m, cross −2.1 m), accepted as is |

The 2.16 m waypoint 2 sample is the closest point in the log. It was recorded
after RTL had started. During AUTO.MISSION the closest approach to waypoint 2
was 79 m, which is where the 80 m trigger fired. Waypoint 1's 1.41 m was
during the mission.

The full table, the other runs, and the resource numbers are in
[docs/validation_report.md](docs/validation_report.md).

## Quick start

Requirements: Linux x86_64, Docker Engine 24+ with Compose v2. The first PX4
image build compiles the firmware, so it takes a while.

### 1. Create the default `.env`

```bash
cp .env.example .env
```

Every value has a safe default, and CI uses the same defaults. These are the
ones you are most likely to touch (all keys are in
[docs/config_reference.md](docs/config_reference.md)):

```dotenv
COMPOSE_PROFILES=cpu,e2e      # default: headless short dual-flight + grader
IMAGE_REGISTRY=fwrl           # keep fwrl so a local build stays on this machine
IMAGE_TAG=0.1.0
PX4_TAG=v1.18.0
ROS_TAG=jazzy-ros-base-noble
XRCE_AGENT_TAG=v2.4.3
QGC_VERSION=v5.1.5
HOST_UID=1000                 # scripts set `id -u`; ROS apps run as this user
HOST_GID=1000                 # scripts set `id -g`
PX4_SIM_SPEED_FACTOR=4        # matches CI short e2e; set 1 for realtime
PX4_HOME_LAT=47.397742
PX4_HOME_LON=8.545594
PX4_HOME_ALT=0                # keep 0, see the note in .env.example
MISSION_FINAL_MODE=px4_mission_landing
MISSION_CFG__PROFILE=short             # short, demo, or rl
E2E_MODE=short
LOG_LEVEL=INFO
DISPLAY=:0                    # gui profile only
```

### 2. Build the images

```bash
# cpu and test images. CI builds these and also builds the qgc image.
scripts/ci_build.sh
# same thing with plain Compose
docker compose --profile cpu --profile test build

# GUI images too (adds QGroundControl)
docker compose --profile gui build

# one image at a time
docker compose build px4_sitl
docker compose build micro_xrce_agent
docker compose build mission_service
docker compose --profile gui build qgc
```

Images are named `${IMAGE_REGISTRY:-fwrl}/<name>:${IMAGE_TAG}` (`px4_sitl`,
`micro_xrce_agent`, `ros_apps`, `qgc`). Unset, that is `fwrl/<name>:0.1.0`.
CI sets the registry to `ghcr.io/parsakhaledi` and the tag to the commit sha.

Or pull the prebuilt images that CI publishes on `main`
(`ghcr.io/parsakhaledi/<name>:latest`, or a 40-character sha). The packages
are private. Log in with a PAT that has `read:packages`, set
`IMAGE_REGISTRY` and `IMAGE_TAG` as described in `.env.example`, then
`docker compose --profile cpu pull` and
`docker compose --profile cpu up --no-build`. See [docs/ci.md](docs/ci.md).

`PX4_GZ_WORLD=pad` is the short-mission field (cpu and GUI). `demo` is the
two-runway world. `baylands` uses terrain baked into `px4_sitl` (no Gazebo
Fuel at runtime). See [docs/docker.md](docs/docker.md).

### 3. Run with Docker Compose

Default `.env` enables profiles `cpu,e2e` at 4× with `E2E_MODE=short`. Compose
has no YAML field for `--exit-code-from`, so the default local command is:

```bash
# two short flights, /rl_landing/reset between the disarms, exit = grader
docker compose up --abort-on-container-exit --exit-code-from e2e_grader
```

Set `HOST_UID` / `HOST_GID` to your `id -u` / `id -g` (the helper scripts do
that when they create `.env`). Optional `RUN_ID=...` names `artifacts/<RUN_ID>/`.

```bash
# headless stack only (no grader): override profiles
COMPOSE_PROFILES=cpu docker compose up
# or: scripts/run.sh cpu

# with Gazebo GUI and QGroundControl (local desktop)
xhost +local:docker
docker compose --profile gui up
# or: scripts/gui_up.sh

# CI-style: cpu + test (fake RL + grader). short e2e scales fake_rl to 0.
docker compose --profile cpu --profile test up --exit-code-from e2e_grader
# or: scripts/ci_e2e.sh short

# Live-tuned scaled vehicle (S=5, 5.0 m span). Rebuild for the scaled SDF.
# Default .env MODEL_SCALE=1.0 stays the unscaled short flight.
# Gates: along/cross/total 300/150/300 m, waypoints 150 m. How-to:
# docs/model_scale.md
MODEL_SCALE=5 docker compose build px4_sitl mission_service
MODEL_SCALE=5 docker compose up --abort-on-container-exit --exit-code-from e2e_grader
# S=3: same commands with MODEL_SCALE=3 (live s3.params). Gates ×3.

# the accepted baseline flight, one run
python3 scripts/e2e_runner.py --mode px4_land --retries 0 --timeout 900

# the RL end-to-end flight (rl_service + baseline policy, lands in Offboard)
scripts/ci_e2e.sh rl_land
```

### 4. Watch, stop and clean up

```bash
docker compose ps
docker compose logs -f mission_service
docker compose --profile cpu --profile test --profile e2e --profile gui down
xhost -local:docker           # if you opened X access for the gui profile
```

Flight logs and results land in `./artifacts/<RUN_ID>/`.

| Profile | What starts |
|---|---|
| `cpu` | XRCE agent, headless PX4/Gazebo, clock bridge, mission service |
| `e2e` | grader only (default local up pairs this with `cpu`; no fake_rl) |
| `gui` | the cpu services, plus Gazebo GUI and QGroundControl |
| `gpu` | the cpu services, plus a NVIDIA Gazebo GUI (not tested) |
| `test` | fake RL and the grader (CI / fault modes; short scales fake_rl to 0) |

Run one Compose project at a time. A second `up` removes the network of the
first. GUI notes are in [docs/gui.md](docs/gui.md).

## Continuous integration

GitHub Actions (`.github/workflows/ci.yml`) runs on pull requests, on pushes
to `main`, and from `workflow_dispatch`.

| Job | What |
|---|---|
| `lint` | `scripts/ci_lint.sh` |
| `unit` | `scripts/ci_unit.sh` |
| `build` | Buildx images for the cpu and test profiles, plus `qgc`, with the Actions layer cache |
| `rl-unit` | vendored `src/rl_agent` tests |
| `e2e` | headless `short` on those images (cpu + test), S=1 gates 60/30/60 m and 30 m waypoints. Other modes via `workflow_dispatch` |
| `e2e-rl` | headless `rl_land`: `rl_service` loads the baseline policy artifact and lands in Offboard (non-gating for now, see [docs/e2e.md](docs/e2e.md)) |
| `scale-bake` | live Autotune at `MODEL_SCALE=5` (continue-on-error). See [docs/model_scale.md](docs/model_scale.md) |
| `e2e-scaled` | `short` on the S=5 image; stock×S gates 300/150/300 m and 150 m waypoints (continue-on-error) |
| `retain` | `main` only, after the flight passes: tag `latest`, delete older GHCR versions |

Images are pushed to `ghcr.io/parsakhaledi/<name>:<sha>` only from `main`.
Pull requests build and fly without pushing. The flight on `main` pulls the
sha the build job pushed. Details, retention, and the repository settings
this needs are in [docs/ci.md](docs/ci.md).

## Layout

| Path | What it is |
|---|---|
| [docs/](docs/README.md) | Index of the design, the RL contract, and the validation report |
| [docs/project_report.md](docs/project_report.md) | Human-language report: history, architecture, and how a flight works. [PDF](docs/project_report.pdf) |
| [docs/rl_mission_and_training_guide.md](docs/rl_mission_and_training_guide.md) | Mission runtime, RL inputs and outputs, training plan, and what you can run now |
| [docs/ci.md](docs/ci.md) | GitHub Actions, GHCR tags, and retention |
| [docs/model_scale.md](docs/model_scale.md) | Scaled vehicle: bake, Autotune, compose how-to, stock×S grades |
| [docs/architecture.md](docs/architecture.md) | Containers, data paths, and the state machine |
| [docs/rl_interface.md](docs/rl_interface.md) | RL topics, units, and the handshake |
| [docs/rl_simulation_connection.md](docs/rl_simulation_connection.md) | How the RL connects to the simulation, and the commands to run it (baseline, custom policy, rl_land e2e, CI) |
| [docs/validation_report.md](docs/validation_report.md) | Every graded SITL run |
| [docker/](docs/docker.md) | Images and Compose services |
| [includes/px4_params/](docs/px4_and_mission.md) | GPS-only PX4 parameters and the mission |
| [src/](docs/ros_nodes.md) | ROS 2 nodes and the RL command listener |
| [scripts/](docs/scripts.md) | Build, lint, e2e, plots, and the report PDF |
| [tests/](docs/e2e.md) | Unit, contract, integration, and e2e tests |
| [docs/media/](docs/media.md) | Flight GIF, MP4, and stills |
| [graphify-out/](docs/graphify.md) | Code knowledge graph for agents |

Pinned: PX4 `v1.18.0`, px4_msgs `v1.18.0`, ROS 2 Jazzy, Gazebo Harmonic,
Micro XRCE-DDS Agent `v2.4.3`, QGroundControl `v5.1.5`, pymavlink `2.4.50`.

Troubleshooting: [docs/troubleshooting.md](docs/troubleshooting.md).
