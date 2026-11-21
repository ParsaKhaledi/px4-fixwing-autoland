# PX4 fixed-wing RL landing simulation (GPS-only)

[![ci](https://github.com/ParsaKhaledi/px4_fw_rl_landing_sim/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

A dockerized PX4 v1.17 SITL of a fixed-wing Cessna (`gz_rc_cessna`, Gazebo
Harmonic) that navigates with GPS only. The mission service takes the aircraft
off, flies a short baseline, and can hand the approach to an external RL
service. The RL itself is not in this repository. A fake RL covers the tests.

The main scenario is the `px4_land` baseline: no offboard, no handover. RL
commands that arrive between the two waypoints are logged and not flown.

![flight plot](docs/media/demo.gif)

*Animated plot of the accepted `px4_land` ulog (`20261121T185816Z`), not a
Gazebo view. Takeoff, 10 s loiter, two centreline waypoints, then RTL. The
aircraft stops past the red target. Video:
[docs/media/demo.mp4](docs/media/demo.mp4).*

## Baseline flight

1. Take off to the loiter (120 m radius, 80 m).
2. Hold the captured loiter for 10 s.
3. Fly waypoint 1: about 700 m before the landing point, 40 m altitude.
4. Fly waypoint 2: about 320 m before it, 30 m altitude. On this leg the
   mission service logs state and any RL command (count, rate, values) and
   does not act on them.
5. After waypoint 2, send RTL. `RTL_TYPE` 1 lands through the uploaded mission
   pattern at the target. PX4 flies the landing and disarms.

The accepted run is `20261121T185816Z`. It switched to RTL on an 80 m
threshold, 79 m short of waypoint 2, while still tracking the centreline.
The source now sends RTL at 15 m, or when the aircraft has passed waypoint 2,
or when PX4's mission index moves past it. That later trigger was not flown.
`NAV_ACC_RAD` is not set in the params files. The v1.17 source default is
10 m. The accepted ulog already read 15.0, and an explicit override of 15 was
removed because it was never flown.

## Results

Parsa accepts the baseline touchdown. The grader's 30 m check was not
loosened, so `grade_px4_land.json` is still exit 1. Numbers are from that file.

| | WP1 | WP2 | Touchdown |
|---|---|---|---|
| Position error | 1.41 m | 2.16 m | along −54.6 m, cross −2.1 m, total 54.6 m |
| Altitude error | −0.23 m | 0.82 m | |
| Verdict | inside 30 m | inside 30 m | accepted |

The 2.16 m waypoint 2 figure is the closest sample in the log. It was taken
after RTL had started. While the mission was still flying, the closest
approach to waypoint 2 was 79 m, which is where the 80 m trigger fired.
Waypoint 1's 1.41 m was during the mission.

No RL commands arrived on the leg (`fake_rl` was not started): count 0,
rate 0. The state sequence was
`TAKEOFF > LOITER_WAIT_RL > APPROACH > FAILSAFE_RTL > LANDED > DISARMED`.
Offboard was not used.

The RL-guided nominal run (`20261121T175145Z`) did fly Offboard and then the
PX4 landing. Its stop was −51.5 m along and 0.27 m cross. That grade fails
the 30 m check and was not retuned. Failure cases `silent`, `dropout`, and
`stale` disarmed after RTL. `garbage` was still in RTL at the timeout.
Details are in [docs/validation_report.md](docs/validation_report.md).

## Architecture

![architecture](docs/assets/architecture.png)

PX4 SITL and Gazebo sit behind the Micro XRCE-DDS agent. The mission service
is the only component that commands PX4. It publishes observations and status
for an RL service and accepts requests and commands on the topics below. The
fake RL and the grader run only in the `test` profile.

A code knowledge graph for agents is in [graphify-out/](graphify-out/README.md):
`GRAPH_REPORT.md`, `graph.json`, and `graph.html`. Rebuild it with
`graphify update .` after code changes. See [AGENTS.md](AGENTS.md).

## Quick start

Docker Engine 24+ with Compose v2, Linux x86_64. The first PX4 image build
compiles the firmware.

```bash
cp .env.example .env
scripts/ci_build.sh

# cpu: headless PX4, Gazebo, the agent, and the mission service
docker compose --profile cpu up

# test: add the fake RL and the grader (headless landing)
docker compose --profile cpu --profile test up --exit-code-from e2e_grader

# the accepted baseline, one flight at a time
python3 scripts/e2e_runner.py --mode px4_land --retries 0 --timeout 900
```

### GUI

Gazebo and QGroundControl on a local X11 display, software GL. Not used by
CI. On this host the Gazebo camera stays inside the terrain, and the QGC
image has no runnable binary.

```bash
xhost +local:docker
export DISPLAY=${DISPLAY:-:0} HOST_UID=$(id -u) HOST_GID=$(id -g)
docker compose --profile gui up
```

`scripts/gui_up.sh` does the same. See [docs/gui.md](docs/gui.md).

| Profile | What starts |
|---|---|
| `cpu` | XRCE agent, headless PX4/Gazebo, mission service |
| `gui` | the cpu services, plus Gazebo GUI and QGroundControl |
| `gpu` | the cpu services, plus a NVIDIA Gazebo GUI and QGroundControl (not tested) |
| `test` | fake RL and the grader, added to another profile |

A second `docker compose` on this project removes the network of the first.
Run one flight at a time.

## RL interface

The contract is [docs/rl_interface.md](docs/rl_interface.md). The RL never
talks to PX4. Units are metres, m/s, and radians. `along` is metres before
the touchdown, `cross` is metres right of the centreline.

| Topic | Direction | Rate |
|---|---|---|
| `/rl_landing/landing_target` | mission → RL | latched |
| `/rl_landing/status` | mission → RL | 2 Hz |
| `/rl_landing/observation` | mission → RL | 20 Hz |
| `/rl_landing/request` | RL → mission | events (`TAKEOVER`, `RELEASE`, `ABORT`) |
| `/rl_landing/command` | RL → mission | 10–20 Hz while in control (course, height, airspeed) |

On the baseline those commands are logged and dropped. On the RL-guided
scenario the mission service checks the handshake, then forwards clamped
fixed-wing lateral and longitudinal setpoints and switches PX4 to Offboard.

## Resource use

Sampled on the accepted headless baseline, about every 3 s (a `docker stats`
call plus a 2 s sleep). Host: 4 CPUs, one thread per core, Intel Xeon,
`MemTotal` 15.63 GiB. CPU is one core, as Docker reports it. `fake_rl` was
not running. The GUI profile was not measured. Wall clock for the runner,
including startup and teardown, was 301 s (18:58:16–19:03:17 UTC, 22:28–22:33
Asia/Tehran). The logged span was 260 s at a real-time factor of about 1.0.

| Container | CPU average | CPU peak | RAM average | RAM peak |
|---|---|---|---|---|
| `px4_sitl` | 36.7% | 96.2% | 129 MiB | 133 MiB |
| `mission_service` | 10.9% | 32.1% | 84 MiB | 84 MiB |
| `e2e_grader` | 2.0% | 58.5% | 58 MiB | 59 MiB |
| `micro_xrce_agent` | 1.9% | 4.0% | 12 MiB | 13 MiB |

| Image | Size |
|---|---|
| `fwrl/px4_sitl:0.1.0` | 2.53 GB |
| `fwrl/ros_apps:0.1.0` | 1.53 GB |
| `fwrl/qgc:0.1.0` | 1.56 GB |
| `fwrl/micro_xrce_agent:0.1.0` | 160 MB |

## Known limitations

- The baseline stops about 55 m past the target. That rollout is accepted and
  was not tuned.
- The nominal RL landing stops about 51 m past the target. Its grader result
  is a fail against 30 m.
- The Gazebo camera view stays in the terrain. The demo above is a plot of
  the ulog, not a Gazebo recording.
- QGroundControl in `fwrl/qgc:0.1.0` does not start (`AppRun` finds no binary).
- `position_controller_status` is not published on DDS by this PX4 build, so
  the NPFG switch distance was not logged live on the accepted flight.
- The `gpu` profile was not run. GitHub Actions was not executed here. The
  SITL job runs only when the repository variable `RUN_SITL_E2E` is `true`.

## Tests

```bash
scripts/ci_lint.sh
scripts/ci_unit.sh
scripts/ci_e2e.sh px4_land
scripts/ci_e2e.sh nominal
```

Unit and contract tests: 167 passed, 3 deselected. Coverage was last measured
at 98% before the later baseline tests and was not remeasured. See
[docs/testing.md](docs/testing.md) and
[docs/validation_report.md](docs/validation_report.md).

## Layout

| Path | Content |
|---|---|
| `compose.yaml` | includes `docker/compose.yaml` |
| `docker/` | images, entrypoints, compose |
| `includes/px4_params/` | GPS-only EKF2 parameters |
| `src/` | `mission_service`, `rl_landing_interfaces`, `fake_rl` |
| `scripts/` | build, lint, e2e, the ulog demo, the report PDF |
| `docs/` | design, the RL contract, the validation report |
| `docs/media/` | the accepted-flight plot, MP4, and GIF |
| `graphify-out/` | code knowledge graph, report, and HTML view |

Every folder has a README.

Pinned: PX4 `v1.17.0`, px4_msgs `v1.17.0`, ROS 2 Jazzy, Gazebo Harmonic,
Micro XRCE-DDS Agent `v2.4.3`, QGroundControl `v5.1.5`, pymavlink `2.4.50`.

Troubleshooting: [docs/troubleshooting.md](docs/troubleshooting.md).
