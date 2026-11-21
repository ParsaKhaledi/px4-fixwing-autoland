# PX4 parameter files

| File | Use |
|---|---|
| `gps_only_fw.params` | **default**: GNSS is the only position/velocity aiding and the height reference; stock baro, mag and airspeed kept for robustness and the wind estimate |
| `gps_only_fw_strict.params` | experimental: also disables baro, mag and airspeed fusion (GNSS + IMU only) |

- Format: `NAME VALUE` per line. `#` starts a comment. `NAME ?` = read back only.
- Select a file with `PX4_PARAMS_NAME`.
- The PX4 entrypoint applies the values at boot through `PX4_PARAM_*`. The mission
  service reads every one back over MAVLink and aborts on a mismatch before arming.
- `NAV_LOITER_RAD` must equal `loiter.radius_m` in mission.yaml (checked).

Each line has a comment that cites the reason. See also
[../../docs/design_decisions.md](../../docs/design_decisions.md).
