# SITL validation report

Headless cpu profile, images `fwrl/*:0.1.0`, 21 November 2026. Grades below are
the grader process result written to `grade_<mode>.json`. `grader_node` returns
0 when `passed` is true, 1 when it is false, and 3 when a non-failure mode times
out without a pass. Ulog numbers are computed separately from
`vehicle_local_position` and are not a second grade.

The animated demo is [docs/media/demo.mp4](media/demo.mp4) and
[docs/media/demo.gif](media/demo.gif). Both are a plot of the `px4_land` ulog
from `20261121T185816Z-px4_land-px4_land`, not a Gazebo or QGroundControl view.

On 22 November 2026 the e2e along-track and straight-line touchdown limits
(`touchdown_along_m` and `touchdown_total_m`) were raised from 30 m to 60 m.
This is a temporary relaxation. The landing is known to stop short (about
−36 m to −55 m along-track). Cross-track, waypoint position, and waypoint
altitude stay at 30 m. Both relaxed limits go back to 30 m once the landing
is fixed. The grades in the tables below were scored on 21 November against
the 30 m limit that was in force then.

## Status

| Part | Run | Grader | Result |
|---|---|---|---|
| Nominal, takeover about 1 s after capture | `20261121T174206Z-nominal-nominal` | exit 1 | Landed and disarmed. The only failed check was `loiter_samples` (the post-ready window was about 1 s, under the 100-sample minimum). Touchdown along -51.4 m passed the image default of 80 m. It does not pass the 30 m limit that was in force that day |
| Nominal, 80 s loiter hold, 30 m touchdown limits | `20261121T175145Z-nominal-nominal` | exit 1 | Loiter radius error 0.53 m, altitude error 1.72 m, cross-track 0.27 m. Along-track -51.5 m **fails** the 30 m limit. Sequence includes Offboard and the mission landing |
| Integration | `20261121T184526Z-integration-silent` | pass (`passed` true) | Takeoff and loiter only, which is where this mode stops. Radius error 16.49 m, altitude error 1.88 m, `loiter_samples` true. Two earlier attempts (`175901Z`, `175955Z`) and `182933Z` were removed by another compose before a grade |
| Failure `dropout` | `20261121T183149Z-failure-dropout` | exit 0 | `TAKEOFF > LOITER_WAIT_RL > RL_GUIDED_APPROACH > FAILSAFE_LOITER > FAILSAFE_RTL > LANDED > DISARMED`. Earlier attempts `180026Z` and `180056Z` were torn down before arming |
| Failure `silent` | `20261121T180127Z-failure-silent` | exit 0 | `TAKEOFF > LOITER_WAIT_RL > FAILSAFE_RTL > LANDED > DISARMED` |
| Failure `garbage` | `20261121T180724Z-failure-garbage` | exit 0, `timed_out` true | Entered `FAILSAFE_RTL` after `RL_TAKEOVER_TIMEOUT` and was still there at the 900 s timeout. No touchdown. PX4 logged "Returning to launch", "RTL Mission land: climb to 101 m", then repeated "Preflight Fail: Attitude failure" |
| Failure `stale` | `20261121T183743Z-failure-stale` | exit 0 | Stale commands never took over (`RL_TAKEOVER_TIMEOUT`), then `FAILSAFE_RTL > LANDED > DISARMED`. Two earlier attempts (`182329Z`, `182413Z`) exited in preflight: the running image rejected the `px4_land` config section |
| `px4_land` baseline | `20261121T185816Z-px4_land-px4_land` | exit 1 | Landed and disarmed via RTL. WP1 1.41 m, WP2 2.16 m. Touchdown along −54.6 m, cross −2.1 m, total 54.6 m. Parsa accepts this touchdown. The 30 m grader check was not loosened. No offboard. RL command count on the leg was 0 |

## `px4_land` metrics (grader)

Run `20261121T185816Z-px4_land-px4_land`, file `grade_px4_land.json`. Exit code 1.
`passed` is false. `timed_out` is false. Final state `DISARMED`. 4924
observations, 498 status samples. This is the main demo flight.

The profile took off, held the captured loiter for 9.5 s (the check allows
2 s under the 10 s setting), flew the two centreline waypoints in
`AUTO.MISSION`, then sent `NAV_RETURN_TO_LAUNCH`. `RTL_TYPE` was 1. PX4 logged
"RTL Mission land: climb to 101 m", then "Mission finished, landed", then
"Disarmed by landing". `ready_for_rl` stayed false and `nav_state` never
entered Offboard (14). `fake_rl` was not started. On the leg the mission
service logged `px4_land_rl_summary` with count 0, rate 0 Hz, duration 32.15 s.

