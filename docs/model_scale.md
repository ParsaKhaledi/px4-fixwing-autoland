# Variable MODEL_SCALE (Shape B)

Linear scale `S` enlarges only the Gazebo `rc_cessna`. Mission, pad, and
`NAV_LOITER_RAD` stay at standard runway size.

| Rule | Value |
|---|---|
| Stock span | 1.0 m |
| Cap | span ≤ 5 m ⇒ `S_max = 5` |
| Geometry | length×S, area×S², mass×S³, inertia×S⁵, prop×S |
| Thrust | `motorConstant` for thrust×S³ (T/W const); bake runs a static T/W check |
| Pre-tune | `FW_AIRSPD_*` / `FW_T_*` / `EKF2_ARSP_THR` ×√S; `CA_ROTOR0_PX` + `FW_LND_FLALT` ×S; `FW_LND_FL_TIME` ×√S; thrust×S³ in SDF `motorConstant` |
| Autotune | standalone pymavlink **service**; `MAV_CMD_DO_AUTOTUNE_ENABLE` (212); compare 1× vs 4× |
| Mission EAS | pad/geometry unscaled; `eas_min`/`eas_max` track ×√S via `MISSION_CFG__…EAS_*` so consistency vs `FW_AIRSPD_*` still passes |
| e2e-scaled | `PX4_PARAMS_NAME=baked/s<S>.params` (bind mount must not keep stock `gps_only_fw.params`); along/total grade 70·√S; cross 35 m |

Tooling: `scripts/model_scale/`. Bake outputs under `includes/gz/models/rc_cessna_scaled/`
and `includes/px4_params/baked/`. `docker/px4_sitl/Dockerfile` COPYs those when
`MODEL_SCALE≠1` — no Autotune inside the image build.

## Headless Autotune service (local + CI)

Autotune is **not** CI-only. The same entrypoint runs as compose service
`fw_autotune` (profile `autotune`) and from the host:

| Piece | Role |
|---|---|
| `scripts/model_scale/service.py` | One episode: takeoff → Hold → Autotune → dump JSON |
| `fw_autotune` in `docker/compose.yaml` | Compose one-shot against healthy `px4_sitl` (no `mission_service`) |
| `scripts/run_autotune.sh` | Dual-speed orchestrator (1× then 4×, merge preferred gains) |
| `scripts/ci_scale_bake_live.sh` | Thin CI wrapper that calls `run_autotune.sh` |

### Local: full dual-speed bake

Images must exist (`docker compose build` or pull). Then:

```bash
# optional: bake SDF + pre-tune params first (run_autotune.sh also bakes)
python3 -m scripts.model_scale.bake --scale 3.0

MODEL_SCALE=3.0 scripts/run_autotune.sh
# writes includes/px4_params/baked/s3.params + artifacts/scale-bake/
```

### Local: single episode against a running stack

```bash
# start sim without mission fighting the tune
docker compose --profile cpu up -d micro_xrce_agent px4_sitl clock_bridge

MODEL_SCALE=1.0 AUTOTUNE_OUT=/artifacts/scale-bake/gains.json \
  docker compose --profile autotune run --rm fw_autotune
```

Or on the host (PX4 MAVLink reachable):

```bash
PYTHONPATH=. python3 -m scripts.model_scale.service \
  --scale 1.0 --url udpout:127.0.0.1:14580 --out artifacts/scale-bake/gains.json
```

Env knobs (also in `.env.example`): `MODEL_SCALE`, `AUTOTUNE_MAVLINK_URL`,
`AUTOTUNE_ALT_M`, `AUTOTUNE_TIMEOUT_S`, `AUTOTUNE_OUT`, `AUTOTUNE_MERGE_INTO`.

## CI

Unit runs `ci_scale_bake.sh 5.0 --dry-dual` (still exercises `S_max`). Soft
`scale-bake` runs at **`MODEL_SCALE=3`**. For S>1: Froude airspeed wait, seed
roll/pitch P/I ×S² for amp detect (`FW_AT_AXES=3`, RMAX=15), then **floor**
baked roll/pitch P/I at S=1×S (soft low-RMAX sysid alone landed ~120 m short).
Yaw/FF/TC stay S=1 after dump; roll/pitch P/I floored at S=1×S. Soft
`e2e-scaled` grades along/total at 70·√S (cross 35 m) — see PR soft-limit
table; do not widen further. Soft `scale-bake` / `e2e-scaled` now target
**S_max=5**. Live floored S=3 gains remain in `s3.params`. Default gate
remains `e2e` at `S=1`.

### Autotune progress (MAVLink)

PX4 reports Autotune by re-sending `MAV_CMD_DO_AUTOTUNE_ENABLE` and reading
`COMMAND_ACK`: `IN_PROGRESS` with stage percent, then `ACCEPTED` at 100%. The
runner **filters ACKs by command id 212** and treats `ACCEPTED` with
progress &lt; 100 as not-done (stale arm/takeoff/mode ACKs must not finish the
episode). Completion also requires having seen ≥20% progress (roll stage)
before accepting done — otherwise the bake fails instead of dumping stock
`FW_*` gains.

Prep sets `FW_AT_APPLY=1` (apply after disarm) so SITL skips the in-air
stability test. That parks Autotune in `STATE_WAIT_FOR_DISARM` at **95%**
after “Autotune finished successfully”; PX4 saves gains on disarm. The
runner **force-disarms at ≥95%** and dumps `FW_*` immediately — it does
**not** keep ENABLE-polling for `ACCEPTED`@100%, because COMPLETE→IDLE is
only ~2 s and the next poll would restart Autotune on a falling airframe
(axis timeout → FAIL@0%).

Live episodes seed rate P/I ×`S` when `S>1` (stock 4003 gains are too soft
on an S³-mass / S⁵-inertia plant), wait for altitude and airspeed after
takeoff, enter Hold via `MAV_CMD_DO_REPOSITION` (CHANGE_MODE, same as
mission_service), verify AUTO.LOITER on HEARTBEAT, then settle before
enabling Autotune. PX4 aborts to STATE_FAIL on a mode change or if axes
never converge (axis timeout → verification fail → ACK progress 0%).
Autotune still overwrites the seeded `FW_*R_*` / TCs in the bake.

### GHCR deploy image

Gating `build` / `retain` on `main` still push **`MODEL_SCALE=1`**
`px4_sitl:<sha>` (stock airframe). Scaled deploy is Shape B: bake under
`includes/`, then `Dockerfile` `COPY` when `MODEL_SCALE≠1` during the soft
`e2e-scaled` rebuild. A separate GHCR tag for S≠1 is not retained yet; keep
`S=1` `latest` as the default flight image.

`s1.params` rate gains are from a live dual-speed Autotune
(`s1.gains.provenance.json`). `s3` / `s5` remain interim stock-scaled until
matching live bakes. Provenance: `s1.gains.provenance.json`,
`s3.gains.provenance.json`, `s5.gains.provenance.json`.

`run_autotune.sh` starts `micro_xrce_agent` + `px4_sitl` only (no
`clock_bridge`) and proceeds when Docker health is `healthy` **or** PX4 is
Ready with UDP `:14580` listening (uXRCE-disconnected healthcheck must not
block MAVLink Autotune). `fw_autotune` uses `network_mode: service:px4_sitl`
and `udpout:127.0.0.1:14580` so heartbeats work without cross-bridge UDP.
