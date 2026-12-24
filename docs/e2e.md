# Tests and end-to-end runs

[tests/](../tests/README.md) has four layers. How to run them, and what was
actually executed, is [testing.md](testing.md). The map from components to
tests is [coverage.md](coverage.md).

| Folder | Marker | Needs |
|---|---|---|
| `tests/unit/` | `unit`, `contract` | Python only |
| `tests/integration/` | `integration` | Docker and `RUN_SITL=1` |
| `tests/e2e/` | `e2e` | Docker and `RUN_SITL=1` |
| `tests/support/` | none | kinematic PX4 mock used by the unit tests |

GitHub Actions runs `short` (job `e2e`) and `rl_land` (job `e2e-rl`,
non-gating for now) on the images built in that workflow. `px4_land` (the
demo loiter-and-RTL flight) and the other modes are a `workflow_dispatch`,
or local. See [ci.md](ci.md).

The e2e runner is [scripts/e2e_runner.py](../scripts/e2e_runner.py). It brings
up the cpu and test profiles, waits for the grader, and stores the grade
under `artifacts/<run_id>/`. Exit 0 is a pass, 1 is a failed grade, 3 is a
timeout. A failed grade is final. Infrastructure failures retry only when
retries are allowed. CI still uses that path (`scripts/ci_e2e.sh`).

Locally, the same short dual-flight is the default Compose up: `.env.example`
sets `COMPOSE_PROFILES=cpu,e2e` (grader without `fake_rl`), `E2E_MODE=short`,
and `PX4_SIM_SPEED_FACTOR=4`. Compose cannot put `--exit-code-from` in YAML, so:

```bash
docker compose up --abort-on-container-exit --exit-code-from e2e_grader
```

`short` is the gating flight, and it is flown twice. The first flight runs
through to `DISARMED`. The grader then calls `/rl_landing/reset` and waits
for `ready` (60 s of wall time; shutdown is under a second, then the new
PX4 has to pass preflight). The second flight is the same mission
again. Each flight is graded on its own:
`TAKEOFF → APPROACH → LANDED → DISARMED`, with no loiter, no failsafe and
no Offboard. At `MODEL_SCALE=1` the short uses the stock spatial gates:
along/total 60 m, cross 30 m, waypoint position 30 m (altitude 30 m). A
scaled short (`e2e-scaled`, `MODEL_SCALE=S`) multiplies those four spatial
gates by S. S=10 is 600 / 300 / 600 m and 300 m waypoints. Waypoint
altitude stays 30 m. The formula and the compose how-to are in
[model_scale.md](model_scale.md). Sim time from `TAKEOFF` to `DISARMED` must be at most
150 s on each flight. The achieved speed factor (sim span / wall span) is
recorded for each flight and does not pass or fail the run. The reset
service still accepts a call in the air; this job calls it between the
two completed flights.

`px4_land` grades the demo: no Offboard, the loiter hold, waypoint
errors, and the touchdown. The accepted run failed the 30 m touchdown check
and that check was left in place. Failure modes grade only the safe
fallback, not the touchdown distance. `rl_land` fails if `nav_state` leaves
OFFBOARD between takeover and the stop (groundspeed under 0.2 m/s held 3 s),
or if the vehicle disarms before that stop. RL modes set `profile=rl` and
`PX4_GZ_WORLD=demo`. The demo dispatch sets `profile=demo` and the demo world.

## The RL end-to-end test (`rl_land`, CI job `e2e-rl`)

`scripts/ci_e2e.sh rl_land` flies the RL code path, not PX4's own landing:

1. Compose adds the `rl` profile and scales `fake_rl` to 0, so the only RL
   client is `rl_service` ([src/rl_service](../src/rl_service/README.md)).
   The mission runs `profile: rl` and `final_mode: rl_land`, and PX4
   gets `gps_only_fw_rl_land.params` (`COM_DISARM_LAND -1`, no auto-disarm on
   touchdown).
2. **Model loading.** `rl_service` reads `policies/baseline_v1/MANIFEST.json`,
   checks the sha256 and announces `rl_name = baseline_v1@sha256:<12>`. A load
   or hash failure exits 2 and fails the run. Unapproved PPO weights are
   refused.
3. Takeoff, cruise, loiter (mission). At loiter capture the mission offers
   control; `rl_service` sends TAKEOVER and the mission switches PX4 to
   Offboard.
4. **Inference loop.** At 20 Hz of sim time the policy turns each
   `RlObservation` into an `RlCommand`: approach leg via WP1, final, flare
   (direct pitch, throttle 0), rollout.
5. **Outputs into PX4.** `rl_gate` validates and clamps every command; the
   mission forwards it as `FixedWingLateralSetpoint` +
   `FixedWingLongitudinalSetpoint` (`pitch_direct`, `throttle_direct` in flare
   and rollout).
6. **Touchdown.** On PX4's landed flag the state becomes `RL_ROLLOUT`; the RL
   keeps Offboard through the ground roll. After 5 s under 0.2 m/s the
   mission disarms (`DISARMED`).
7. **Grade** (`fake_rl/grading.py`, `rl_land`): Offboard held from takeover to
   the stop and no early disarm, policy hash announced, ≥10 Hz commands in the
   Offboard window, ≥100 accepted and ≤5 % rejected, direct pitch and
   throttle seen on `/fmu/in/fixed_wing_longitudinal_setpoint`, the state
   sequence `RL_GUIDED_APPROACH → RL_ROLLOUT → DISARMED`, no failsafe, and the
   stop point within 60 m along / 30 m cross of the touchdown target.

The policy is a **deterministic baseline**, not a trained model: the test
proves the pipeline a trained policy will use, not that RL learned to land.
The offline twin is `tests/unit/test_rl_land_closed_loop.py` (same policy,
gate and state machine against the kinematic mock).

Offline, `tests/support/harness.py` closes the loop against a kinematic mock
so the state machine can be tested without SITL.
