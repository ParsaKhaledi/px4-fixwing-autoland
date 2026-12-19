# PX4 parameters and the mission

Parameter files are in [includes/px4_params/](../includes/px4_params/README.md).

| File | Use |
|---|---|
| `gps_only_fw.params` | Default. GNSS is the only position and velocity aid and the height reference. Baro, magnetometer, and airspeed stay on |
| `gps_only_fw_strict.params` | Experimental. Also disables baro, magnetometer, and airspeed fusion |
| `baked/s<S>.params` | `MODEL_SCALE=<S>`: √S airspeeds/TECS, ×S placements, live Autotune rate gains. How-to: [model_scale.md](model_scale.md) |

`PX4_PARAMS_NAME` selects the file. The PX4 entrypoint applies each line
through `PX4_PARAM_*`. The mission service reads every value back over
MAVLink and refuses to arm if one does not match. `NAV_LOITER_RAD` must
equal `loiter.radius_m` (120 m). `RTL_TYPE` is 1, so return mode lands with
the uploaded mission pattern. `FW_LND_USETER` and `FW_LND_ABORT` are 0.
`NAV_ACC_RAD` is not in these files.

The airframe post file
[docker/px4_sitl/4003_gz_rc_cessna.post](../docker/px4_sitl/4003_gz_rc_cessna.post)
re-applies the parameters that airframe 4003 would otherwise overwrite.

Mission geometry is [src/mission_service/config/mission.yaml](../src/mission_service/config/mission.yaml).
The full key list is [config_reference.md](config_reference.md).

The shipped profile is `short`. The gating e2e flies it twice, with
`/rl_landing/reset` between the disarms. That mission is takeoff toward a
point 400 m east, waypoint 1 there at 30 m, waypoint 2 at 1400 m east and
30 m, a 5° final, and `NAV_LAND` about 1743 m east of the home used at
upload. The world is `pad`. `build_short_mission` is the upload.

`demo` (the old `px4_land` path, off unless selected) is:

- takeoff and loiter at 80 m, radius 120 m, centre 500 m north of home
- hold 10 s
- waypoint 1 at 700 m before the touchdown, 40 m
- waypoint 2 at 320 m before the touchdown, 30 m
- RTL, which flies the landing pattern at the target

The demo target is 100 m east of the default SITL home, runway heading 90°.
Moving that point does not move the short flight.
`landing_pattern.py` builds the demo upload: the two waypoints, then
`DO_LAND_START` (frame MISSION), the approach gate, and `NAV_LAND`.
Fixed-wing reach checks ignore the mission item's acceptance radius, so
those items leave param2 at 0. The demo profile returns at `wp2_reach_m` (15 m),
or once the aircraft has passed waypoint 2, or once the mission index moves
past it. The accepted flight used an 80 m threshold and was not re-flown
after that change.

Why the parameters look like this is in [design_decisions.md](design_decisions.md).
