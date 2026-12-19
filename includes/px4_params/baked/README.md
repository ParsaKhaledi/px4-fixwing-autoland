# Baked pre-tune PX4 params

Files `s<S>.params` are produced by `scripts.model_scale.bake`: GPS-only base
plus √S airspeeds/TECS/`EKF2_ARSP_THR`/`FW_LND_FL_TIME`, ×S `CA_ROTOR0_PX` and
`FW_LND_FLALT`. Live rate gains are merged by `scripts/run_autotune.sh` (and CI
`scale-bake`). Provenance is `s<S>.gains.provenance.json` (`rate_gains_status`
starts with `live` only after a live Autotune dump). Re-bake keeps those live
gains. `e2e-scaled` copies the live artifact into the bake tree before the
scaled image rebuild. `docker build` does not run Autotune.

Compose with `MODEL_SCALE=<S>` selects `baked/s<S>.params` at runtime when
`PX4_PARAMS_NAME` is still `gps_only_fw.params`. Rebuild `px4_sitl` so the
image overlays the scaled SDF. Fly, re-tune, and stock×S grades:
[../../../docs/model_scale.md](../../../docs/model_scale.md).