| Check | Value |
|---|---|
| sequence | `TAKEOFF > LOITER_WAIT_RL > APPROACH > FAILSAFE_RTL > LANDED > DISARMED` |
| `loiter_hold_s` | 9.50 (minimum 8) |
| `wp1_pos_err_m` / `wp1_alt_err_m` | 1.41 / −0.23 (limit 30) |
| `wp2_pos_err_m` / `wp2_alt_err_m` | 2.16 / 0.82 (limit 30) |
| `touchdown_along_m` | −54.57 (grader limit 30; Parsa accepts this stop) |
| `touchdown_cross_m` | −2.12 (limit 30) |
| `touchdown_total_m` | 54.61 (grader limit 30; Parsa accepts this stop) |
| `obs_delay_max_s` | 0.107 (limit 0.5) |
| `no_offboard` | true |

Waypoint 1 is 40 m AGL, 700 m before the touchdown. Waypoint 2 is 30 m AGL,
320 m before it. Parsa accepts the −54.6 m along / −2.1 m cross stop. The
landing was not tuned, and this flight was not rerun. The 30 m along and
total checks that failed here were later relaxed to 60 m on 22 November 2026,
temporarily, until the landing is fixed.

RTL was sent by the mission service. At the last AUTO.MISSION sample
(`vehicle_local_position`, runway frame, heading 90°) the aircraft was at
along 399.1 m, cross +0.5 m, height 30.8 m, 79.1 m short of the 320 m point.
The first AUTO.RTL sample, 12 ms later, was 78.9 m short. That is the
service's 80 m threshold on the image that flew. The grader's 2.16 m waypoint 2
error is a later sample on the RTL path (nav state 5, along 319.4 m, cross
−2.1 m, height 30.8 m). During AUTO.MISSION the closest approach to waypoint 2
was 79.1 m. Waypoint 1's closest approach, 1.44 m, was during AUTO.MISSION.

The last `mission_result` before the switch is 23 s earlier (`seq_current` 1,
setpoint `acceptance_radius` 40 m). The next sample, at the switch, is
`seq_current` 2 and `acceptance_radius` 15 m. Fixed-wing `mission_block.cpp`
ignores the item's param2 and uses
`max(NAV_ACC_RAD, position_controller_status.acceptance_radius)`, and also
accepts a waypoint once `passed_curr_wp` is set. Altitude acceptance on that
build is `NAV_FW_ALT_RAD` 10 m and `NAV_FW_ALTL_RAD` 5 m. The ulog's initial
`NAV_ACC_RAD` was 15.0. The v1.17 source default is 10 m. An explicit
`NAV_ACC_RAD 15` line was added to the params files and removed again because
that edit was never flown. The params files do not set `NAV_ACC_RAD`.

`position_controller_status` is not in this PX4 build's uXRCE topic list and
was not in the ulog, so the NPFG acceptance radius was not measured on the
leg. What the ulog does contain, on `position_setpoint_triplet.current`, is
`acceptance_radius` 15, 30, 40 and 80 m: the uploaded item param2 (80 m on
waypoint 1, 40 m on waypoint 2, 30 m on the landing gate) or `NAV_ACC_RAD`
when param2 is 0. `fixed_wing_lateral_guidance_status.track_error_bound` times
`NPFG_SW_DST_MLT` 0.32 was 1.3 m to 67.9 m (median 37.3 m) over the whole log.
That product is not the logged controller acceptance radius. The source now
RTLs at 15 m, or when the aircraft has passed waypoint 2, or when the mission
index moves past it. That change was not flown.

Two earlier starts are not this grade. `20261121T183113Z` died in about 1 s
because another compose removed `fwrl_simnet`. A start at 18:55 UTC
(22:25 Asia/Tehran) armed and loitered on the RL path: compose was not
forwarding `MISSION_CFG__PX4_LAND__ENABLED` into the container, so the
uploaded mission was the 3-item landing pattern and a session was opened.
That stack was stopped in the loiter, before the 10 s hold would have
mattered, and the flag was added to `docker/compose.yaml`. The 18:58 UTC
flight above uploaded 5 items and opened no session.

Ulog `18_58_33.ulg` spans 260.2 s. From takeoff mode (sim 19.0 s, wall
18:58:47 UTC) to the landed flag (sim 262.3 s, wall 19:02:50 UTC) is 243 s
of sim time and 243 s of wall time, so the real-time factor on this run is
about 1.0. The runner, including startup and `compose down`, was 18:58:16 to
19:03:17 UTC (22:28 to 22:33 Asia/Tehran), 301 s.

