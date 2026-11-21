# Claude

Same instructions as [AGENTS.md](AGENTS.md).

Read `graphify-out/GRAPH_REPORT.md` first. Query the graph before grepping
(`graphify query`, `graphify path`, `graphify explain`). After code changes
run `graphify update .` from the repository root.

The MVP flow is `src/mission_service/mission_service/state_machine.py`. The
RL I/O contract is `docs/rl_interface.md`.
