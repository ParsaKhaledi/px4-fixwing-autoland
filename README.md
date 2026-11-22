# PX4 fixed-wing RL landing simulation (GPS-only)

![Accepted flight](docs/media/demo.gif)

*Animated plot of the accepted `px4_land` ulog `20261121T185816Z`. It is not a
Gazebo or QGroundControl view. The track is takeoff, a 10 s loiter, waypoint 1,
waypoint 2, then RTL. The aircraft stops past the red landing target. Video:
[docs/media/demo.mp4](docs/media/demo.mp4).*

A Docker Compose simulation of a fixed-wing landing for an external
reinforcement-learning service. PX4 v1.17 SITL flies the `gz_rc_cessna` in
Gazebo Harmonic. ROS 2 Jazzy talks to PX4 through Micro XRCE-DDS. The RL
policy is not in this repository. A fake RL covers the tests.

The mission service is the only component that commands the aircraft.

## MVP mission

`px4_land` is the baseline. It does not enter Offboard and it does not hand
the aircraft to the RL.

1. Take off to the loiter (120 m radius, 80 m).
2. Hold the captured loiter for 10 s.
3. Fly waypoint 1, about 700 m before the landing point, at 40 m.
4. Fly waypoint 2, about 320 m before it, at 30 m. On the leg from waypoint 1
   to waypoint 2, log state and any RL command. Do not fly those commands.
5. Send RTL. `RTL_TYPE` 1 lands through the uploaded mission pattern. PX4
   flies the landing and disarms.

The shipped `mission.yaml` leaves `px4_land.enabled` false. The e2e runner
turns it on for this scenario and does not start `fake_rl`.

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

Docker Engine 24+ with Compose v2, Linux x86_64. The first PX4 image build
compiles the firmware.

```bash
cp .env.example .env
scripts/ci_build.sh

# headless PX4, Gazebo, the agent, and the mission service
docker compose --profile cpu up

# add the fake RL and the grader
docker compose --profile cpu --profile test up --exit-code-from e2e_grader

# the accepted baseline, one flight at a time
python3 scripts/e2e_runner.py --mode px4_land --retries 0 --timeout 900
```

| Profile | What starts |
|---|---|
| `cpu` | XRCE agent, headless PX4/Gazebo, mission service |
| `gui` | the cpu services, plus Gazebo GUI and QGroundControl |
| `gpu` | the cpu services, plus a NVIDIA Gazebo GUI (not tested) |
| `test` | fake RL and the grader, added to another profile |

Run one Compose project at a time. A second `up` removes the network of the
first. GUI notes are in [docs/gui.md](docs/gui.md).

## Layout

| Path | What it is |
|---|---|
| [docs/](docs/README.md) | Index of the design, the RL contract, and the validation report |
| [docs/architecture.md](docs/architecture.md) | Containers, data paths, and the state machine |
| [docs/rl_interface.md](docs/rl_interface.md) | RL topics, units, and the handshake |
| [docs/validation_report.md](docs/validation_report.md) | Every graded SITL run |
| [docker/](docs/docker.md) | Images and Compose services |
| [includes/px4_params/](docs/px4_and_mission.md) | GPS-only PX4 parameters and the mission |
| [src/](docs/ros_nodes.md) | ROS 2 nodes and the RL command listener |
| [scripts/](docs/scripts.md) | Build, lint, e2e, plots, and the report PDF |
| [tests/](docs/e2e.md) | Unit, contract, integration, and e2e tests |
| [docs/media/](docs/media.md) | Flight GIF, MP4, and stills |
| [graphify-out/](docs/graphify.md) | Code knowledge graph for agents |

Pinned: PX4 `v1.17.0`, px4_msgs `v1.17.0`, ROS 2 Jazzy, Gazebo Harmonic,
Micro XRCE-DDS Agent `v2.4.3`, QGroundControl `v5.1.5`, pymavlink `2.4.50`.

Troubleshooting: [docs/troubleshooting.md](docs/troubleshooting.md).