## Nominal metrics (grader)

Run `20261121T175145Z-nominal-nominal`, file `grade_nominal.json`. Exit code 1.
`passed` is false. `timed_out` is false. Final state `DISARMED`. 5933
observations, 598 status samples.

| Check | Value |
|---|---|
| `loiter_samples` | true |
| `loiter_radius_fit_m` | 120.53 |
| `loiter_radius_err_m` | 0.53 (limit 30) |
| `loiter_alt_err_max_m` | 1.72 (limit 10) |
| `touchdown_along_m` | -51.55 (limit 30, **fail**) |
| `touchdown_cross_m` | 0.27 (limit 30) |
| `obs_delay_max_s` | 0.121 (limit 0.5) |
| sequence | `TAKEOFF > LOITER_WAIT_RL > RL_GUIDED_APPROACH > LANDING > LANDED > DISARMED` |

The earlier run `20261121T174206Z-nominal-nominal` used the image grader
without `E2E_TOUCHDOWN_ALONG_M`, so its along-track check used 80 m and passed
at -51.39 m. Cross-track was 0.45 m. Loiter radius fit on the 1 s post-ready
arc was 96.92 m (error 23.08 m, inside 30 m) and is not a settled orbit.
`loiter_samples` was false. Exit code 1.

## Integration metrics (grader)

Run `20261121T184526Z-integration-silent`, file `grade_integration.json`.
`passed` is true, `timed_out` is false, final state `LOITER_WAIT_RL`. The
integration grader stops about 20 s after `ready_for_rl`, so this is not a
landing and the circle fit is a short arc, not the 80 s nominal orbit.
1400 observations.

| Check | Value |
|---|---|
| `reached_loiter`, `ready_for_rl`, `loiter_samples` | true |
| `loiter_radius_fit_m` | 136.49 |
| `loiter_radius_err_m` | 16.49 (limit 30) |
| `loiter_alt_err_max_m` | 1.88 (limit 10) |
| `obs_delay_max_s` | 0.118 (limit 0.5) |
| `ground_setup_ok` | true |
| sequence | `TAKEOFF > LOITER_WAIT_RL` |

`20261121T182933Z` reached `LOITER_WAIT_RL` at 18:30:37 (armed, takeoff altitude
reached, loiter not yet captured) and was removed at 18:31:44 by a concurrent
`px4_land` compose (`e2e_grader_missing`, grader container exit 137). The two
17:59 attempts died during DDS startup, before arming.

## Failure metrics (grader)

Failure mode grades only the safe fallback. Loiter radius and touchdown
distance are not checks.

| Run | Exit | End state | `timed_out` | `obs_delay_max_s` | Sequence |
|---|---|---|---|---|---|
| `20261121T183149Z-failure-dropout` | 0 | `DISARMED` | false | 0.005 | takeover, `RL_LOST:SILENT`, loiter, RTL, touchdown, disarm |
| `20261121T180127Z-failure-silent` | 0 | `DISARMED` | false | 0.103 | no takeover, `RL_TAKEOVER_TIMEOUT`, RTL, touchdown, disarm |
| `20261121T183743Z-failure-stale` | 0 | `DISARMED` | false | 0.111 | no takeover, `RL_TAKEOVER_TIMEOUT`, RTL, touchdown, disarm |
| `20261121T180724Z-failure-garbage` | 0 | `FAILSAFE_RTL` | true | 0.113 | no takeover, RTL commanded, still in RTL at timeout |

Garbage is a grader pass only because failure mode treats `FAILSAFE_RTL` as a
safe end even when the job times out. The aircraft did not land. During the
RTL climb PX4 logged attitude preflight failures (pitch, then roll). That
limit was not changed.

The stale attempts before the image rebuild (`182329Z`, `182413Z`) stopped in
`mission_service` with `config_invalid`: `unknown top-level section 'px4_land'`.
The section is accepted with `enabled: false`, and the image was rebuilt before
`183743Z`.

## Nominal ulog metrics (not the grader)

From `artifacts/20261121T175145Z-nominal-nominal/ulog/2026-11-21/17_52_02.ulg`
via `scripts/render_ulog_demo.py`. Local position: x north, y east, origin at
home. The landing target is 100 m east. Runway heading is east, so a negative
along-track value is past the target.

