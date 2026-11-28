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

## This run

The experiments were **not executed**.

Checked on this machine on 2026-11-28:

- `docker` is not on `PATH` (`docker info` exited 127, "command not found").
  There is no Docker daemon and no PX4 SITL image to start.
- `python3 scripts/rl_land_spike.py` exited **2**. The process cannot import
  `rclpy` or `px4_msgs`. The JSON status was `not_executed`. Every experiment
  row had `"measurements": null`. No coast distance, throttle response,
  land-flag time, or stop error was produced.

Nothing in this file is a flight result.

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

## What is still unanswered

All six plan questions are unanswered by a flight:

1. Whether Offboard accepts `pitch_direct` and `throttle_direct` in the
   air, and whether the configuration limits clamp them.
2. Whether `throttle_direct` moves the aircraft after touchdown, and
   whether PX4 forces idle when landed. Until that is measured, the stop
   gate is not chosen. The owner decision is ±10 m if taxi works, and
   about ±15 m coast-only if it does not. Sim-only brakes are not approved.
3. Whether `COM_DISARM_LAND=-1` leaves the vehicle armed so the mission
   can disarm. The params file on this branch is still `2.0`.
4. When `ground_contact`, `maybe_landed`, and `landed` become true on
   this fixed-wing SITL, and whether `ground_contact` is set at all.
5. Coast distance versus touchdown speed.
6. Whether a ulog from this image contains
   `vehicle_local_position_groundtruth`.
7. Whether `nav_state` stays OFFBOARD across touchdown and on the ground,
   with no land-detector mode switch and no auto-disarm
   (`COM_DISARM_LAND=-1` on the spike run only).
