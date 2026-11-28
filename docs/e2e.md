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

GitHub Actions runs `px4_land` on the images built in that workflow. Other
modes are local, or a `workflow_dispatch`. See [ci.md](ci.md).

The e2e runner is [scripts/e2e_runner.py](../scripts/e2e_runner.py). It brings
up the cpu and test profiles, waits for the grader, and stores the grade
under `artifacts/<run_id>/`. Exit 0 is a pass, 1 is a failed grade, 3 is a
timeout. A failed grade is final. Infrastructure failures retry only when
retries are allowed.

`px4_land` grades the baseline: no Offboard, the loiter hold, waypoint
errors, and the touchdown. The accepted run failed the 30 m touchdown check
and that check was left in place. Failure modes grade only the safe
fallback, not the touchdown distance. `rl_land` fails if `nav_state` leaves
OFFBOARD between takeover and the stop (groundspeed under 0.2 m/s held 3 s),
or if the vehicle disarms before that stop. That mode is not the merge gate
until the mission flies it.

Offline, `tests/support/harness.py` closes the loop against a kinematic mock
so the state machine can be tested without SITL.