| Quantity | Value |
|---|---|
| Duration | 310.6 s |
| Final position | north -0.20 m, east 151.61 m, height -0.07 m |
| Stop along / cross | -51.61 m / 0.20 m |
| Height first below 1 m | along -26.21 m, cross 0.00 m |
| Loiter radius, median of the last 40 s airborne in loiter | 120.04 m (error 0.04 m) |
| TECS `altitude_reference` median after the climb | 80.18 m |
| TECS height-rate setpoint median in that window | 0.18 m/s |
| Max height | 81.17 m |

PX4 sets `landed` when the rollout has stopped. The grader's touchdown sample
is that stop (-51.5 m), which is outside 30 m. The airframe was already below
1 m at -26 m, which is inside 30 m, and then rolled further. The limit was not
widened to make the stop a pass.

On this run TECS held the 80 m loiter. An earlier flight with `PX4_HOME_ALT=488`
latched `altitude_reference` near 0 and commanded max sink. Those ulogs
(`/tmp/flight.ulg` and the 17:32 log under `artifacts/20261121T173143Z-nominal-nominal`)
are the failure evidence, not a pass.

The pictures are the `px4_land` ulog `18_58_33.ulg`, which is also the demo.
They are an animated-plot still, not a Gazebo view. The table above is the
earlier nominal ulog and is not what the pictures show.

![Ground track](media/flight_track.png)

![Height](media/altitude.png)

## Fixes this result depends on

- `FW_LND_USETER 0` and `FW_LND_ABORT 0` in both params files. Firmware defaults
  1 and 3 abort the landing with "Holding at N m above landing waypoint" because
  `dist_bottom` never becomes valid on this GPS-only vehicle.
- `PX4_HOME_ALT=0` in `.env`, `.env.example`, and the compose default. PX4 v1.17
  TECS latches its altitude reference before the Gazebo origin elevation is
  applied, and only calls `handle_alt_step` in manual altitude mode.
- `DO_LAND_START` is uploaded in `MAV_FRAME_MISSION`. v1.17 rejects it in
  `MAV_FRAME_GLOBAL_INT`.
- Home altitude is requested over MAVLink when the one-shot DDS `home_position`
  sample was missed.
- Takeoff altitude is 80 m, the same as the loiter, so the climb stays in
  takeoff mode.
- `4003_gz_rc_cessna.post` re-applies `PX4_PARAM_*` after the airframe's
  `param set-default`.
- The nominal runner sets `FAKE_RL_TAKEOVER_DELAY_S` to 80 s when the
  environment value is lower, so the circle fit sees a held orbit. It also
  exports touchdown limits of 30 m. Failure scenarios keep delay 0. Integration
  raises the delay to at least 30 s; the grader returns before that takeover.
- The PX4 image has the Qt Quick modules `gz sim -g` needs, `gz-transport13-cli`,
  and the dartsim plugins. OpenCV is not installed.
- `px4_land` in `mission.yaml` stays `enabled: false`. The e2e sets
  `MISSION_CFG__PX4_LAND__ENABLED=true`, and compose forwards that variable.
  Without the forward, the container flew the RL loiter.
- The baseline uploads the two waypoints in front of the normal landing
  pattern, flies them, logs any RL command on that leg without forwarding it,
  and sends RTL at waypoint 2. `RTL_TYPE` 1 uses the pattern to land at the
  target.

## Commands

```bash
# baseline: takeoff, 10 s loiter, two waypoints, RTL. One compose project only.
GZ_VERBOSE=0 E2E_MAX_RETRIES=0 python3 scripts/e2e_runner.py --mode px4_land --retries 0 --timeout 900

# nominal with the 80 s loiter hold and 30 m touchdown limits (runner sets both)
GZ_VERBOSE=0 E2E_MAX_RETRIES=0 E2E_TIMEOUT_S=900 python3 scripts/e2e_runner.py --mode nominal

# failure grades only the safe fallback
python3 scripts/e2e_runner.py --mode failure --scenario silent --retries 0 --timeout 900
python3 scripts/e2e_runner.py --mode failure --scenario garbage --retries 0 --timeout 900
python3 scripts/e2e_runner.py --mode failure --scenario dropout --retries 0 --timeout 900
python3 scripts/e2e_runner.py --mode failure --scenario stale --retries 0 --timeout 900
python3 scripts/e2e_runner.py --mode integration --retries 0 --timeout 900

python3 scripts/render_ulog_demo.py \
  artifacts/20261121T185816Z-px4_land-px4_land/ulog/2026-11-21/18_58_33.ulg
python3 scripts/build_validation_report.py
```

`scripts/ci_e2e.sh <mode> [scenario]` is the same runner. One compose project
at a time: a second `docker compose` on `fwrl_simnet` removes the running
flight.

