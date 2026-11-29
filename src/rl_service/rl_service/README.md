# rl_service/ (Python module)

| File | ROS? | Contents |
|---|---|---|
| `policy.py` | no | `PolicyObservation`, `PolicyAction` and the `Policy` protocol every policy implements |
| `baseline_policy.py` | no | deterministic baseline: phases LEG → FINAL → FLARE → ROLLOUT (forward only from FLARE) |
| `loader.py` | no | reads `MANIFEST.json`, checks sha256, refuses unapproved `sb3_ppo` weights, returns `LoadedPolicy` (`name@sha256:<12>`) |
| `client.py` | no | `RlClient`: HELLO / TAKEOVER handshake, stale-observation skip, inference stats, phase log |
| `node.py` | yes | rclpy wrapper: 20 Hz timer, publishes `RlRequest` / `RlCommand`, writes `artifacts/<RUN_ID>/rl_service.json` |

Everything except `node.py` is unit tested without ROS
(`tests/unit/test_rl_service.py`, `tests/unit/test_rl_land_closed_loop.py`).
