# Documentation

Start with the [repository README](../README.md). For the project story,
the architecture, and how a flight works in plain language, read
[project_report.md](project_report.md) ([PDF](project_report.pdf)). The accepted flight and
the grader tables are in [validation_report.md](validation_report.md).

## Project parts

| Doc | Covers |
|---|---|
| [project_report.md](project_report.md) | Short report: history from the first commit, architecture, and how a flight works. [PDF](project_report.pdf) |
| [rl_mission_and_training_guide.md](rl_mission_and_training_guide.md) | How the mission runs, when RL takes over, policy I/O, how to train, what is not built yet, and what you can run now |
| [architecture.md](architecture.md) | Containers, DDS, MAVLink, and the state machine, with a diagram |
| [docker.md](docker.md) | Images and Compose services |
| [px4_and_mission.md](px4_and_mission.md) | GPS-only parameters and the waypoint mission |
| [ros_nodes.md](ros_nodes.md) | ROS 2 nodes and the RL command listener |
| [rl_interface.md](rl_interface.md) | RL topics, fields, units, and the handshake |
| [rl_simulation_connection.md](rl_simulation_connection.md) | How the RL connects to the simulation (Gazebo → PX4 → DDS → mission → rl_service and back) and the commands to run it |
| [scripts.md](scripts.md) | Build, lint, e2e, and plot scripts |
| [e2e.md](e2e.md) | Unit, integration, and end-to-end tests |
| [analysis.md](analysis.md) | How the flight plots and ulog numbers are made |
| [media.md](media.md) | The flight GIF, MP4, and stills |
| [graphify.md](graphify.md) | The code knowledge graph |

## Design and operations

| Doc | Covers |
|---|---|
| [design_decisions.md](design_decisions.md) | Why the landing, the EKF, and Offboard are set up this way |
| [config_reference.md](config_reference.md) | `mission.yaml`, `.env`, and parameter keys |
| [gui.md](gui.md) | Local Gazebo and QGroundControl |
| [testing.md](testing.md) | How to run the tests, and what was run |
| [ci.md](ci.md) | GitHub Actions jobs, GHCR tags, and retention |
| [plans/](plans/README.md) | Written plans: Baylands, the CI artifact quota, and the RL landing |
| [coverage.md](coverage.md) | Component to test map |
| [model_scale.md](model_scale.md) | `MODEL_SCALE`: physics, bake, Autotune, how to fly S≠1, stock×S short grades |
| [troubleshooting.md](troubleshooting.md) | Failures seen on this stack |
| [roadmap.md](roadmap.md) | What is done and what is left |
| [validation_report.md](validation_report.md) | Graded SITL runs. [PDF](validation_report.pdf) |

`assets/` holds the architecture figures and the kinematic mock GIF.
`media/` holds the real-flight plot. `guide/` is the source of the longer PDF.
