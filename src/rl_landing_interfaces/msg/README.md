# msg/

| Message | Topic | Direction |
|---|---|---|
| `LandingTarget.msg` | `/rl_landing/landing_target` | mission → RL (latched) |
| `RlStatus.msg` | `/rl_landing/status` | mission → RL, 2 Hz |
| `RlObservation.msg` | `/rl_landing/observation` | mission → RL, 20 Hz |
| `RlRequest.msg` | `/rl_landing/request` | RL → mission |
| `RlCommand.msg` | `/rl_landing/command` | RL → mission, 10–20 Hz |

Every field is commented with its unit and frame.
