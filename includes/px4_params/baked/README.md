# Baked pre-tune PX4 params

Files `s<S>.params` are produced by `scripts.model_scale.bake`: GPS-only base
plus √S airspeeds/TECS/`EKF2_ARSP_THR`/`FW_LND_FL_TIME`, ×S `CA_ROTOR0_PX` and
`FW_LND_FLALT`. Autotune gains are merged by `scripts/run_autotune.sh` (and CI
`scale-bake`); `e2e-scaled` copies that merged file into the bake tree before
the scaled image rebuild. `docker build` does not run Autotune.
