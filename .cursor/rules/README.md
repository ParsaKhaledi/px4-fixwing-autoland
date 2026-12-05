# Cursor rules

| Rule | When it applies |
|---|---|
| `rl-docs-and-graphify.mdc` | Always. Read RL/docs in order, then Graphify, before mission/RL/sim/reset/e2e work. |
| `graphify.mdc` | Always. Knowledge graph before grepping; mission/RL file map. |
| `px4-upstream-docs.mdc` | Mission service, fake RL, params, PX4/XRCE Docker, related docs. Use `/search-web` against official PX4 / ROS 2 / `px4_msgs` docs before changing flight or bridge behavior. |
