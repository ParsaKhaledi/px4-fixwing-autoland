# Graphify

[graphify-out/](../graphify-out/README.md) is a knowledge graph of the Python
in this repository, built with `graphifyy` (`pip install graphifyy`). It is
for coding agents and for anyone who wants a map of the call structure
before reading files.

| File | What it is |
|---|---|
| `GRAPH_REPORT.md` | God nodes, communities, and import cycles. Read this first |
| `graph.json` | The graph the query commands search |
| `graph.html` | The same graph in a browser |

The build is AST only. Docs, Dockerfiles, and images are not nodes.
Communities stay numbered because no model was asked to name them.

From the repository root, after a code or doc change that should show up
in the next code query:

```bash
graphify update .
```

That refreshes the code graph and does not call an API. A full rebuild is:

```bash
graphify extract . --code-only
graphify cluster-only . --no-label
graphify export html --graph graphify-out/graph.json
```

Query before searching the tree:

```bash
graphify query "who sends RTL"
graphify path "MissionStateMachine" "Px4Command"
graphify explain "VehicleSnapshot"
```

Agents in a local clone are told the same thing by
[.cursor/rules/graphify.mdc](../.cursor/rules/graphify.mdc),
[AGENTS.md](../AGENTS.md), and [CLAUDE.md](../CLAUDE.md). Install `graphifyy`
first. If `graphify` is not on `PATH`, the report is still readable as a
plain file.

The MVP flow the graph should lead you to is
`src/mission_service/mission_service/state_machine.py`. The RL contract is
[rl_interface.md](rl_interface.md), which is not itself a graph node.