## Logs

| Path | What it is |
|---|---|
| `artifacts/20261121T185816Z-px4_land-px4_land/grade_px4_land.json` | baseline grader exit 1, metrics above |
| `artifacts/20261121T185816Z-px4_land-px4_land/ulog/2026-11-21/18_58_33.ulg` | source of the demo |
| `artifacts/20261121T175145Z-nominal-nominal/grade_nominal.json` | nominal grader exit 1 |
| `artifacts/20261121T174206Z-nominal-nominal/` | earlier nominal, `loiter_samples` fail |
| `artifacts/20261121T184526Z-integration-silent/grade_integration.json` | integration pass, loiter only |
| `artifacts/20261121T183149Z-failure-dropout/grade_failure.json` | dropout exit 0, landed |
| `artifacts/20261121T180127Z-failure-silent/grade_failure.json` | silent exit 0, landed |
| `artifacts/20261121T183743Z-failure-stale/grade_failure.json` | stale exit 0, landed |
| `artifacts/20261121T180724Z-failure-garbage/grade_failure.json` | garbage exit 0 while still in RTL |
| `artifacts/20261121T180724Z-failure-garbage/compose.log` | RTL climb and attitude failures |
| `/tmp/e2e_nominal.log` | runner log of the 80 s nominal |
| `/tmp/e2e_final.log` | dropout and stale runner log; the integration attempt it started was the one removed at 18:31 |

## Resource use

Host: 4 CPUs, Intel Xeon, 1 thread per core, `MemTotal` 16387328 kB (15.63 GiB).
Docker stats were sampled on the `px4_land` run only, from container start
until `compose down`. The sampler slept 2 s after each `docker stats` call, so
the gap between samples is about 3 s. CPU is one core, as Docker reports it.
`fake_rl` was not running. The GUI profile was not measured. The earlier
nominal flight was not sampled.

| Container | Samples | CPU average | CPU peak | RAM average | RAM peak |
|---|---|---|---|---|---|
| `px4_sitl` | 69 | 36.7% | 96.2% | 128.5 MiB | 132.9 MiB |
| `mission_service` | 64 | 10.9% | 32.1% | 84.0 MiB | 84.1 MiB |
| `e2e_grader` | 61 | 2.0% | 58.5% | 58.2 MiB | 59.2 MiB |
| `micro_xrce_agent` | 74 | 1.9% | 4.0% | 12.0 MiB | 13.1 MiB |

Image sizes after the `ros_apps` rebuild that contains this baseline
(`docker image inspect` `Size`):

| Image | Size |
|---|---|
| `fwrl/px4_sitl:0.1.0` | 2.53 GB, 595,405,976 bytes |
| `fwrl/px4_sitl:gui-qml` | 2.63 GB, not used by the flights |
| `fwrl/qgc:0.1.0` | 1.56 GB, 429,996,380 bytes |
| `fwrl/ros_apps:0.1.0` | 1.53 GB, 334,750,249 bytes |
| `fwrl/micro_xrce_agent:0.1.0` | 160 MB, 38,808,219 bytes |

No image from before OpenCV was removed is still on this host, so there is no
measured before/after size delta. The `ros_apps` rebuild for this baseline
spent about 3 min 20 s in `colcon` (mostly `px4_msgs`) and the compose build
exited 0.

## Not run, or not a pass

- A nominal grade of pass on 21 November. That flight failed the 30 m along-track check. The along-track limit is temporarily 60 m as of 22 November 2026; the landing itself is unchanged.
- A `px4_land` grader pass under the original 30 m check. Waypoints passed. Touchdown along −54.6 m and total 54.6 m were outside 30 m. Parsa accepts that stop. On 22 November 2026 those two limits were raised to 60 m until the landing is fixed. The landing was not rerun for this note.
- A flight of the 15 m waypoint reach now in the source. The accepted flight used the 80 m trigger.
- Garbage did not touch down. The exit code 0 is the timeout-safe-end rule.
- CPU and RAM of the earlier nominal flight. The resource table is the `px4_land` run.
- Gazebo camera recording. The window opens and the view stays inside the terrain.
- QGroundControl on the validation host. Extracted AppImage dirs were mode
  `0700`, so AppRun reported no `/opt/qgc/usr/bin` and the container exited 1.
  Fixed later by widening those permissions in `docker/qgc/Dockerfile`.
- GitHub Actions. The workflow YAML parses, and the `sitl` job is gated on
  `vars.RUN_SITL_E2E == 'true'`. It was not executed on GitHub. `act` was not run.
- The GPU profile.
