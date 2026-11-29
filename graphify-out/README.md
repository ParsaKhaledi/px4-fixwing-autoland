# graphify knowledge graph — px4-fixwing-autoland

Code knowledge graph of px4-fixwing-autoland, built with `graphifyy` 0.9.122
(`pip install graphifyy`). This run is AST only: 1828 nodes, 4073 edges,
111 communities, from commit `bae69a0`. No LLM was used, so communities stay
numbered. Docs, Dockerfiles, and images are not in the graph.

| File | What it is |
|---|---|
| `graph.json` | The graph. Query this. |
| `GRAPH_REPORT.md` | God nodes, communities, and import cycles. Read this first. |
| `graph.html` | Interactive view. Open it in a browser. |

`graphify-out/cache/` is the AST cache. It is gitignored.

Rebuild from the repository root:

```bash
graphify extract . --code-only
graphify cluster-only . --no-label
graphify export html --graph graphify-out/graph.json
```

After a code change, this is enough:

```bash
graphify update .
```

Useful queries:

```bash
graphify query "who sends RTL"
graphify path "MissionStateMachine" "Px4Command"
graphify explain "VehicleSnapshot"
```
