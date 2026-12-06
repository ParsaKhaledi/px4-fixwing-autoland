# Baked pre-tune PX4 params

Files `s<S>.params` are produced by `scripts.model_scale.bake`: GPS-only base
plus √S airspeeds/TECS and ×S `CA_ROTOR0_PX`. Autotune gains are merged here by
the future headless bake job (not by `docker build`).
