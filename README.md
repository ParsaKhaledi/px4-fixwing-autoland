# PX4 fixed-wing RL landing simulation (GPS-only)

[![ci](https://github.com/ParsaKhaledi/px4_fw_rl_landing_sim/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

A dockerized PX4 v1.17 SITL simulation of a fixed-wing plane (Gazebo Harmonic
`rc_cessna`) that navigates with **GPS only**. It contains:

- A **mission service** that takes off, loiters, and waits for an external **RL
  service** to guide the plane to a runway-style landing at a given point.
- The **RL interface**, defined and fully documented. The RL itself is *not* in this repo.
- A **fake RL** for tests, including the failure cases.

![flight plot](docs/media/demo.gif)

*Animated plot of a real PX4 ulog (run `20261121T175145Z`), not a Gazebo view:
loiter on the commanded circle, fake-RL approach, PX4 landing. The aircraft
stops past the red target. Video: [docs/media/demo.mp4](docs/media/demo.mp4).*

![demo](docs/assets/demo.gif)

*Illustrative animation of the offline closed-loop harness (kinematic mock, not
Gazebo and not the flight above): takeoff → loiter → RL-guided approach → PX4 landing at the red ×.*

![architecture](docs/assets/architecture.png)

## How a flight goes

1. **Preflight.** PX4 boots with `includes/px4_params/gps_only_fw.params`. The
   mission service then:
   - reads every parameter back over MAVLink,
   - uploads a straight landing pattern ending at the target, and
   - waits for a good GPS fix.
2. **Arm and take off.** `NAV_TAKEOFF` towards the loiter point; PX4 then loiters
   there (120 m radius, 80 m).
3. **Wait for the RL.** Status says `ready_for_rl`. The RL sends `TAKEOVER` and
   streams commands (course, height, airspeed). After 10 valid commands the
   mission switches PX4 to Offboard.
4. **RL-guided approach.** Commands are validated and clamped, then sent to PX4
   as fixed-wing lateral/longitudinal setpoints.
5. **Handover gate.** At 400 m before touchdown, on the centreline at ≈35 m, the
   mission sends `DO_LAND_START`. PX4 flies the final approach and flare, then disarms.
6. **Anything goes wrong** (RL silent, stale, aborts, PX4 leaves Offboard,
   geofence): the plane loiters, the RL may try again once, and otherwise it
   returns via RTL along the same landing pattern.

## Quick start

Requirements: Docker Engine 24+ with Compose v2, Linux x86_64. No GPU needed.

```bash
cp .env.example .env
scripts/ci_build.sh                     # first build compiles PX4 (~30-60 min)

# headless (default; the same profile CI uses)
docker compose --profile cpu up         # or: scripts/run.sh cpu

# headless + fake RL + grader (a complete landing without a real RL)
docker compose --profile cpu --profile test up --exit-code-from e2e_grader
```

### Local GUI: Gazebo GUI + QGroundControl over X11 (software rendering)

```bash
sudo apt install x11-xserver-utils      # for xhost (once)
docker compose --profile gui build      # once
xhost +local:docker
export DISPLAY=${DISPLAY:-:0} HOST_UID=$(id -u) HOST_GID=$(id -g)
docker compose --profile gui up         # add "--profile test" for the fake RL
# afterwards: docker compose --profile gui down && xhost -local:docker
```

`scripts/gui_up.sh` does the same in one step. Software GL
(`LIBGL_ALWAYS_SOFTWARE=1`) is the default. If Gazebo is slow, set
`GZ_GUI_RENDER_ENGINE=ogre`. Details: [docs/gui.md](docs/gui.md). The GUI is
never used by CI or by any test.

| Profile | Services | Use |
|---|---|---|
| `cpu` | agent, px4_sitl (headless), mission_service | default, CI |
| `gui` | cpu services + gz_gui + qgc (X11, software GL) | local desktop |
| `gpu` | cpu services + gz_gui_gpu (NVIDIA) + qgc | optional, untested |
| `test` | fake_rl + e2e_grader (add to any profile) | tests, demos |

Each run writes to `artifacts/<RUN_ID>/`:
- `mission_service.log` (JSON lines: state transitions, RL accept/reject),
- `transitions.json`, `ground_setup.json`, `grade_*.json`,
- the PX4 ulogs.

## Connecting your RL

Read **[docs/rl_interface.md](docs/rl_interface.md)**. It covers topics, units,
frames, rates, QoS, the handshake, reject reasons, failure behaviour and a minimal
rclpy client. Build on `fwrl/ros_apps`, join the `fwrl_simnet` network (or use the
same `ROS_DOMAIN_ID` on the host), and don't start the `test` profile.

## Repository layout

| Path | Content |
|---|---|
| `compose.yaml` | root compose file (includes `docker/compose.yaml`) |
| `docker/` | Dockerfiles, entrypoints, healthchecks, compose file |
| `includes/` | PX4 params files (GPS-only EKF2), Gazebo placeholder |
| `src/` | ROS 2 packages: `mission_service`, `rl_landing_interfaces`, `fake_rl` |
| `scripts/` | run, CI, e2e runner, cleanup, demo GIF, PDF guide |
| `tests/` | unit, contract, integration, e2e |
| `docs/` | architecture, RL interface, design decisions, config, testing, coverage, roadmap |
| `.github/workflows/ci.yml` | lint → unit → (gated) build → headless SITL |

Every folder has its own README.

## Configuration

- `src/mission_service/config/mission.yaml`: geometry, limits, timeouts.
- `.env`: profiles, versions, logging, simulation, tests.
- `includes/px4_params/*.params`: PX4 parameters.

Any mission key can be overridden as `MISSION_CFG__SECTION__KEY`. The config is
validated at startup and fails fast. See [docs/config_reference.md](docs/config_reference.md).

## Tests

```bash
pip install pytest pytest-cov pyyaml
scripts/ci_unit.sh            # unit + contract (offline closed loop with fake RL), ~20 s
scripts/ci_lint.sh            # ruff, mypy, shellcheck, hadolint, yamllint, README/coverage checks
scripts/ci_e2e.sh px4_land   # baseline PX4 landing, no RL (not yet flown here)
scripts/ci_e2e.sh nominal     # RL-guided SITL, needs Docker + built images
```

See [docs/testing.md](docs/testing.md) and [docs/coverage.md](docs/coverage.md).

## Verification status (be honest about what ran)

| Check | Status |
|---|---|
| Unit + contract tests (offline) | **166 passed**, 3 deselected, 98% line coverage (1623 statements, 38 missed, `scripts/ci_unit.sh`) |
| ruff, ruff format, mypy, shellcheck, hadolint, yamllint, README/coverage checks | **passing** (`scripts/ci_lint.sh` on this tree) |
| Docker image builds | **built** `fwrl/*:0.1.0`. Gazebo Harmonic runtime libraries only (no OpenCV, no `gz-harmonic` metapackage). Headless compose flights were run |
| Nominal SITL grade | **exit 1** on `20261121T175145Z`. Loiter radius error 0.53 m, altitude error 1.72 m, touchdown cross-track 0.27 m. Touchdown along-track **−51.5 m fails the 30 m limit**. Full state sequence, including Offboard |
| Integration SITL grade | **pass** on `20261121T184526Z` (loiter only). Radius error 16.49 m, altitude error 1.88 m. Earlier attempts were removed by another compose before a grade |
| `failure silent`, `dropout`, `stale` | **exit 0**. Each reached `FAILSAFE_RTL`, then `LANDED`, then `DISARMED`. Dropout run `20261121T183149Z` took over first; silent and stale never took over |
| `failure garbage` | **exit 0 with `timed_out` true**. Still in `FAILSAFE_RTL` at 900 s, no touchdown. Attitude preflight failures during the RTL climb |
| `px4_land` baseline | **not flown**. The only attempt lost the docker network before arming. No touchdown number |
| FW lateral/longitudinal offboard in PX4 v1.17 | **flown** (`nav_state` 14) on the nominal run above, then `DO_LAND_START` and the mission landing |
| GitHub Actions workflow | valid YAML. The `sitl` job runs only when the repository variable `RUN_SITL_E2E` is `true`. Not executed on GitHub from this host. `act` was not run |
| GUI profile | Gazebo window opens and the camera stays inside the terrain. The QGC image has no `/opt/qgc/usr/bin`. Not a verified GUI session |

## Pinned versions

PX4 `v1.17.0` · px4_msgs `v1.17.0` · ROS 2 Jazzy (`ros:jazzy-ros-base-noble`) ·
Gazebo Harmonic · Micro XRCE-DDS Agent `v2.4.3` · QGroundControl `v5.1.5` ·
pymavlink `2.4.50`

## Troubleshooting

See [docs/troubleshooting.md](docs/troubleshooting.md).
