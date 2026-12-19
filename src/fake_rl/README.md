# fake_rl (ROS 2 package, test profile)

A stand-in for the real RL service, used by the contract and e2e tests. It also
contains the SITL grader.

| Entry point | Purpose |
|---|---|
| `fake_rl_node` | follows the handshake and sends commands per `FAKE_RL_SCENARIO` |
| `e2e_grader` | records status and observations, grades the run, writes `grade_<mode>.json`, exits 0 pass / 1 fail / 3 timeout |

At `MODEL_SCALE=1` the short touchdown gates are along/total 60 m and cross
30 m, with 30 m waypoints. `MODEL_SCALE≠1` writes stock×S into
`E2E_TOUCHDOWN_*` and `E2E_WAYPOINT_POS_M`. Home:
[../../docs/model_scale.md](../../docs/model_scale.md).

Scenarios (`fake_rl/brain.py`):

| Scenario | Behaviour | Expected mission reaction |
|---|---|---|
| `nominal` | simple centreline + glide-path guidance | handover at the gate, PX4 landing |
| `silent` | TAKEOVER, never a command | takeover cancelled; RTL after takeover timeout |
| `garbage` | NaN or negative values | all rejected (`BAD_RANGE`) |
| `stale` | stamps 1 s old | all rejected (`STALE`) |
| `too_early` | commands without a handshake | all rejected (`NOT_IN_CONTROL`) |
| `wrong_session` | wrong `session_id` | all rejected (`WRONG_SESSION`) |
| `dropout` | stops after `FAKE_RL_DROPOUT_AFTER_S` | FAILSAFE_LOITER → RTL |
| `abort` | sends ABORT after the delay | FAILSAFE_LOITER → RTL |
| `blip` | short gap, then a new handshake | FAILSAFE_LOITER → re-takeover → landing |

`FAKE_RL_TAKEOVER_DELAY_S` delays the TAKEOVER request, so a loiter orbit is
visible. The nominal e2e runner sets it to 80 s when the environment value is
lower, which is long enough for one 120 m orbit at trim airspeed.
