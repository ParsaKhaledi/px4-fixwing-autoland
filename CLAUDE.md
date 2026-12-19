# Claude

Same instructions as [AGENTS.md](AGENTS.md). They apply in a local clone.

**Mandatory:** before mission/RL/sim/reset/e2e work, follow
[`.cursor/rules/rl-docs-and-graphify.mdc`](.cursor/rules/rl-docs-and-graphify.mdc):
read the RL docs in order (`rl_mission_and_training_guide` → `rl_interface` →
`rl_simulation_connection` → `architecture`, then e2e/testing/ci as needed),
then Graphify (`GRAPH_REPORT` + query before grep). No in-tree trained policy;
offline train, then `/rl_landing/*` + `/rl_landing/reset`.

Read `graphify-out/GRAPH_REPORT.md` first. Query the graph before grepping
(`graphify query`, `graphify path`, `graphify explain`). After code changes
run `graphify update .` from the repository root. Install with
`pip install graphifyy` if the command is missing. Humans: [docs/graphify.md](docs/graphify.md).

The shipped flight is profile `short` in `src/mission_service/mission_service/state_machine.py` (takeoff, two east waypoints, 5° final; `demo` still loiters then RTL; `rl` is Offboard). The
RL I/O contract is `docs/rl_interface.md`. The RL core package is
`src/rl_agent/` (C1–C5). Nominal RL landing must stay in Offboard from WP1
takeover until stopped; `rl_land` grading fails if `nav_state` leaves.
The integration plan is `docs/plans/rl_integration_plan.md`. Mission/SITL changes:
`.cursor/rules/px4-upstream-docs.mdc` (`/search-web` → PX4 / px4_msgs docs).
`MODEL_SCALE`: read the how-to in `docs/model_scale.md` before changing scale,
bake, Autotune, or a scaled short grade (Shape B; Autotune outside docker
build; scaled short grades stock×S).
