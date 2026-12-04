# How the RL connects to the simulation

This page shows how an RL policy talks to the simulated aircraft: the data
path, the topics, when the RL gets control and when it gives it back, and
the commands to run each case. All commands below are taken from the
scripts and compose files in this repository; run them from the repository
root.

> **Policy status.** The policy that flies today is a **deterministic
> baseline** (`src/rl_service/policies/baseline_v1`), not a trained model.
> It runs behind the same interface a trained policy will use. See
> [Plug in trained weights later](#7-plug-in-trained-weights-later).

## 1. Data path

```text
Gazebo Harmonic (gz_rc_cessna)      ── /clock ──> clock_bridge (ros_gz_bridge) ──> ROS 2 /clock
        │ lockstep, PX4_SIM_SPEED_FACTOR
PX4 SITL v1.18 (px4_sitl)
        │ uXRCE-DDS client, UDP 8888
micro_xrce_agent  ──>  ROS 2 DDS (FastDDS, UDPv4, ROS_DOMAIN_ID)
        │ /fmu/out/*                              ▲ /fmu/in/*
        ▼                                         │
mission_service (mission_node)                    │
  px4_bridge  -> VehicleSnapshot -> state machine │
  observation builder ── /rl_landing/observation ─┼──> rl_service (rl_service_node)
  status        ──────── /rl_landing/status ──────┼──>   loader (MANIFEST + sha256)
                                                  │      policy.act(obs) at 20 Hz
  rl_gate (validate, clamp) <── /rl_landing/command ◄──  RlClient
  handshake               <── /rl_landing/request ◄──    (HELLO / TAKEOVER)
        │ accepted FwSetpoint
  px4_bridge.fw_setpoint_msgs ── OffboardControlMode{velocity}  ─┘
                               ── FixedWingLateralSetpoint
                               ── FixedWingLongitudinalSetpoint (pitch_direct, throttle_direct)
```

- The RL **never talks to PX4 directly**. It only uses `/rl_landing/*`.
  The mission service owns every `/fmu/in/*` publisher, the Offboard switch
  (`VehicleCommand`), and the MAVLink side link (parameter read-back,
  mission upload, `udpout:px4_sitl:14580`).
- All containers share the `fwrl_simnet` bridge network and DDS over UDPv4
  (`FASTDDS_BUILTIN_TRANSPORTS=UDPv4`, shared memory does not work across
  containers). An RL client must run **inside that network**, in practice
  as a compose service such as `rl_service`.

## 2. Topics and messages

Interface messages are in `src/rl_landing_interfaces/msg/`; field units are
in [rl_interface.md](rl_interface.md).

| Topic | Message | Direction | Rate |
|---|---|---|---|
| `/rl_landing/observation` | `RlObservation` | mission → RL | 20 Hz (`rl_interface.observation_rate_hz`) |
| `/rl_landing/status` | `RlStatus` (`state`, `session_id`, `ready_for_rl`, `rl_in_control`, counters) | mission → RL | 2 Hz (`status_rate_hz`) |
| `/rl_landing/landing_target` | `LandingTarget` | mission → RL | latched |
| `/rl_landing/request` | `RlRequest` (`HELLO`, `TAKEOVER`, `RELEASE`, `ABORT`; `rl_name`) | RL → mission | on demand |
| `/rl_landing/command` | `RlCommand` | RL → mission | ≥ 10 Hz required (`min_command_rate_hz`); `rl_service` sends 20 Hz |

PX4 topics the mission uses (PX4 v1.18 names, from `mission_service/topics.py`):

| Direction | Topics |
|---|---|
| `/fmu/out/*` (PX4 → mission) | `vehicle_status_v4`, `vehicle_local_position_v1`, `vehicle_global_position`, `vehicle_attitude`, `vehicle_odometry`, `vehicle_land_detected`, `home_position_v1`, `airspeed_validated_v1`, `wind`, `vehicle_command_ack_v1`, `mission_result`, `position_controller_status` |
| `/fmu/in/*` (mission → PX4) | `vehicle_command`, `offboard_control_mode`, `fixed_wing_lateral_setpoint`, `fixed_wing_longitudinal_setpoint` |

How an accepted `RlCommand` reaches PX4 (`px4_bridge.fw_setpoint_msgs`):

| RlCommand field | PX4 field |
|---|---|
| `course_rad` / `airspeed_direction_rad` / `lateral_accel_mps2` | `FixedWingLateralSetpoint.course` / `airspeed_direction` / `lateral_acceleration` |
| `altitude_m` (above touchdown, converted to AMSL) / `height_rate_mps` / `equivalent_airspeed_mps` | `FixedWingLongitudinalSetpoint.altitude` / `height_rate` / `equivalent_airspeed` |
| `pitch_rad` | `pitch_direct` (NaN leaves TECS in charge) |
| `throttle` | `throttle_direct`, only together with a finite `pitch_rad`, clamped to `limits.throttle_max` (0.35) |

`OffboardControlMode{velocity=true}` and the last accepted setpoint are
re-published at 20 Hz while the RL is in control, so PX4 never sees a gap.

## 3. Takeover and hand-back

1. **Ready.** After takeoff and the loiter is captured (AUTO_LOITER, radius
   and height inside tolerance), the state is `LOITER_WAIT_RL` and
   `RlStatus.ready_for_rl` is true with a fresh `session_id`.
2. **Takeover.** The RL sends `RlRequest{TAKEOVER, session_id}` and streams
   commands right away. After `warmup_commands` (10) valid commands the
   mission switches PX4 to Offboard. State `RL_GUIDED_APPROACH`,
   `rl_in_control` true.
3. **Every command** passes `rl_gate`: session, stamp age ≤ 0.3 s, no
   future stamp, increasing `seq`, ranges, then clamps (EAS 12–20 m/s,
   height rate −4…3 m/s, lateral accel ±6 m/s², pitch box and 10 °/s pitch
   rate, throttle ≤ 0.35). Reject reasons are in
   [rl_interface.md](rl_interface.md#reject-reasons).
4. **Hand-back**, depending on `landing_target.final_mode`:

| `final_mode` | When the RL gives back control |
|---|---|
| `px4_mission_landing` (default) | inside the 400 m approach gate the mission sends `DO_LAND_START`; PX4 lands; later commands get `NOT_IN_CONTROL` |
| `rl_full` (experimental) | no handover; RL to touchdown |
| `rl_land` (the RL e2e) | no handover. Touchdown (PX4 landed flag, or 5 s stopped below 5 m) → `RL_ROLLOUT` (state 14); the RL keeps Offboard through the ground roll; after 5 s under 0.2 m/s the mission disarms → `LANDED` → `DISARMED` |

5. **Loss of the RL.** No valid command for 0.5 s, `ABORT`/`RELEASE`, PX4
   leaving Offboard, or the 2 km geofence → `FAILSAFE_LOITER` in the air
   (one more handshake allowed), then RTL. On the ground in `RL_ROLLOUT` the
   stream stops and the state ends `LANDED`. Full table:
   [rl_interface.md](rl_interface.md#failure-behaviour).

## 4. Sim time

Every ROS node runs on Gazebo's `/clock` (`USE_SIM_TIME=true`, the default
in `.env.example`; bridged by the `clock_bridge` service). The RL must stamp
commands with the node clock (sim time), or `rl_gate` rejects them as
`STALE`/`FUTURE_STAMP`. `rl_service` does this and skips ticks while the
clock is still 0. `PX4_SIM_SPEED_FACTOR` sets the Gazebo lockstep speed: 1
by default (`.env.example`), 4 in `scripts/ci_e2e.sh` and CI. Rates like
"20 Hz" are in sim time.

## 5. Commands

Images first (once, and after code changes). `scripts/ci_build.sh` builds
the cpu + test profile images; the `ros_apps` image also contains
`rl_service`:

```bash
scripts/ci_build.sh
```

### 5.1 Bring up the sim with the RL service (baseline policy)

`scripts/run.sh` takes profile names, writes `.env` from `.env.example` if
missing, sets `RUN_ID`, and runs `docker compose --profile … up`. For the
RL to land, the mission needs `rl_land` and the matching PX4 params file:

```bash
MISSION_FINAL_MODE=rl_land \
PX4_PARAMS_NAME=gps_only_fw_rl_land.params \
PX4_SIM_SPEED_FACTOR=4 \
scripts/run.sh cpu rl
```

- `cpu` starts `micro_xrce_agent`, `px4_sitl`, `clock_bridge`,
  `mission_service`; `rl` adds `rl_service`. Use `gui` instead of `cpu`
  for Gazebo and QGroundControl windows (see [gui.md](gui.md)).
- Leave out `PX4_SIM_SPEED_FACTOR=4` for real time.
- Without `MISSION_FINAL_MODE=rl_land` the mission uses
  `px4_mission_landing`: the RL flies to the gate and PX4 lands.
- There is no grader in this mode; watch it instead:

```bash
docker compose --profile cpu --profile rl logs -f rl_service mission_service
docker compose --profile cpu exec mission_service /usr/local/bin/ros_entrypoint.sh ros2 topic echo /rl_landing/status
docker compose --profile cpu --profile rl down -v
```

`rl_service` writes `artifacts/<RUN_ID>/rl_service.json` every 5 s
(policy label, inference rate, phases).

### 5.2 Run `rl_service` with a custom policy

A policy folder has a `MANIFEST.json` and the artifact it names. The
loader recomputes the sha256 and refuses a mismatch (exit 2, the container
is not restarted). Format: [src/rl_service/policies/README.md](../src/rl_service/policies/README.md).

The ros_apps containers mount `./artifacts` at `/artifacts`, so put the
folder there:

```bash
mkdir -p artifacts/policies
cp -r src/rl_service/policies/baseline_v1 artifacts/policies/my_policy
# edit artifacts/policies/my_policy/params.json, then put the new hash into MANIFEST.json:
sha256sum artifacts/policies/my_policy/params.json
# check it loads, without Docker or ROS:
PYTHONPATH=src/rl_service python3 -c "from rl_service.loader import load_policy; print(load_policy('artifacts/policies/my_policy').label)"
```

Then fly it:

```bash
RL_POLICY_DIR=/artifacts/policies/my_policy \
MISSION_FINAL_MODE=rl_land \
PX4_PARAMS_NAME=gps_only_fw_rl_land.params \
PX4_SIM_SPEED_FACTOR=4 \
scripts/run.sh cpu rl
```

`RL_RATE_HZ` (default 20) sets the inference rate. Change `name` in the
manifest so the label (`<name>@sha256:<12 hex>`, sent as `RlRequest.rl_name`)
tells runs apart.

**Approval.** `kind: sb3_ppo` (learned weights) also needs an approval
record listing the artifact's sha256: `APPROVED.json` in the policy folder,
or the file named by `RL_APPROVALS_FILE`:

```json
{"approved": [{"sha256": "<64 hex of the weights file>"}]}
```

Unapproved weights are refused with `UnapprovedPolicyError`. Approved PPO
weights are **still refused today**, because the observation adapter is
not built (section 7).

### 5.3 Run the RL end-to-end test locally

```bash
scripts/ci_e2e.sh rl_land
```

`scripts/ci_e2e.sh` exports `PX4_SIM_SPEED_FACTOR=4` unless you set it, and
calls `scripts/e2e_runner.py --mode rl_land`. The runner adds the `rl`
profile, scales `fake_rl` to 0, sets `MISSION_FINAL_MODE=rl_land`,
`PX4_PARAMS_NAME=gps_only_fw_rl_land.params` and
`MISSION_CFG__PX4_LAND__ENABLED=false`, runs `docker compose … up --no-build
--exit-code-from e2e_grader`, and keeps logs in `artifacts/<run_id>/`
(`grade_rl_land.json`, `compose.log`, `rl_service.json`). Exit 0 pass,
1 failed grade, 2 infrastructure failures after retries.

```bash
PX4_SIM_SPEED_FACTOR=1 scripts/ci_e2e.sh rl_land          # real time
python3 scripts/e2e_runner.py --mode rl_land --retries 0 --timeout 900
RL_POLICY_DIR=/artifacts/policies/my_policy scripts/ci_e2e.sh rl_land   # your policy
```

What the grade checks is listed in
[e2e.md](e2e.md#the-rl-end-to-end-test-rl_land-ci-job-e2e-rl).

### 5.4 On CI

The `e2e-rl` job in `.github/workflows/ci.yml` runs `scripts/ci_e2e.sh
rl_land` on every pull request and push to `main`, after `build`, next to
the `e2e` (`short`, two flights with a reset) job. It is `continue-on-error` (non-gating) for now.
Logs: artifact `e2e-rl-logs-<sha>`; the ulog `e2e-rl-ulog-<sha>` on failure
or on `main`. See [ci.md](ci.md).

## 6. Writing your own RL client

`rl_service` is the reference. A client must:

1. subscribe to `/rl_landing/status` and `/rl_landing/observation`;
2. wait for `ready_for_rl`, then publish `RlRequest{TAKEOVER, session_id}`;
3. publish `RlCommand` at ≥ 10 Hz with `session_id`, increasing `seq`, a
   sim-time stamp, one lateral and one longitudinal field, and NaN in
   unused fields (including `throttle`, whose ROS default 0.0 would mean
   idle);
4. stop when `rl_in_control` goes false (hand-back or failsafe).

The minimal rclpy client is in
[rl_interface.md](rl_interface.md#minimal-client-python-rclpy). To run it in
the stack, add it as a compose service on `fwrl_simnet` (copy the
`rl_service` block in `docker/compose.yaml`) and scale the others to 0.

## 7. Plug in trained weights later

1. Implement a class with the `Policy` protocol
   (`src/rl_service/rl_service/policy.py`: `reset()` and
   `act(PolicyObservation) -> PolicyAction`) that wraps the Stable-Baselines3
   model from `src/rl_agent` (`LandingPPOAgent.load` / `predict`) and maps
   `RlObservation` to the `LandingEnv` observation and the action back.
2. Replace the `PolicyLoadError` at the end of `load_policy` in
   `src/rl_service/rl_service/loader.py` with that adapter (the approval
   guard stays first).
3. Package the weights: `MANIFEST.json` with `kind: sb3_ppo`,
   `trained: true`, `artifact: <file>.zip`, its `sha256`, and an approval
   record (section 5.2).
4. Fly it with `RL_POLICY_DIR=… scripts/ci_e2e.sh rl_land`, then in CI.

Training itself is described in
[rl_mission_and_training_guide.md](rl_mission_and_training_guide.md#3-how-to-train).
