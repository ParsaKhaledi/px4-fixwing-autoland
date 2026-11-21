# PX4 fixed-wing RL landing simulation (GPS-only)

[![ci](https://github.com/ParsaKhaledi/px4_fw_rl_landing_sim/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

A dockerized PX4 v1.17 SITL simulation of a fixed-wing plane (Gazebo Harmonic
`rc_cessna`) that navigates with **GPS only**. It contains:

- A **mission service** that takes off, loiters, and waits for an external **RL
  service** to guide the plane to a runway-style landing at a given point.
- The **RL interface**, defined and fully documented. The RL itself is *not* in this repo.
- A **fake RL** for tests, including the failure cases.

![demo](docs/assets/demo.gif)

*Illustrative animation of the offline closed-loop harness (kinematic mock, not
Gazebo): takeoff → loiter → RL-guided approach → PX4 landing at the red ×.*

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
scripts/ci_e2e.sh nominal     # SITL, needs Docker + built images
```

See [docs/testing.md](docs/testing.md) and [docs/coverage.md](docs/coverage.md).

## Verification status (be honest about what ran)

| Check | Status |
|---|---|
| Unit + contract tests (offline) | **run: 147 unit + 13 contract pass**, 98 % line coverage of the pure-Python modules |
| ruff, ruff format, mypy, shellcheck, hadolint, yamllint, README/coverage checks | **run, passing** |
| Docker image builds | **built** on this machine. The PX4 image is Gazebo Harmonic runtime libraries only (no OpenCV, no `gz-harmonic` metapackage). Compose bring-up and SITL flight are not run yet |
| FW lateral/longitudinal offboard in PX4 v1.17 | verified by reading the PX4 v1.17.0 source, **not yet flown in SITL** |
| GitHub Actions workflow | written, never run on GitHub |
| GUI profile | written and documented, not run |

## Pinned versions

PX4 `v1.17.0` · px4_msgs `v1.17.0` · ROS 2 Jazzy (`ros:jazzy-ros-base-noble`) ·
Gazebo Harmonic · Micro XRCE-DDS Agent `v2.4.3` · QGroundControl `v5.1.5` ·
pymavlink `2.4.50`

## Troubleshooting

See [docs/troubleshooting.md](docs/troubleshooting.md).
