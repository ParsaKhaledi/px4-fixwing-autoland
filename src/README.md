# src/ (ROS 2 workspace packages)

| Package | Type | Purpose |
|---|---|---|
| `rl_landing_interfaces` | ament_cmake (messages) | the RL interface: `RlObservation`, `RlCommand`, `RlStatus`, `RlRequest`, `LandingTarget` |
| `mission_service` | ament_python | the mission: takeoff → loiter → RL handshake → PX4 landing, failsafes |
| `fake_rl` | ament_python | reference / fault-injecting RL client and the SITL grader (test profile) |

`docker/ros_apps/Dockerfile` builds all three with `px4_msgs` v1.17.0.

The core logic in `mission_service/mission_service/{state_machine,rl_gate,config,geo,…}.py`
and `fake_rl/fake_rl/{brain,grading}.py` does not depend on ROS. It is unit tested
without ROS. Only the `node.py`, `px4_bridge.py` and `grader_node.py` modules import `rclpy`.
