# fake_rl Python package

| Module | ROS? | Purpose |
|---|---|---|
| `brain.py` | no | scenario logic and the guidance law |
| `grading.py` | no | circle fit, tolerances (`E2E_*` env), grade modes integration / nominal / failure |
| `node.py` | rclpy | ROS wrapper of the brain |
| `grader_node.py` | rclpy | ROS wrapper of the grader |
