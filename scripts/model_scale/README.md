# Model scale bake

Shape B tooling for variable `MODEL_SCALE` (see the project plan
`variable-model-scale-autotune`).

| Module | Role |
|---|---|
| `contract.py` | `S` validation (`S_max=5`), geometric factors |
| `sdf.py` | Scale Gazebo SDF text |
| `param_bake.py` | Merge GPS-only params with √S airspeed/TECS and ×S placements |
| `gain_compare.py` | Prefer 4× Autotune bake when gains match 1× within tolerance |
| `autotune_runner.py` | Fake/live Autotune: takeoff→Hold→`MAV_CMD_DO_AUTOTUNE_ENABLE`→dump; dual-speed bake |
| `bake.py` | CLI: write `includes/gz/models/rc_cessna_scaled/s<S>/` and `includes/px4_params/baked/s<S>.params` |

```bash
python3 -m scripts.model_scale.bake --scale 2.0
scripts/ci_scale_bake.sh 2.0 --dry-dual
# after images exist:
MODEL_SCALE=1 scripts/ci_scale_bake_live.sh
```

Locked rules: span ≤ 5 m (`S_max=5`); mission/pad/loiter **not** scaled; Autotune never inside `docker build`.
