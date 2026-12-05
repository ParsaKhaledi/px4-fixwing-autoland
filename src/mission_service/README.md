# mission_service (ROS 2 package)

The shipped profile `short` takes off and flies the uploaded east-west mission
to a PX4 landing. No loiter and no Offboard. Profile `rl` loiters, waits for
the external RL to take over, forwards the RL's guidance to PX4, and hands the
final approach and flare to PX4's mission landing at the handover gate.
Failsafes cover every RL or PX4 problem. `/rl_landing/reset` is valid in the air.

Run (inside `fwrl/ros_apps`): `ros2 run mission_service mission_node`

| Env | Default | Meaning |
|---|---|---|
| `MISSION_CONFIG` | `/config/mission.yaml` | config file (validated, fails fast with exit code 2) |
| `MISSION_CFG__SECTION__KEY` | – | override any config key |
| `PX4_MAVLINK_URL` | `udpout:px4_sitl:14580` | MAVLink side channel (param read-back, landing-pattern upload) |
| `PX4_PARAMS_FILE` | `/px4_params/gps_only_fw.params` | expected parameters |
| `HEALTH_FILE` | `/tmp/fwrl_health.json` | heartbeat for the Docker healthcheck |
| `LOG_*`, `RUN_ID`, `ARTIFACTS_DIR` | | see docs/config_reference.md |

Outputs in `artifacts/<run_id>/`: `mission_service.log` (JSON lines),
`ground_setup.json`, `transitions.json`. If the log file cannot be opened
the node warns on stderr and keeps running. `ground_setup.json` and
`transitions.json` already ignore a failed write.
