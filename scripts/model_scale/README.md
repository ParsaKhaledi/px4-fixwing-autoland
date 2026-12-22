# Model scale bake

Shape B tooling for variable `MODEL_SCALE` (see the project plan
`variable-model-scale-autotune`).

| Module | Role |
|---|---|
| `contract.py` | `S` validation (`S_max=10`), geometric factors, `e2e_grade_bounds` (stock×S short gates) |
| `sdf.py` | Scale Gazebo SDF text, including contact `max_vel` ×√S and `min_depth` ×S |
| `param_bake.py` | Merge GPS-only params with √S airspeed/TECS/flare sink/land-detector speeds, ×S placements, and when `S≠1` `FW_T_ALT_TC=2` plus a 5° sink cap at scaled trim |
| `gain_compare.py` | Prefer 4× Autotune bake when gains match 1× within tolerance |
| `autotune_runner.py` | Fake/live Autotune: takeoff→Hold→`MAV_CMD_DO_AUTOTUNE_ENABLE`→dump; dual-speed bake |
| `service.py` | Compose/local service entry (`fw_autotune`); one episode + optional param merge |
| `bake.py` | CLI: write `includes/gz/models/rc_cessna_scaled/s<S>/` and `includes/px4_params/baked/s<S>.params` |

```bash
python3 -m scripts.model_scale.bake --scale 2.0
scripts/ci_scale_bake.sh 2.0 --dry-dual
# after images exist (local or CI — same path):
MODEL_SCALE=1 scripts/run_autotune.sh
docker compose --profile autotune run --rm fw_autotune
# fly the live-tuned S=10 vehicle (rebuild for the scaled SDF):
MODEL_SCALE=10 docker compose build px4_sitl mission_service
MODEL_SCALE=10 docker compose up --abort-on-container-exit --exit-code-from e2e_grader
```

Locked rules: span ≤ 10 m (`S_max=10`); mission/pad/loiter stay unscaled; Autotune never inside `docker build`.
Scaled short grades are stock×S. How-to for users and agents:
[docs/model_scale.md](../../docs/model_scale.md).