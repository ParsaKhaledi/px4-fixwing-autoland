# Docker and Compose

Images and the Compose file live in [docker/](../docker/README.md). The root
[compose.yaml](../compose.yaml) includes [docker/compose.yaml](../docker/compose.yaml).
Run Compose from the repository root so `.env` is read.

| Image | What it contains |
|---|---|
| `fwrl/micro_xrce_agent:0.1.0` | Micro XRCE-DDS Agent v2.4.3, UDP port 8888 |
| `fwrl/px4_sitl:0.1.0` | PX4 v1.17.0 SITL and Gazebo Harmonic, airframe 4003 `gz_rc_cessna` |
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
| `mission_service` | cpu, gui, gpu | Mission state machine |
| `fake_rl` | test | Reference RL client, or a fault injection |
| `e2e_grader` | test | Records the flight and writes `grade_<mode>.json` |
| `gz_gui` | gui | Gazebo GUI, software GL |
| `qgc` | gui, gpu | QGroundControl |
| `gz_gui_gpu` | gpu | Gazebo GUI with an NVIDIA device reservation. Not tested |

Health checks start the agent, then PX4, then the mission service. The test
services start after the mission service is healthy. One network,
`fwrl_simnet`.

`PX4_HOME_ALT` is 0. PX4 v1.17 does not absorb a large origin step in TECS,
so the home altitude is left at 0 m. The GUI profile is documented in
[gui.md](gui.md). On the host used for the accepted flight, the Gazebo camera
stays in the terrain and the QGC image has no runnable binary.

Build the cpu and test images with `scripts/ci_build.sh`. CI builds those and
`qgc` with Buildx ([ci.md](ci.md)).
