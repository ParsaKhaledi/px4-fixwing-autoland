# Scaled `rc_cessna` SDF outputs

One subdirectory per `MODEL_SCALE` tag (`s1`, `s2`, …) from
`python3 -m scripts.model_scale.bake`. The `px4_sitl` Dockerfile overlays
`model.sdf` onto the stock model path when `MODEL_SCALE != 1`. Stock span is
1.0 m; S=10 is 10.0 m. Fly and grade a scaled airframe with the how-to in
[../../../../docs/model_scale.md](../../../../docs/model_scale.md).
