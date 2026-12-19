# PX4 parameter files

| File | Use |
|---|---|
| `gps_only_fw.params` | **default**: GNSS is the only position/velocity aiding and the height reference; stock baro, mag and airspeed kept for robustness and the wind estimate |
| `gps_only_fw_strict.params` | experimental: also disables baro, mag and airspeed fusion (GNSS + IMU only) |
| `gps_only_fw_rl_land.params` | `rl_land` e2e (`e2e-rl` job): same as the default except `COM_DISARM_LAND -1`, so PX4 does not auto-disarm on touchdown while the RL holds Offboard to the stop. A unit test keeps it in sync with the default |
| `baked/s<S>.params` | Pre-tune bake for `MODEL_SCALE=<S>` (√S airspeeds/TECS, ×S placements), plus live Autotune rate gains when provenance says `live`. Produced by `scripts.model_scale.bake` / `run_autotune.sh`. How-to: [../../docs/model_scale.md](../../docs/model_scale.md) |

- Format: `NAME VALUE` per line. `#` starts a comment. `NAME ?` = read back only.
- Select a file with `PX4_PARAMS_NAME`.
- The PX4 entrypoint applies the values at boot through `PX4_PARAM_*`. The mission
  service reads every one back over MAVLink and aborts on a mismatch before arming.
- `NAV_LOITER_RAD` must equal `loiter.radius_m` in mission.yaml (checked).
- These files use the `NAME VALUE` format consumed by the entrypoint, not a
  QGroundControl `.params` file, so PX4's `Tools/migrate_param_file.py` is not
  run on them directly. For v1.18: `EKF2_AGP_CTRL` was renamed to
  `EKF2_AGP0_CTRL` (kept at 0), and `MAN_OVERRIDE_SPD -1` disables the new
  stick-speed RC override that replaced `COM_RC_OVERRIDE` / `COM_RC_STICK_OV`.
  Other names were checked against the v1.18.0 parameter reference.

Each line has a comment that cites the reason. See also
[../../docs/design_decisions.md](../../docs/design_decisions.md).
