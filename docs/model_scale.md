# Variable MODEL_SCALE (Shape B)

Linear scale `S` enlarges only the Gazebo `rc_cessna`. Mission, pad, and
`NAV_LOITER_RAD` stay at standard runway size. Default compose keeps
`MODEL_SCALE=1.0` and the stock short flight.

| Rule | Value |
|---|---|
| Stock span | 1.0 m (`wings_collision` Y) |
| Cap | span ≤ 10 m ⇒ `S_max = 10` |
| Geometry | length×S, area×S², mass×S³, inertia×S⁵, prop×S. Joint axis directions stay unit vectors |
| Thrust | `motorConstant` for thrust×S³ (T/W const); bake runs a static T/W check |
| Pre-tune | `FW_AIRSPD_*` / `FW_T_*` / `EKF2_ARSP_THR` / `FW_LND_FL_SINK` / `LNDFW_AIRSPD_MAX` / `LNDFW_VEL_XY_MAX` / `LNDFW_VEL_Z_MAX` ×√S; `CA_ROTOR0_PX` + `FW_LND_FLALT` + `FW_WING_SPAN` + `FW_WING_HEIGHT` ×S; `FW_LND_FL_TIME` ×√S. `FW_T_ALT_TC=2` and `FW_T_SINK_R_SP` raised to the 5° sink at scaled trim, because the unscaled final is short in time and PX4's landing sink cap is otherwise computed from `FW_AIRSPD_MIN` while the aircraft is still fast. SDF contact `max_vel` ×√S and `min_depth` ×S |
| Autotune | standalone pymavlink service; `MAV_CMD_DO_AUTOTUNE_ENABLE` (212); compare 1× vs 4× |
| Mission EAS | pad/geometry unscaled; `eas_min`/`eas_max` track ×√S |
| Pose step | in-flight global-position step `50·√S` m so a late sample at scaled speed is kept; a queued landing-site fix (~1743 m) is still dropped. Home updates stay at 50 m |
| Spatial grades | stock short gates ×S (see table below) |
| Spawn | stock `PX4_GZ_MODEL_POSE` z=0; scaled z=`0.15*(S-1)` so wheel start penetration stays 0.15 m |
| Compose | `MODEL_SCALE=<S>` selects `baked/s<S>.params`; scaled SDF is a `px4_sitl` build arg |

Tooling lives in `scripts/model_scale/`. Bake outputs go under
`includes/gz/models/rc_cessna_scaled/` and `includes/px4_params/baked/`.
`docker/px4_sitl/Dockerfile` copies those files when `MODEL_SCALE≠1`.
Autotune does not run inside the image build.

## Wingspan and landing path

| Vehicle | Wingspan | What the grader uses |
|---|---|---|
| Stock `rc_cessna` | **1.0 m** | S=1 gates: along/total 60 m, cross 30 m, waypoints 30 m |
| `MODEL_SCALE=5` | **5.0 m** | S=5 gates: along/total 300 m, cross 150 m, waypoints 150 m |
| `MODEL_SCALE=10` | **10.0 m** | S=10 gates: along/total 600 m, cross 300 m, waypoints 300 m |

Published 5 m-span fixed-wing UAVs quote landing distances of about 85 m
(Skyeye 5000), about 100 m (Dragonfly V, 5.5 m), and 300 m (Dragonfly 2000
at max takeoff weight). A published 10 m-span fixed-wing UAV (Yitong TP200)
quotes a 300 m landing distance. Sabrewing Rhaegal RG-1 (10 m span) quotes
a 450 m takeoff roll at max payload. A Cessna 172S (11.0 m span) lists a
175 m landing ground roll and 407 m over a 50 ft obstacle. Geometric
similarity keeps T/W constant and stall speed ×√S, so landing roll and turn
radius scale ×S. PX4 v1.18 still flies the 5° mission final (`FW_LND_ANG`)
and flare (`FW_LND_FL_TIME` / `FW_LND_FLALT` / `FW_LND_FL_SINK`).
Stock flare sink is 0.25 m/s. The bake scales it ×√S so the flare target
tracks the scaled approach sink.

The pad `runway_length_m` is 300 m. Stock×S along/total at S=10 is 600 m, so
the grader allows a stop past the pad paint. Mission items and pad size stay
unscaled.

