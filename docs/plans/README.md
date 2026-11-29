# Plans

Written plans for a change, kept so the reason survives the pull request.
Each plan names its branch, its sources, and the checks the build run must
pass. Once a plan is implemented, the docs it lists become the reference
and the plan stays as the design record. The change itself is the code.
A plan here is not a flight procedure.

| Plan | Status |
|---|---|
| [baylands_offline_world.md](baylands_offline_world.md) | Planned. Bake the Gazebo Baylands world and its Fuel models into `px4_sitl` so it loads offline |
| [ci_artifact_quota.md](ci_artifact_quota.md) | Items 1–5 are in the workflow. Items 6 and 7 are not done |
| [rl_integration_plan.md](rl_integration_plan.md) | v3 text plus a Decisions section. C1–C5 are approved. Brakes are not. The rangefinder and the params change are later |
| [rl_land_spike.md](rl_land_spike.md) | §1.4 harness. Measured on Actions run 46186283773 at speed factor 4: throttle did not taxi, Offboard did not hold through `landed`, ground truth is in the ulog |
| [offboard_flap_fix.md](offboard_flap_fix.md) | Fix the Offboard flap, diagnose ground throttle, and clamp pitch in `rl_gate` to the airframe limits. Committed before that code |
