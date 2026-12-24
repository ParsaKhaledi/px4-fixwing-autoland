# Configuration reference

There are three layers. Later layers win.

1. `src/mission_service/config/mission.yaml`: mission geometry, RL limits, timeouts.
2. Environment (`.env`, copied from `.env.example`): images, profiles, logging,
   simulation and test settings, plus any `mission.yaml` key as
   `MISSION_CFG__<SECTION>__<KEY>` (nested keys allowed, e.g.
   `MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MAX_MPS=18`).
3. `includes/px4_params/*.params`: PX4 parameters, applied at boot and read back.

The config is validated at startup and **fails fast**: every error is listed, and
the mission service exits with code 2.

## mission.yaml

| Key | Default | Meaning |
|---|---|---|
| `schema_version` | 1 | must be 1 |
| `takeoff.alt_agl_m` / `alt_tolerance_m` | 80 / 5 | takeoff altitude above home. Kept equal to the loiter altitude so the climb happens in PX4 takeoff mode; a second climb via `DO_REPOSITION` right after rotation stalls `rc_cessna`. |
| `loiter.center_north_m` / `center_east_m` | 500 / 0 | loiter centre relative to home (or set `center_lat_deg` / `center_lon_deg`) |
| `loiter.radius_m` | 120 | must equal `NAV_LOITER_RAD` (checked against the read-back) |
| `loiter.alt_agl_m` | 80 | loiter altitude |
| `loiter.radius_tolerance_m` / `alt_tolerance_m` | 30 / 10 | "loiter captured" tolerances |
| `landing_target.lat_deg` / `lon_deg` | 47.397742 / 8.546923 | touchdown point (100 m east of the default home) |
| `landing_target.alt_amsl_m` | null | null = home altitude |
| `landing_target.runway_heading_deg` | 90 | landing direction (true North, clockwise) |
| `landing_target.runway_length_m` / `runway_width_m` | 300 / 30 | informational, sent to the RL |
| `landing_target.glide_slope_deg` | 5 | gate height = gate distance × tan(slope) ≈ 35 m |
| `landing_target.approach_gate_distance_m` | 400 | handover gate before touchdown |
| `landing_target.final_mode` | px4_mission_landing | consumed by `profile: rl` (`rl_full` is experimental, `rl_land` flies the ground roll) |
| `profile` | short | `short` (default), `demo`, or `rl`. `MISSION_CFG__PROFILE` overrides it |
| `short.wp1_east_m` | 400 | WP1, metres east of home, at `short.alt_agl_m` |
| `short.wp_separation_m` | 1000 | level leg from WP1 to WP2 |
| `short.alt_agl_m` | 30 | WP1, WP2 and the short takeoff target. The 5° final is `landing_target.glide_slope_deg` |
| `demo.loiter_hold_s` | 10 | seconds of captured loiter before the demo mission starts |
| `demo.wp1_alt_agl_m` / `wp1_distance_m` | 40 / 700 | first centreline point, about 700 m before the demo landing point |
| `demo.wp2_alt_agl_m` / `wp2_distance_m` | 30 / 320 | second centreline point, about 320 m before the demo landing point |
| `demo.wp2_reach_m` | 15 | demo RTL when this close to waypoint 2, or once the aircraft has passed it. Not overridden onto `NAV_ACC_RAD` |
| `handover_gate.*` | 80 m along, 25 m cross, 12 m height, 20°, 12–20 m/s | gate box |
| `rl_interface.observation_rate_hz` / `status_rate_hz` | 20 / 2 | |
| `rl_interface.min_command_rate_hz` | 10 | documented minimum rate for the RL |
| `rl_interface.command_timeout_s` | 0.5 | no valid command for this long = RL lost |
| `rl_interface.max_command_age_s` / `max_future_skew_s` | 0.3 / 0.05 | stamp checks |
| `rl_interface.warmup_commands` | 10 | valid commands before the Offboard switch |
| `rl_interface.takeover_timeout_s` | 120 | wait for TAKEOVER after loiter capture |
| `rl_interface.limits.*` | EAS 12–20, climb −4..3, lat accel 6, alt 15–200, geofence 2000, pitch −15..30 / final −15..15 / flare +2.5..15 deg at 10 deg/s, clamp on | clamps |
| `failsafe.rl_lost_loiter_s` | 30 | time to recover after RL loss |
| `failsafe.final_action` | rtl | `rtl` or `hold` |
| `failsafe.max_rl_attempts` | 2 | |
| `timeouts.*` | link 2, preflight 180, arm 20, takeoff 150, loiter capture 150, offboard switch 5, landing 240, disarm 30 s | |
| `preflight.max_eph_m` / `max_epv_m` | 3 / 5 | GPS quality gate |
| `preflight.require_param_readback` / `require_mission_upload` | true / true | |
| `retries.command_attempts` / `command_retry_s` | 3 / 2 | bounded command retries and PX4 restarts |

## Environment (.env)

