# Troubleshooting

| Symptom | Check |
|---|---|
| `px4_sitl` never healthy | `docker compose logs px4_sitl`. The healthcheck needs `gz sim` running, `vehicle_status` published and `uxrce_dds_client status` showing "Running, connected". Slow CPU: raise `PX4_START_PERIOD`. |
| uXRCE not connected | the agent container must be healthy; PX4 gets its IP from DNS at start (`UXRCE_DDS_AG_IP` in the logs). Same `ROS_DOMAIN_ID` everywhere. |
| No `/fmu/out/*` topics in ROS 2 | `FASTDDS_BUILTIN_TRANSPORTS=UDPv4` is set in the images (shared memory does not work across containers). Use the `_v1` names for versioned topics. |
| `ABORTED GROUND_SETUP_FAILED` | `artifacts/<run>/ground_setup.json` lists the mismatched params or the mission-upload error (MAVLink UDP 14580). |
| `PREFLIGHT_TIMEOUT:eph` | GPS not converged yet; raise `timeouts.preflight_s`. |
| RL commands rejected | look at `rl_command accepted=false reason=…` in `mission_service.log` and the table in rl_interface.md. Most common: `WRONG_SESSION`, `STALE` (clock or stamp), `OUT_OF_ORDER` (seq reset). |
| Takeover cancelled `OFFBOARD_SWITCH_FAILED` | PX4 refuses Offboard without a stream or a valid position; check `vehicle_command_ack`. |
| Container restarts | `PX4_MAX_RESTARTS` bounds it. The mission resets to IDLE, at most `retries.command_attempts` times. |
| GUI problems | see [gui.md](gui.md). |
| Cleanup | `python3 -m scripts.cleanup --down --artifacts 5 --dry-run` (drop `--dry-run` to act; it only touches this project's resources). |
