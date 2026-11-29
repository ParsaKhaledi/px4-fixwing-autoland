# ros_apps image

One image for all ROS 2 Python apps (`mission_service`, `fake_rl`, `e2e_grader`).

**Build stage** (`ros:jazzy-ros-base-noble`): colcon-builds `px4_msgs`
(tag `v1.17.0`, which matches the PX4 firmware) and the three packages in `src/`.

**Runtime stage**:
- the install space, `python3-yaml`, `pymavlink==2.4.50` and `ros-jazzy-ros-gz-bridge` (the `clock_bridge` service: Gazebo `/clock` to ROS 2 for `use_sim_time`)
- a non-root user. Compose also sets `user:` to `HOST_UID:HOST_GID` at start, so a prebuilt image (uid 1000) still writes `./artifacts` as the host user. That uid may have no `/etc/passwd` entry; `HOME` is `/tmp` so rclpy can create its log directory
- `FASTDDS_BUILTIN_TRANSPORTS=UDPv4`, because shared memory doesn't work between containers

| File | Purpose |
|---|---|
| `entrypoint.sh` | sources ROS 2 and the overlay, then runs the command |
| `clock_healthcheck.py` | `clock_bridge` healthcheck: healthy once one non-zero `/clock` message reaches ROS 2; the failure reason lands in `docker inspect` `.State.Health.Log` |
| `healthcheck.py` | reads the heartbeat file written by the node (`HEALTH_FILE`) and fails if it is stale or the PX4 link is down |