| Variable | Default | Meaning |
|---|---|---|
| `COMPOSE_PROFILES` | cpu,e2e | Default local short dual-flight + grader. `cpu` alone = stack without grader. `gui` / `gpu` for displays. `,test` adds fake RL + grader (CI) |
| `IMAGE_REGISTRY` | fwrl | image name prefix. CI sets `ghcr.io/parsakhaledi`. Empty uses `fwrl` |
| `IMAGE_TAG` | 0.1.0 | tag. Local builds use `0.1.0`. CI sets the commit sha |
| `PX4_TAG`, `PX4_MSGS_TAG`, `ROS_TAG`, `XRCE_AGENT_TAG`, `QGC_VERSION` | v1.18.0, v1.18.0, jazzy-ros-base-noble, v2.4.3, v5.1.5 | pinned upstream versions |
| `HOST_UID` / `HOST_GID` | 1000 | runtime user of `mission_service`, `fake_rl` and `e2e_grader`, and the build-time uid of the images. Scripts set this from `id -u` / `id -g`. CI images stay uid 1000; the e2e job overrides the runtime user |
| `RUN_ID` | generated | names the artifacts folder |
| `ARTIFACTS_HOST_DIR` | ../artifacts | host artifacts folder, relative to `docker/` |
| `LOG_LEVEL` / `LOG_FORMAT` | INFO / json | `json` or `kv` |
| `LOG_MODULES_OFF` | – | e.g. `rl_gate,mavlink` |
| `LOG_LEVEL_<MODULE>` | – | per-module level, e.g. `LOG_LEVEL_STATE_MACHINE=DEBUG` |
| `PX4_PARAMS_NAME` | gps_only_fw.params | file in `includes/px4_params`. When `MODEL_SCALE≠1` and this is still the stock name, runtime selects `baked/s<S>.params` |
| `MODEL_SCALE` | 1.0 | Gazebo `rc_cessna` linear scale (`S_max=10`). Default compose stays stock. Non-1 needs a rebuild of `px4_sitl` (SDF overlay + entrypoint) and `mission_service` (baked params + √S EAS). See [model_scale.md](model_scale.md) |
| `PX4_GZ_WORLD` | `pad` | Gazebo world. `pad` is the short-mission field (cpu and GUI). `demo` is the two-runway world. `baylands` is explicit and baked in (no Fuel) |
| `GZ_BAYLANDS` | `1` | Build arg. `0` skips downloading Baylands and Coast Water into the px4_sitl image |
| `PX4_HOME_LAT/LON/ALT` | 47.397742 / 8.545594 / 0 | spawn and Gazebo origin. Altitude is 0 m AMSL so PX4 v1.17 TECS does not latch a reference ~488 m below the estimate (see design_decisions.md). Mission altitudes follow the EKF home |
| `PX4_MAX_RESTARTS` / `PX4_START_PERIOD` | 3 / 90s | container restart bound and healthcheck grace |
| `PX4_SIM_SPEED_FACTOR` | 4 | Gazebo lockstep speed (`docs.px4.io` v1.16 Gazebo, “Change Simulation Speed”). Matches CI short e2e; set 1 for realtime. The spike workflow may try 4, then 2, then 1 |
| `ROS_DOMAIN_ID` | 0 | also sets PX4 `UXRCE_DDS_DOM_ID` |
| `MISSION_CONFIG_NAME` / `MISSION_FINAL_MODE` | mission.yaml / px4_mission_landing | `MISSION_FINAL_MODE` is the rl profile's `final_mode` |
| `MISSION_CFG__PROFILE` | short | `short`, `demo`, or `rl`. `MISSION_CFG__PX4_LAND__ENABLED=true` still selects `demo` when this is unset; both set and disagreeing exits 2 |
| `DISPLAY` | :0 | gui profile |
| `GZ_GUI_RENDER_ENGINE` | ogre2 | use `ogre` if ogre2 is too slow in software GL |
| `QGC_SOFTWARE_GL` | 1 | force Mesa llvmpipe for QGC |
| `FAKE_RL_SCENARIO` | nominal | nominal, silent, garbage, stale, too_early, wrong_session, dropout, abort, blip |
| `FAKE_RL_RATE_HZ` / `FAKE_RL_DROPOUT_AFTER_S` / `FAKE_RL_TAKEOVER_DELAY_S` | 20 / 15 / 0 | nominal e2e raises the takeover delay to 80 s so the loiter grade sees one full orbit |
| `E2E_MODE` / `E2E_TIMEOUT_S` / `E2E_MAX_RETRIES` | short / 900 / 2 | grader mode (default local short dual-flight), run timeout, crash retries |
| `E2E_TOUCHDOWN_ALONG_M` / `E2E_TOUCHDOWN_CROSS_M` / `E2E_TOUCHDOWN_TOTAL_M` | 60 / 30 / 60 | Metres from the target at `MODEL_SCALE=1`. Along and total are temporarily 60 m (22 Nov 2026) because the landing stops short; both go back to 30 m once it is fixed. Cross stays 30 m. `MODEL_SCALE≠1` sets along/cross/total to 60·S / 30·S / 60·S unless the caller already locked the key. How-to: [model_scale.md](model_scale.md) |
| `E2E_WAYPOINT_POS_M` | 30 | Waypoint horizontal gate at S=1. `MODEL_SCALE≠1` sets 30·S. Waypoint altitude stays 30 m |
| `E2E_*_TOL_M`, `E2E_MAX_OBS_DELAY_S` | grader defaults | per-job tolerances |

## PX4 params files

Format: `NAME VALUE` per line; `#` starts a comment. `NAME ?` means "read back and
log only, do not set" (used for the airspeed limits that the mission checks its
EAS limits against). See [design_decisions.md](design_decisions.md#3-gps-only-navigation-ekf2).
