# Troubleshooting

| Symptom | Check |
|---|---|
| `px4_sitl` never healthy | `docker compose logs px4_sitl`. The healthcheck needs `gz sim` running, `vehicle_status` published and `uxrce_dds_client status` showing "Running, connected". Slow CPU: raise `PX4_START_PERIOD`. |
| uXRCE not connected | the agent container must be healthy; PX4 gets its IP from DNS at start (`UXRCE_DDS_AG_IP` in the logs). Same `ROS_DOMAIN_ID` everywhere. If `tcpdump` shows the client's UDP on the Docker bridge but not on the agent veth, `iptables-legacy` FORWARD is DROP while Docker's nft rules accept the bridge: `sudo iptables-legacy -P FORWARD ACCEPT`. |
| No `/fmu/out/*` topics in ROS 2 | `FASTDDS_BUILTIN_TRANSPORTS=UDPv4` is set in the images (shared memory does not work across containers). Use the `_v1` names for versioned topics. |
| `ABORTED GROUND_SETUP_FAILED` | `artifacts/<run>/ground_setup.json` lists the mismatched params or the mission-upload error (MAVLink UDP 14580). `FW_LND_ANG` / `NAV_DLL_ACT` staying at the airframe values (8 and 2) means `4003_gz_rc_cessna.post` did not run. `home altitude unknown` means the MAVLink `HOME_POSITION` request got no reply. |
| `PREFLIGHT_TIMEOUT:eph` | GPS not converged yet; raise `timeouts.preflight_s`. |
| RL commands rejected | look at `rl_command accepted=false reason=…` in `mission_service.log` and the table in rl_interface.md. Most common: `WRONG_SESSION`, `STALE` (clock or stamp), `OUT_OF_ORDER` (seq reset). |
| Takeover cancelled `OFFBOARD_SWITCH_FAILED` | PX4 refuses Offboard without a stream or a valid position; check `vehicle_command_ack`. |
| Dive to the ground right after takeoff, TECS `altitude_reference` near 0 while `altitude_sp` is hundreds of metres | `PX4_HOME_ALT` is a high-elevation origin. v1.17 does not reset TECS when that origin is applied. Keep `PX4_HOME_ALT=0`. |
| `Holding at N m above landing waypoint` and the mode flips between Mission and Loiter | landing abort. `FW_LND_USETER` must be 0 and `FW_LND_ABORT` 0 on this rangefinder-less vehicle; the firmware defaults (1 and 3) abort when `dist_bottom` is never valid. |
| Container restarts | `PX4_MAX_RESTARTS` bounds it. The mission resets to IDLE, at most `retries.command_attempts` times. |
| `PermissionError` on `/artifacts/<run>/mission_service.log`, grader never starts (`e2e_grader_missing`) | The directory was created by a different uid than the container. `scripts/run.sh` and `scripts/ci_e2e.sh` set `HOST_UID`/`HOST_GID` from `id`, and the ROS services run as that user. A hand-copied `.env` with `HOST_UID=1000` on a uid 1001 machine (GitHub-hosted runners) is the usual cause. If the log file still cannot be opened, the node warns on stderr and keeps running. `px4_sitl` stays on the image uid; its ulog copy is best-effort. `fake_rl` does not write under `/artifacts`. |
| `Failed to create log directory '//.ros/log'` and `mission_service` exits at `rclpy.init` | The container user has no passwd entry, so `HOME` is empty. The ROS services set `HOME=/tmp`, and `docker/ros_apps/entrypoint.sh` falls back to `/tmp` when `HOME` is missing or not writable. |
| GUI problems | see [gui.md](gui.md). |
| Missing model, or a Fuel download / timeout while loading `baylands` | The world must use `model://baylands` and `model://coast_water`, and `/opt/gz_models` must contain both (image built with `GZ_BAYLANDS=1`). `GZ_FUEL_CACHE_PATH` (`/tmp/gz_fuel`) staying empty means nothing was fetched. Rebuild `px4_sitl` if that directory is missing. |
| GHCR push or delete returns 403 | Settings → Actions → General → Workflow permissions → Read and write. If it still fails, the package's Manage Actions access must grant this repository Write. See [ci.md](ci.md). |
| Cleanup | `python3 -m scripts.cleanup --down --artifacts 5 --dry-run` (drop `--dry-run` to act; it only touches this project's resources). |
