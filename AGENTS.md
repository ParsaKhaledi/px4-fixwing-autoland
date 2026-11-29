# Agents

This applies in a local clone as well as in CI. Install the graph tool once
with `pip install graphifyy`. The human-facing notes are `docs/graphify.md`.

Read `graphify-out/GRAPH_REPORT.md` before exploring this repository. Then
query `graphify-out/graph.json` before grepping:

```bash
graphify query "<question>"
graphify path "<A>" "<B>"
graphify explain "<concept>"
```

After code changes, regenerate from the repository root with `graphify update .`
(AST only, no API). A full rebuild is `graphify extract . --code-only`, then
`graphify cluster-only . --no-label`, then
`graphify export html --graph graphify-out/graph.json`.

The graph is code only. Docs are not nodes. If `graphify` is not installed,
read `GRAPH_REPORT.md` anyway, then open the files it names.

- MVP flow: `src/mission_service/mission_service/state_machine.py`. Take off,
  loiter 10 s, waypoint 1 (~700 m, 40 m), waypoint 2 (~320 m, 30 m), log RL
  commands on that leg without flying them, then RTL and the PX4 landing.
  The accepted flight (`20261121T185816Z`) used an 80 m trigger. The source
  `wp2_reach_m` of 15 m was not re-flown.
- Landing items: `landing_pattern.py` and `src/mission_service/config/mission.yaml`.
- ROS node and the RL listener: `src/mission_service/mission_service/node.py`.
- RL I/O contract: `docs/rl_interface.md`. Messages:
  `src/rl_landing_interfaces/msg/`. Fake RL and grader: `src/fake_rl/`.
- Commands and snapshots: `src/mission_service/mission_service/model.py`.
- RL core (not yet wired into the mission): `src/rl_agent/`. Extracted
  from `rl_agent.zip` (commit `46703f7`, deleted in the extract commit).
  C1–C5 are in that package: gym config, two-point reference path,
  map-once, `TouchdownEnv`, and the `path_end` terminal. The plan is
  `docs/plans/rl_integration_plan.md`. The §1.4 harness is
  `scripts/rl_land_spike.py`; `docs/plans/rl_land_spike.md` says whether
  a given machine actually flew it. Nominal RL landing, once the mission
  flies it, must stay in PX4 Offboard from WP1 takeover until the aircraft
  is stopped (groundspeed under 0.2 m/s, held). Only an RL-failure
  fallback may leave Offboard. `fake_rl.grading` mode `rl_land` fails a
  flight that leaves, including before groundspeed stays under 0.5 m/s
  for 3 s. Pitch commands are trained inside the airframe boxes
  (global −15° to +30°, FINAL −15° to +15°, flare and ground +2.5° to
  +15°, 10°/s) and `rl_gate` clamps the same boxes again. The mission
  still logs RL commands on the WP1–WP2 leg and does not fly the full
  RL landing.

When changing mission or SITL behavior, follow
`.cursor/rules/px4-upstream-docs.mdc`: run `/search-web` against
`docs.px4.io` (prefer the v1.18 guide) and `PX4/px4_msgs` before inventing
modes, topics, or message fields.
