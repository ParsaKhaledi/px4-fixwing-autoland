# Stock `rc_cessna` SDF (bake input)

`model.sdf` is the upstream PX4-gazebo-models Cessna used as the **unscaled**
input to `scripts.model_scale.bake`. Meshes stay in the `px4_sitl` image under
`/px4/Tools/simulation/gz/models/rc_cessna/meshes/`; this tree only vendors the
SDF so CI can bake without cloning PX4.

- Source: https://github.com/PX4/PX4-gazebo-models/blob/main/models/rc_cessna/model.sdf
- Stock wingspan (wings collision Y): **1.0 m** → `S_max = 10` (span ≤ 10 m)
- Scaled output: `includes/gz/models/rc_cessna_scaled/` (from the bake script)
