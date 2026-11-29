# RL landing SITL spike (§1.4)

The harness is `scripts/rl_land_spike.py`. It records the six §1.4
experiments plus `offboard_held_to_stop` (nav_state stays OFFBOARD across
touchdown and on the ground, no land-detector mode switch, no auto-disarm
before the script's own disarm). It searches a ulog, when given one, for
`vehicle_local_position_groundtruth`. It does not fill a missing measurement
with a guessed number. Exit 2 means the flight experiments did not run.
Exit 3 means ROS started but `vehicle_status` never arrived. Exit 0 means
`vehicle_status` was received. Null fields inside an exit-0 report are still
"not measured".

## Speed-factor comparison

GitHub Actions run
[46221740782](https://github.com/ParsaKhaledi/px4-fixwing-autoland/actions/runs/46221740782)
on `feat/rl-landing` at `26cf71a` (2026-11-29). Factors 4, 2, and 1 each
exited 0. `t_s` in the capture is the ROS clock, which was wall time.
`mission_service` stayed stopped after `compose stop` at every factor.

| | factor 4 | factor 2 | factor 1 |
|---|---|---|---|
| samples | 4200 | 5987 | 9599 |
| `nav_state` after the first 14 | left 14 | left 14 | stayed 14 |
| Offboard dwell | about 0.6–0.95 s wall, about 3 s PX4 time | about 1.55–1.70 s wall, about 3.2 s PX4 time | the whole capture |
| back in loiter (nav 4) | about 2.55 s wall, about 10 s PX4 time | about 4.60 s wall, about 9.2 s PX4 time | never |
| heartbeat wall median / max | 0.050 s / 0.072 s | 0.050 s / 0.052 s | 0.050 s / 0.052 s |
| heartbeat PX4 median (status stamp) | 0.192 s | 0.0 s (status slower than the 20 Hz tick) | 0.0 s |
| `landed` | 19.25 s wall, not in Offboard | 32.65 s wall, in Offboard at that sample | 49.10 s wall, Offboard held |
| `ground_contact` / `maybe_landed` | never | never | never |
| throttle speed delta while landed | +0.010 m/s | −0.003 m/s | −0.003 m/s |
| `actuator_motors` | not received | not received | not received |

The publisher did not stall. The wall heartbeat stayed at 20 Hz, and at
factor 4 the PX4 status stamp advanced 0.192 s per tick, inside
`COM_OF_LOSS_T`. The flap still grew as the speed factor rose, and factor 1
never left 14. That is the uXRCE timestamp shift, not a missed publish:
PX4 v1.17 compares `OffboardControlMode.timestamp` with `hrt_absolute_time()`
after subtracting the bridge time offset. A host stamp falls behind hrt
when lockstep runs faster than the wall clock, the failsafe enters Hold
(nav 4, `COM_OBL_RC_ACT` 5), and the mode returns to Offboard when a later
heartbeat looks fresh again. The harness had already stopped `DO_SET_MODE`.
The following commit stamps these messages with 0 so PX4 writes hrt on
receipt. This table is the run before that stamp.

## After the zero timestamp

GitHub Actions run
[46223998378](https://github.com/ParsaKhaledi/px4-fixwing-autoland/actions/runs/46223998378)
on `3263b6f`. The same ladder, with `OffboardControlMode` and the setpoints
stamped 0. CI on that commit is
[46223998379](https://github.com/ParsaKhaledi/px4-fixwing-autoland/actions/runs/46223998379)
(success). `mission_service` stayed stopped at every factor.

| | factor 4 | factor 2 | factor 1 |
|---|---|---|---|
| samples | 4196 | 6000 | 9597 |
| `nav_state` | 4 at 0.25 s, 14 at 1.15 s, then 14 for the rest of the capture | 4 at 0.10 s, 14 at 0.15 s, then 14 through landing | 4 at 0.25 s, 14 at 1.15 s, then 14 through landing |
| held across touchdown | not measured: `landed` never set in the 210 s capture | true (0 non-Offboard samples after touchdown) | true (0 non-Offboard samples after touchdown) |
| heartbeat wall median / max | 0.050 s / 0.085 s | 0.050 s / 0.052 s | 0.050 s / 0.052 s |
| heartbeat PX4 max | 0.512 s | 0.508 s | 0.504 s |
| `landed` | never | 24.85 s, in Offboard | 49.95 s, in Offboard |
| `ground_contact` / `maybe_landed` | never | never | never |
| throttle speed delta while landed | no landed window | −0.004 m/s | −0.001 m/s |
| max measured pitch | 1.424 rad | 0.359 rad | 1.002 rad |

No factor left `nav_state` 14 after the first Offboard sample. The PX4
status gap stayed near 0.5 s, inside `COM_OF_LOSS_T` of 1.0 s. Factor 4
did not reach `landed`, so the hold-through-touchdown check is only
demonstrated at factors 2 and 1. `actuator_motors` was still absent at
every factor. Groundspeed did not follow throttle where a landed window
existed.

`/fmu/out/actuator_motors` is not in the v1.17 `dds_topics.yaml`
publications (only `/fmu/in/actuator_motors`), so the motor command was not
visible. Groundspeed did not follow throttle at any factor. The stop gate
stays the coast-only tolerance of about ±15 m.

`ground_contact` never set at any factor. `landed` set at factors 1 and 2
only. The fixed-wing land detector does not publish `ground_contact`.

## Speed factor stays at 1x for the regular runs

The 1x and 4x captures differ on touchdown, so realtime stays in the ladder
and the e2e default stays `PX4_SIM_SPEED_FACTOR=1`
(`docker/compose.yaml`). 4x is not the regular speed.

What matched, from run 46223998378:

- Offboard hold after the zero timestamp: every factor entered `nav_state`
  14 and did not leave it.
- Heartbeat in PX4 time: status-stamp gap max 0.512 s at 4x, 0.508 s at 2x,
  0.504 s at 1x. Wall median was 0.050 s at all three.

What did not match:

- Touchdown and stop. Factor 4 never set `landed` in 210 s of wall time
  (about 840 s of PX4 time). Factor 1 set `landed` at 49.95 s and held
  Offboard through it. Factor 2 set `landed` at 24.85 s and held Offboard
  through it. There is no stop window at 4x.
- Peak pitch: 1.424 rad at 4x, 0.359 rad at 2x, 1.002 rad at 1x.

Before the zero timestamp, hold itself differed: factors 4 and 2 left 14,
factor 1 did not (run 46221740782). That part is fixed. The landing
difference is not.

`workflow_dispatch` input `speed_factor=1` still runs realtime only. The
default dispatch and a pull-request run of this workflow still fly 4, then
2, then 1.

## Measured run

GitHub Actions run
[46186283773](https://github.com/ParsaKhaledi/px4-fixwing-autoland/actions/runs/46186283773)
on `feat/rl-landing` at `6ba614f` (2026-11-28). The job is `rl-land-spike`.
It finished with exit 0. `PX4_SIM_SPEED_FACTOR` was **4**. The script did not
fall back to 2 or 1: PX4 became healthy, it did not restart during the climb,
`LOITER_WAIT_RL` was reached, and the capture exited 0. 4194 samples.
Ulog `artifacts/20261128T203526Z-rl-land-spike-x4/ulog/2026-11-28/20_35_43.ulg`.

| Experiment | Result |
|---|---|
| Offboard direct setpoints | `saw_offboard` true. Commanded pitch 0.489 rad (28°), published limit 0.209 rad (12°). Max measured pitch **1.314 rad (75°)**. `pitch_stayed_within_limit` **false**. |
| Ground throttle | While `landed`, mean speed at throttle ≤ 0.05 was **0.0226 m/s** and at throttle ≥ 0.2 was **0.0228 m/s**. Delta **0.0002 m/s**. Throttle did not move the aircraft. |
| `COM_DISARM_LAND=-1` | `auto_disarm_before_command` **false**. The capture did disarm later (`disarm_observed` true) because the script sends disarm 8 s after `landed`. `stayed_armed_5s_after_landed` is false for that reason: the post-land window includes that command. |
| Land detector | `ground_contact` **never** true. `maybe_landed` **never** true. `landed` first true at **25.4 s**. |
| Coast | Not measured. Coast is taken from the first `ground_contact` sample, and that flag never set. `touchdown_speed_mps` and `coast_distance_m` are null. |
| Ground truth in the ulog | **true**. The file contains the name `vehicle_local_position_groundtruth`. |
| Offboard held to stop | **false**. `nav_state` alternated between 4 (`AUTO_LOITER`) and 14 (`OFFBOARD`) from 13.4 s to 33.9 s (16 changes). `landed` went true during that interval. 130 samples after that flag were not Offboard. The last change was back to 14 at 33.9 s, and it stayed 14 for the rest of the capture. `land_detector_mode_switch` is false: the first `landed` sample itself did not change `nav_state` relative to the sample before it. |

Owner stop rule from these numbers: ground throttle did not work, so the stop
gate is the coast-only tolerance of about **±15 m**. This run did not measure
a coast distance. Sim-only brakes stay unapproved.

The 75° pitch is what the attitude quaternion reached at speed factor 4. It
is larger than both the 28° command and the 12° limit. The script's
instability checks did not trip, so this was not retried at 1x. It is not a
separate steady-flight clamp test.

## What was checked in the PX4 v1.17.0 sources (not a flight)

These are reads of the tagged sources, so the script can name real topics.
They are not measurements from this stack's SITL.

- `FixedWingLongitudinalSetpoint.msg` has `pitch_direct` and `throttle_direct`.
  Both have to be finite to override TECS.
- `LongitudinalControlConfiguration.msg` has `pitch_min`, `pitch_max`,
  `throttle_min`, `throttle_max`.
- `dds_topics.yaml` at tag v1.17.0 subscribes to
  `/fmu/in/longitudinal_control_configuration` and
  `/fmu/in/lateral_control_configuration`. It does **not** publish
  `vehicle_local_position_groundtruth`.
- `logged_topics.cpp` at tag v1.17.0 adds
  `vehicle_local_position_groundtruth` inside `CONFIG_ARCH_BOARD_PX4_SITL`.
  Whether this image's ulog actually contains that topic was not checked,
  because no ulog was opened.
- `commander_params.c` documents `COM_DISARM_LAND`: a zero or negative value
  disables automatic disarm after landing. The shipped file
  `includes/px4_params/gps_only_fw.params` still has `COM_DISARM_LAND 2.0`.
  The owner has approved `-1` for the later interfaces change. It is not
  applied here.
- `docker/px4_sitl/entrypoint.sh` exports `PX4_PARAM_*` from
  `PX4_PARAMS_FILE` and will overwrite a compose environment variable of
  the same name. A spike that needs `COM_DISARM_LAND=-1` has to put that
  value in the params file the entrypoint reads.

## GitHub Actions

`.github/workflows/rl-land-spike.yml` is not a merge gate and does not run
on a normal push. `workflow_dispatch` works after the file reaches `main`.
Until then, GitHub returns 404 for that event, and a pull request that
edits the workflow file starts the same job. It rebuilds `px4_sitl`,
`micro_xrce_agent` and `ros_apps` the same way the e2e job does, then
`scripts/ci_rl_land_spike.sh`:

1. Copy `gps_only_fw.params` and set `COM_DISARM_LAND -1` for that run only.
2. Start the cpu profile with `PX4_SIM_SPEED_FACTOR` 4, then 2, then 1.
   A factor is unstable if PX4 does not go healthy, the container restarts,
   the climb never reaches `LOITER_WAIT_RL`, or the spike exits 3.
3. Stop `mission_service` once the aircraft is in the loiter, so it cannot
   fight the Offboard stream.
4. Run `scripts/rl_land_spike.py`. It commands Offboard until `nav_state` is
   14, then stops sending mode commands. It descends with `pitch_direct`,
   and on the ground alternates throttle. It disarms only after 8 s on the
   ground, so an earlier disarm is PX4's.
5. Stop PX4, scan the ulog, print the JSON and markdown to the job log and
   the step summary. The artifact upload is `continue-on-error`.

The measured section below is whatever that workflow actually returned.
If it failed, the failure is the result.

## How to run it locally

On a host that has Docker and a built `ros_apps` image (see
`scripts/ci_build.sh`):

```bash
cp .env.example .env
# Set HOST_UID and HOST_GID to `id -u` and `id -g`.

# The entrypoint applies the params file, not a leftover PX4_PARAM_* env.
cp includes/px4_params/gps_only_fw.params /tmp/spike_disarm_off.params
# Edit the copy so the line is: COM_DISARM_LAND -1

# Point PX4_PARAMS_FILE at that copy for this compose run
# (the service reads PX4_PARAMS_FILE from the environment).

docker compose -f docker/compose.yaml --profile cpu up -d micro_xrce_agent px4_sitl
# Wait until px4_sitl is healthy.

# The spike publishes Offboard setpoints. Stop mission_service first if it
# is up, or the two publishers fight. The spike does not arm or take off.
# Fly with the mission (or the usual headless stack) until the vehicle is
# in the state you want to measure, stop mission_service, then:

docker compose -f docker/compose.yaml --profile cpu run --rm --no-deps \
  -v "$PWD/scripts:/ws/scripts:ro" \
  -e PX4_PARAMS_FILE=/px4_params/gps_only_fw.params \
  mission_service \
  python3 /ws/scripts/rl_land_spike.py \
    --duration-s 120 \
    --ulog /artifacts/<RUN_ID>/ulog/<log>.ulg \
    --output /artifacts/rl_land_spike.json \
    --markdown /artifacts/rl_land_spike.md
```

Ulogs are copied to `artifacts/<RUN_ID>/ulog` when the PX4 container exits
(`docker/px4_sitl/entrypoint.sh`). To scan a log without ROS:

```bash
python3 scripts/rl_land_spike.py --ulog path/to/log.ulg
```

If ROS is still missing, the process exits 2. Only the
`groundtruth_ulog` row is filled, and only from that file. The other rows
stay unmeasured.

What the live capture does while it is spinning (20 Hz, best-effort QoS,
the same profile as `mission_service`):

1. Publishes `OffboardControlMode` with `velocity=True`, a lateral course
   of 0, and a longitudinal setpoint whose `pitch_direct` and
   `throttle_direct` are both finite. The TECS fields on that message are
   NaN.
2. Sends `DO_SET_MODE` for Offboard once a second until `nav_state` is 14,
   then stops. A later mode change is left in the log.
3. For 5 s after Offboard engages, commands pitch +28° with the
   configuration limit at +12°, so a clamp can show up in the measured
   pitch. After that, if height above the origin is over 5 m, commands
   pitch −6° with `pitch_min` −8° and throttle 0 so the aircraft can
   descend while staying in Offboard.
4. Publishes `LongitudinalControlConfiguration` and
   `LateralControlConfiguration` (`lateral_accel_max` 2 m/s²). Throttle
   limit stays 0.30.
5. After `landed`, alternates 4 s at throttle 0 and 4 s at throttle 0.35.
   After 8 s on the ground, sends `VEHICLE_CMD_COMPONENT_ARM_DISARM` (400)
   with param1 0 once. An earlier disarm is recorded as PX4's.
6. Records `vehicle_status` (`nav_state`, armed), `vehicle_local_position_v1`,
   `vehicle_attitude`, and `vehicle_land_detected`
   (`ground_contact`, `maybe_landed`, `landed`).

The reducer that turns those samples into coast distance and throttle
delta is unit-tested with synthetic rows in
`tests/unit/test_rl_land_spike.py`. Those rows are not a flight.

## What this run answered

1. Offboard did accept the direct setpoints long enough for `nav_state` 14.
   On this 4x capture the measured pitch did **not** stay inside the 12°
   configuration limit.
2. After `landed`, `throttle_direct` did not move the aircraft (0.0002 m/s).
   The stop gate is therefore the coast-only **±15 m**. Brakes stay off.
3. With `COM_DISARM_LAND=-1` on the spike's params copy, PX4 did not disarm
   on its own before the script's disarm command. The shipped params file
   is still `2.0`.
4. `landed` became true at 25.4 s. `ground_contact` and `maybe_landed` were
   never set in this capture.
5. Coast distance was not measured, because `ground_contact` never set.
6. This image's ulog does contain `vehicle_local_position_groundtruth`.
7. `nav_state` did **not** stay OFFBOARD across `landed`. It alternated
   with `AUTO_LOITER` (4) until 33.9 s. No land-detector edge changed the
   mode by itself, and there was no auto-disarm before the script's command.

## Faster-than-realtime fixes (2026-11-29)

The 4x ladder step behaved differently from 1x. Two causes were found in
PX4's issues and docs and are fixed without leaving v1.17:

1. **Gravity.** v1.17.0 `px4-rc.gzsim` set the speed with a bare
   `set_physics --req "real_time_factor: N"`, which Gazebo applies as a
   whole `gz.msgs.Physics`: gravity and `max_step_size` became 0
   ([PX4#27480](https://github.com/PX4/PX4-Autopilot/issues/27480)). The
   px4_sitl image now applies the upstream fix
   ([PX4#27488](https://github.com/PX4/PX4-Autopilot/pull/27488)) as
   `docker/px4_sitl/patches/0001-*.patch`.
2. **Wall-clock ROS nodes.** The 20 Hz timers, the rl_gate pitch-rate `dt`,
   the spike's ground-throttle phase and the grader stop window ran on the
   host clock, so 4x gave 5 Hz of sim time. Following the PX4 v1.17 ROS 2
   guide (time synchronization section), every node now runs with
   `use_sim_time` (`USE_SIM_TIME=true`, `mission_service/sim_time.py`),
   the `clock_bridge` compose service bridges Gazebo `/clock`, and the
   shipped params set `UXRCE_DDS_SYNCT 0`.

Diagnostics: each ladder report now has `clock_source`, `sim_clock`
(PX4 vs wall span, achieved speed factor, landed time on both clocks),
`gz_stats` (`real_time_factor` from `gz topic -e /world/default/stats`) and
`gz_physics` (the gravity and step size the patched script sent). The
spike's `--duration-s` stays a wall-clock budget.

Ladder on `142b065`, run
[46263595900](https://github.com/ParsaKhaledi/px4-fixwing-autoland/actions/runs/46263595900),
all on ROS sim time. Gazebo got gravity (0, 0, -9.8) and step 0.004 s at
every factor (patched `px4-rc.gzsim` log line).

| Factor | Achieved speed (PX4/wall) | gz RTF during climb | Landed (sim / wall) | nav_state after first Offboard | Peak pitch | Ground throttle delta |
|---|---|---|---|---|---|---|
| 4 | 3.37 | 1.24 to 3.19 | 50.2 s / 14.6 s | 14 to the end, 0 non-Offboard samples after touchdown | 26.4 deg | -0.0003 m/s |
| 2 | 1.97 | 2.00 | 51.9 s / 26.3 s | 14 to the end, 0 | 77.3 deg | +0.0027 m/s |
| 1 | 1.00 | 1.00 | 48.9 s / 49.0 s | 14 to the end, 0 | 21.5 deg | -0.0010 m/s |

4x now lands at the same sim time as 1x with Offboard held, so e2e moved to
4x (`scripts/ci_e2e.sh`) and the spike workflow flies 4x only (a manual
dispatch can still ask for 2 or 1). The runner only reaches about 3.4x, which is
fine because everything runs on sim time. Still open: the pitch overshoot
(the 2x peak is 77 deg, and no factor stays inside the box) and throttle
having no effect on the ground (`/fmu/out/actuator_motors` is not on the
v1.17 DDS bridge, so the motor output is still unseen).
