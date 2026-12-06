# Variable MODEL_SCALE (Shape B)

Linear scale `S` enlarges only the Gazebo `rc_cessna`. Mission, pad, and
`NAV_LOITER_RAD` stay at standard runway size.

| Rule | Value |
|---|---|
| Stock span | 1.0 m |
| Cap | span ≤ 5 m ⇒ `S_max = 5` |
| Geometry | length×S, area×S², mass×S³, inertia×S⁵, prop×S |
| Thrust | `motorConstant` for thrust×S³ (T/W const) |
| Pre-tune | `FW_AIRSPD_*` / `FW_T_CLMB|SINK_*` ×√S; `CA_ROTOR0_PX` ×S |
| Autotune | separate pymavlink job; `MAV_CMD_DO_AUTOTUNE_ENABLE` (212); compare 1× vs 4× |

Tooling: `scripts/model_scale/`. Bake outputs under `includes/gz/models/rc_cessna_scaled/`
and `includes/px4_params/baked/`. `docker/px4_sitl/Dockerfile` COPYs those when
`MODEL_SCALE≠1` — no Autotune inside the image build.

CI: unit runs `--dry-dual`; `scale-bake` flies live Autotune; `e2e-scaled` flies
`short` on a scaled image (both non-gating until green). Default gate remains
`e2e` at `S=1`.
