# PX4 patches

This folder is reserved for backports applied by `docker/px4_sitl/Dockerfile`
onto the pinned PX4 tag with `git apply`, before `make px4_sitl_default`.

No patches are applied on PX4 v1.18.0. The v1.17 gravity backport
(`0001-gzsim-preserve-physics-on-speed-factor.patch`,
[PX4#27488](https://github.com/PX4/PX4-Autopilot/pull/27488) / [PX4#27480](https://github.com/PX4/PX4-Autopilot/issues/27480))
is upstream in this tag, so `PX4_SIM_SPEED_FACTOR` no longer zeroes Gazebo
gravity and `max_step_size`. Add a new patch here only if a later fix needs
to land before the next PX4 pin bump, and hook `git apply` back into the
Dockerfile (the build should fail if the patch does not apply).
