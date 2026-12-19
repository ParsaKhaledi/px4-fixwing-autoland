# Scaled `rc_cessna` SDF outputs

One subdirectory per `MODEL_SCALE` tag (`s1`, `s2`, …) from
`python3 -m scripts.model_scale.bake`. The `px4_sitl` Dockerfile overlays
`model.sdf` onto the stock model path when `MODEL_SCALE != 1`.
