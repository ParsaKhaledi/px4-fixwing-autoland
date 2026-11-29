# mission_service Python package

| Module | ROS? | Purpose |
|---|---|---|
| `config.py` | no | dataclass config, env overrides, full validation (`ConfigError`) |
| `model.py` | no | states, PX4 constants, snapshot / command / action types |
| `state_machine.py` | no | the mission state machine (`step(snapshot, requests, commands) -> actions`) |
| `rl_gate.py` | no | RL command validation and clamping, reject reasons |
| `observation.py` | no | builds the RL observation (runway frame etc.) |
| `geo.py` | no | PX4 local projection, runway frame, angle helpers |
| `landing_pattern.py` | no | DO_LAND_START / waypoint / NAV_LAND items |
| `px4_params.py` | no | params file parsing, read-back comparison, consistency checks |
| `topics.py` | no | topic names (PX4 `_v1` versioned topics) |
| `logging_setup.py` | no | structured logging (JSON/kv, run id, toggles, artifacts) |
| `sim_time.py` | rclpy (lazy) | `USE_SIM_TIME` switch: `use_sim_time` parameter override shared by every node |
| `health.py` | no | heartbeat file for the healthcheck |
| `mavlink_link.py` | pymavlink (lazy) | param read-back, mission upload |
| `px4_bridge.py` | px4_msgs | conversions between px4_msgs and the pure types |
| `node.py` | rclpy | ROS node: subscriptions, timers, publishers, ground-setup thread |