## Spatial gates (stock × S)

`scripts/model_scale/contract.py` (`e2e_grade_bounds`) is the home of these
numbers. `scripts/e2e_runner.py` writes them into the grader env when
`MODEL_SCALE≠1`. Waypoint **altitude** stays 30 m because mission altitude
is unscaled.

| Gate | Formula | S=1 (gating `e2e`) | S=5 | S=10 (`e2e-scaled`) |
|---|---|---|---|---|
| along / total | 60·S m | 60 m | 300 m | **600 m** |
| cross | 30·S m | 30 m | 150 m | **300 m** |
| waypoint position | 30·S m | 30 m | 150 m | **300 m** |
| waypoint altitude | 30 m | 30 m | 30 m | 30 m |

A caller that already exported `E2E_TOUCHDOWN_*` or `E2E_WAYPOINT_POS_M`
keeps those values. Empty keys in `.env` do not lock the runner.

## How to use this

### Users: stock short flight (default)

```bash
cp .env.example .env
scripts/ci_build.sh
docker compose up --abort-on-container-exit --exit-code-from e2e_grader
```

`.env` `MODEL_SCALE=1.0` flies the 1.0 m cessna on `gps_only_fw.params`.
The grader uses 60 / 30 / 60 m and 30 m waypoints.

### Users: live-tuned scaled vehicle

A scaled flight needs a **local rebuild** so `px4_sitl` overlays the scaled
SDF. GHCR `px4_sitl` images stay S=1.

```bash
# S=10: 10.0 m span, live baked/s10.params, grades 600 / 300 / 600 / 300 m
MODEL_SCALE=10 docker compose build px4_sitl mission_service
MODEL_SCALE=10 docker compose up --abort-on-container-exit --exit-code-from e2e_grader
```

`MODEL_SCALE=3` and `MODEL_SCALE=5` use the same two commands with live
`s3.params` or `s5.params`.
`PX4_SIM_SPEED_FACTOR=4` matches CI. Set it to `1` for realtime.

The runner then:

1. Selects `/px4_params/baked/s<S>.params` (compose bind-mounts
   `includes/px4_params`).
2. Scales mission EAS 12/20 by √S so param read-back still matches
   `FW_AIRSPD_*`.
3. Sets along/cross/total and waypoint position to stock × S.

Results land in `artifacts/<RUN_ID>/grade_short.json`. Exit 0 is a pass.

To re-tune before flying:

```bash
MODEL_SCALE=10 scripts/run_autotune.sh
# writes includes/px4_params/baked/s10.params + artifacts/scale-bake/
```

### Users: local copy of CI `e2e-scaled`

```bash
scripts/ci_build.sh
MODEL_SCALE=10 scripts/run_autotune.sh
MODEL_SCALE=10 docker compose build px4_sitl mission_service
MODEL_SCALE=10 scripts/ci_e2e.sh short
```

CI itself runs `scale-bake` then `e2e-scaled` at `MODEL_SCALE=10`. Both jobs
are `continue-on-error`. Gating `e2e` stays S=1.

### Agents

Read this page before changing scale, bake, Autotune, or scaled e2e grades.
Then follow Graphify (`graphify-out/GRAPH_REPORT.md`, then
`graphify query "MODEL_SCALE e2e_grade_bounds"`). Docs are not graph nodes.

Do the work in this order:

1. Confirm `MODEL_SCALE` (default 1). Reject a span above 10 m.
2. Leave mission items, pad size, and `NAV_LOITER_RAD` unscaled.
3. For S≠1, rebuild `px4_sitl` (SDF) and use `baked/s<S>.params` with live
   Autotune provenance. A geometric S=1×S floor is not a delivered tune.
4. Grade a scaled short with `e2e_grade_bounds(S)`: along/total 60·S,
   cross 30·S, waypoints 30·S. Keep S=1 at 60 / 30 / 60 and 30 m.
5. Grade a scaled short with the stock×S table on this page (S=10:
   600 / 300 / 600 m along, cross, total, and 300 m waypoints).
6. After code or doc edits that change the map, run `graphify update .`.

Done when the commands above match the tree, S=1 compose is unchanged, and
a scaled short names the stock×S gates in the grade env.

## Headless Autotune service (local + CI)

Autotune is not CI-only. The same entrypoint runs as compose service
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
python3 -m scripts.model_scale.bake --scale 10.0

