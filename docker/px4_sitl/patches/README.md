# PX4 patches

Patches applied by `docker/px4_sitl/Dockerfile` to the pinned PX4 tag
(v1.17.0) with `git apply`, before `make px4_sitl_default`. Each one is a
backport of an upstream fix, so the image can stay on v1.17 without an
upgrade. Drop a patch when the pinned tag already contains its fix.

| File | Upstream | Why |
|---|---|---|
| `0001-gzsim-preserve-physics-on-speed-factor.patch` | [PX4#27488](https://github.com/PX4/PX4-Autopilot/pull/27488), fixes [PX4#27480](https://github.com/PX4/PX4-Autopilot/issues/27480). Merged after v1.17.0, in v1.18.0. | v1.17.0 `px4-rc.gzsim` sets the speed factor with `set_physics --req "real_time_factor: N"`. Gazebo applies the whole `gz.msgs.Physics`, so gravity and `max_step_size` become 0 whenever `PX4_SIM_SPEED_FACTOR` is set. The IMU still reads -9.81, so PX4 looks healthy while the airframe is weightless. The patch reads `<gravity>` and `<max_step_size>` from the world SDF and sends them with the factor. Only the `set_physics` hunk of the PR is taken. |

The Dockerfile fails the build if the patched script does not contain its
`Preserving physics` log line, so a patch that stops applying is caught at
build time. At run time PX4 prints that line with the gravity and step size it
sent; `scripts/ci_rl_land_spike.sh` copies it into the spike report as
`gz_physics`.

Why a patch and not a world-file `real_time_factor`: the speed would then be
fixed per world file (the stock `default.sdf` would need a copy per factor),
and `PX4_SIM_SPEED_FACTOR` would still call the buggy service if anyone set
it. The patch keeps the documented PX4 knob and mirrors upstream exactly.
