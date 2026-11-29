# rl_service (ROS 2 package, `rl` compose profile)

The RL landing service: the program that sits on the RL side of the
`/rl_landing/*` interface during a real `rl_land` flight. It loads a policy
artifact, verifies its hash, runs the inference loop at 20 Hz of sim time and
streams `RlCommand` to the mission service, which validates every command
(`rl_gate.py`) and forwards it to PX4 in Offboard.

| Entry point | Purpose |
|---|---|
| `rl_service_node` | load the policy (`RL_POLICY_DIR`), handshake (HELLO → TAKEOVER), stream commands until the aircraft is stopped and disarmed |

Environment:

| Variable | Default | Meaning |
|---|---|---|
| `RL_POLICY_DIR` | `share/rl_service/policies/baseline_v1` | policy artifact folder (`MANIFEST.json` + file) |
| `RL_APPROVALS_FILE` | `<policy dir>/APPROVED.json` | approval record needed before any `sb3_ppo` weights are loaded |
| `RL_RATE_HZ` | `20` | inference / command rate (sim time) |

**The packaged policy is a deterministic baseline, not a trained model.** It
is the guidance law from plan §3.1 (glide-path tracking, flare, rollout)
behind the same `Policy` interface a trained PPO would use, so the e2e tests
the whole pipeline: load + hash check → inference loop → `RlCommand` →
`rl_gate` → `FixedWingLongitudinalSetpoint` / lateral setpoint → PX4 → touchdown
→ stop. `sb3_ppo` artifacts are refused unless approved, and even then refused
until the SB3 adapter (on top of `src/rl_agent`) is built. See
[`policies/README.md`](policies/README.md).

Run: `docker compose --profile cpu --profile test --profile rl up --scale fake_rl=0`
with `MISSION_FINAL_MODE=rl_land` and `PX4_PARAMS_NAME=gps_only_fw_rl_land.params`,
or simply `scripts/ci_e2e.sh rl_land` (CI job `e2e-rl`).