MODEL_SCALE=10.0 scripts/run_autotune.sh
# writes includes/px4_params/baked/s10.params + artifacts/scale-bake/
```

### Local: single episode against a running stack

```bash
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

Unit runs `ci_scale_bake.sh 10.0 --dry-dual` (still exercises `S_max`). Soft
`scale-bake` / `e2e-scaled` run at **`MODEL_SCALE=10`**. For S>1: near-trim
√S airspeed wait, Autotune-only `NAV_LOITER_RAD` 120·S, `NPFG_PERIOD`
12·√S, and sysid sweep `FW_AT_SYSID_F0`/`F1` ÷√S (mission loiter stays
120 m), seed roll/pitch P/I ×S² (`FW_AT_AXES=3`;
S=3 RMAX=15, 4≤S<8 RMAX=10, S≥8 RMAX=6), then **floor** baked roll/pitch P/I at S=1×S.
Yaw/FF/TC stay S=1 after dump. Soft bake fails if live Autotune finishes at
neither 1× nor 4×; a 4× miss keeps the live 1× dump, and a 1× miss keeps
the live 4× dump. Soft `e2e-scaled` grades the stock×S table above. Live
floored S=3 and S=5 gains remain in `s3.params` and `s5.params`. Default gate remains `e2e` at
`S=1`.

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

Live episodes seed rate P/I ×S² (P capped at 3.5; stock 4003
gains are too soft on an S³-mass / S⁵-inertia plant). S≥4 climbs at least
30·√S even when compose still defaults `AUTOTUNE_ALT_M=30`. Wait for
altitude and near-trim √S airspeed after takeoff, enter
Hold via `MAV_CMD_DO_REPOSITION` (CHANGE_MODE, same as mission_service),
verify AUTO.LOITER on HEARTBEAT, then settle before enabling Autotune.
Takeoff aims `MAV_CMD_NAV_TAKEOFF` at the current lat/lon: `0,0` is a
finite waypoint and PX4 v1.18 would fly toward Null Island. For S>1 the
runner then sends `MAV_CMD_DO_ORBIT` with radius 120·S. PX4 v1.18 FW
`DO_REPOSITION` does not refresh a loiter radius left at the 120 m boot
default, and a 120 m circle at √S trim exceeds `FW_R_LIM`. Settle aborts
if relative altitude falls below 45% of the airborne height.
PX4 starts Autotune with `MAV_CMD_DO_AUTOTUNE_ENABLE` (212) in Hold
([v1.18 Autotune](https://docs.px4.io/v1.18/en/config/autotune_fw)). The
sine-sweep amp target is 75% of `FW_R_RMAX` / `FW_P_RMAX_*`. PX4 aborts
to STATE_FAIL on a mode change or if axes never converge (axis timeout →
verification fail → ACK progress 0%). Autotune still overwrites the seeded
`FW_*R_*` / TCs in the bake.

### GHCR deploy image

Gating `build` / `retain` on `main` still push **`MODEL_SCALE=1`**
`px4_sitl:<sha>` (stock airframe). Scaled deploy is Shape B: bake under
`includes/`, then `Dockerfile` `COPY` when `MODEL_SCALE≠1` during the soft
`e2e-scaled` rebuild. A separate GHCR tag for S≠1 is not retained yet; keep
`S=1` `latest` as the default flight image.

`s1.params`, `s3.params`, and `s5.params` rate gains are from live Autotune
(`s1.gains.provenance.json`, `s3.gains.provenance.json`,
`s5.gains.provenance.json`). Local S=5 Autotune at `PX4_SIM_SPEED_FACTOR=4`
finished; local 1× failed at pitch (`max_seen=40%`). Provenance
`rate_gains_status` is `live_4x`. `s10.params` is live only after a
matching `s10.gains.provenance.json` dump.

`run_autotune.sh` starts `micro_xrce_agent` + `px4_sitl` only (no
`clock_bridge`) and proceeds when Docker health is `healthy` **or** PX4 is
Ready with UDP `:14580` listening (uXRCE-disconnected healthcheck must not
block MAVLink Autotune). `fw_autotune` uses `network_mode: service:px4_sitl`
and `udpout:127.0.0.1:14580` so heartbeats work without cross-bridge UDP.
