# ros_apps image

One image for all ROS 2 Python apps (`mission_service`, `fake_rl`, `e2e_grader`).

**Build stage** (`ros:jazzy-ros-base-noble`): colcon-builds `px4_msgs`
(tag `v1.17.0`, which matches the PX4 firmware) and the three packages in `src/`.

**Runtime stage**:
- the install space, `python3-yaml` and `pymavlink==2.4.50`
- a non-root user
- `FASTDDS_BUILTIN_TRANSPORTS=UDPv4`, because shared memory doesn't work between containers

| File | Purpose |
|---|---|
| `entrypoint.sh` | sources ROS 2 and the overlay, then runs the command |
| `healthcheck.py` | reads the heartbeat file written by the node (`HEALTH_FILE`) and fails if it is stale or the PX4 link is down |
