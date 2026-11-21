# SITL validation report

Headless cpu profile, images `fwrl/*:0.1.0`, 21 November 2026. Grades below are
the grader process result written to `grade_<mode>.json`. `grader_node` returns
0 when `passed` is true, 1 when it is false, and 3 when a non-failure mode times
out without a pass. Ulog numbers are computed separately from
`vehicle_local_position` and are not a second grade.

The animated demo is [docs/media/demo.mp4](media/demo.mp4) and
[docs/media/demo.gif](media/demo.gif). Both are a plot of the ulog from
`20261121T175145Z-nominal-nominal`, not a Gazebo or QGroundControl view.

## Status

| Part | Run | Grader | Result |
|---|---|---|---|
| Nominal, takeover about 1 s after capture | `20261121T174206Z-nominal-nominal` | exit 1 | Landed and disarmed. The only failed check was `loiter_samples` (the post-ready window was about 1 s, under the 100-sample minimum). Touchdown along -51.4 m passed the image default of 80 m. It does not pass the current 30 m limit |
| Nominal, 80 s loiter hold, 30 m touchdown limits | `20261121T175145Z-nominal-nominal` | exit 1 | Loiter radius error 0.53 m, altitude error 1.72 m, cross-track 0.27 m. Along-track -51.5 m **fails** the 30 m limit. Sequence includes Offboard and the mission landing |
| Integration | `20261121T184526Z-integration-silent` | pass (`passed` true) | Takeoff and loiter only, which is where this mode stops. Radius error 16.49 m, altitude error 1.88 m, `loiter_samples` true. Two earlier attempts (`175901Z`, `175955Z`) and `182933Z` were removed by another compose before a grade |
| Failure `dropout` | `20261121T183149Z-failure-dropout` | exit 0 | `TAKEOFF > LOITER_WAIT_RL > RL_GUIDED_APPROACH > FAILSAFE_LOITER > FAILSAFE_RTL > LANDED > DISARMED`. Earlier attempts `180026Z` and `180056Z` were torn down before arming |
| Failure `silent` | `20261121T180127Z-failure-silent` | exit 0 | `TAKEOFF > LOITER_WAIT_RL > FAILSAFE_RTL > LANDED > DISARMED` |
| Failure `garbage` | `20261121T180724Z-failure-garbage` | exit 0, `timed_out` true | Entered `FAILSAFE_RTL` after `RL_TAKEOVER_TIMEOUT` and was still there at the 900 s timeout. No touchdown. PX4 logged "Returning to launch", "RTL Mission land: climb to 101 m", then repeated "Preflight Fail: Attitude failure" |
| Failure `stale` | `20261121T183743Z-failure-stale` | exit 0 | Stale commands never took over (`RL_TAKEOVER_TIMEOUT`), then `FAILSAFE_RTL > LANDED > DISARMED`. Two earlier attempts (`182329Z`, `182413Z`) exited in preflight: the running image rejected the `px4_land` config section |
| `px4_land` mode | `20261121T183113Z-px4_land-px4_land` | no grade | Did not fly. Compose lost the network (`network fwrl_simnet not found`) and the runner reported `e2e_grader_missing` |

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

## Ulog metrics (not the grader)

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
- `px4_land` in `mission.yaml` stays `enabled: false` on these RL runs. The ROS
  image was rebuilt so that section loads. Enabling it is a different mission
  and was not flown.

## Commands

```bash
# nominal with the 80 s loiter hold and 30 m touchdown limits (runner sets both)
GZ_VERBOSE=0 E2E_MAX_RETRIES=0 E2E_TIMEOUT_S=900 python3 scripts/e2e_runner.py --mode nominal

# failure grades only the safe fallback
python3 scripts/e2e_runner.py --mode failure --scenario silent --retries 0 --timeout 900
python3 scripts/e2e_runner.py --mode failure --scenario garbage --retries 0 --timeout 900
python3 scripts/e2e_runner.py --mode failure --scenario dropout --retries 0 --timeout 900
python3 scripts/e2e_runner.py --mode failure --scenario stale --retries 0 --timeout 900
python3 scripts/e2e_runner.py --mode integration --retries 0 --timeout 900

python3 scripts/render_ulog_demo.py \
  artifacts/20261121T175145Z-nominal-nominal/ulog/2026-11-21/17_52_02.ulg
python3 scripts/build_validation_report.py
```

`scripts/ci_e2e.sh <mode> [scenario]` is the same runner. One compose project
at a time: a second `docker compose` on `fwrl_simnet` removes the running
flight.

## Logs

| Path | What it is |
|---|---|
| `artifacts/20261121T175145Z-nominal-nominal/grade_nominal.json` | grader exit 1, metrics above |
| `artifacts/20261121T175145Z-nominal-nominal/ulog/2026-11-21/17_52_02.ulg` | source of the demo |
| `artifacts/20261121T174206Z-nominal-nominal/` | earlier nominal, `loiter_samples` fail |
| `artifacts/20261121T184526Z-integration-silent/grade_integration.json` | integration pass, loiter only |
| `artifacts/20261121T183149Z-failure-dropout/grade_failure.json` | dropout exit 0, landed |
| `artifacts/20261121T180127Z-failure-silent/grade_failure.json` | silent exit 0, landed |
| `artifacts/20261121T183743Z-failure-stale/grade_failure.json` | stale exit 0, landed |
| `artifacts/20261121T180724Z-failure-garbage/grade_failure.json` | garbage exit 0 while still in RTL |
| `artifacts/20261121T180724Z-failure-garbage/compose.log` | RTL climb and attitude failures |
| `/tmp/e2e_nominal.log` | runner log of the 80 s nominal |
| `/tmp/e2e_final.log` | dropout and stale runner log; the integration attempt it started was the one removed at 18:31 |

## Not run, or not a pass

- A nominal grade of pass. The 30 m along-track check failed and was not loosened.
- Garbage did not touch down. The exit code 0 is the timeout-safe-end rule.
- `px4_land` with that section enabled. The only start died on the docker network.
- Gazebo camera recording. The window opens and the view stays inside the terrain.
- QGroundControl. The image has no `/opt/qgc/usr/bin`. A QGC container exited 1.
- GitHub Actions. The workflow YAML parses, and the `sitl` job is gated on
  `vars.RUN_SITL_E2E == 'true'`. It was not executed on GitHub. `act` was not run.
- The GPU profile.
