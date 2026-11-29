# policies/

Policy artifacts installed into `share/rl_service/policies/`. Each folder holds a
`MANIFEST.json` (schema 1) and the file it describes:

```json
{"schema_version": 1, "name": "...", "version": "...", "kind": "deterministic_baseline | sb3_ppo",
 "artifact": "...", "sha256": "...", "trained": false, "description": "..."}
```

The loader recomputes the sha256 and refuses a mismatch. `sb3_ppo` (learned
weights) needs an approval record listing the same hash: `APPROVED.json`
(`{"approved": [{"sha256": ...}]}`) in the policy folder, or the file named by
`RL_APPROVALS_FILE`.

| Folder | Kind | Trained |
|---|---|---|
| `baseline_v1/` | `deterministic_baseline` | **no**: hand-written guidance law, used to prove the pipeline end to end |
