# RL mission and training guide

This is the practical guide to how the mission code runs today, when an
external RL client can take control, what the two landing policies see and
command, how training is planned, what is not built yet, and what you can
run now.

It follows the code on `cursor/short-default-mission-aed7` (`1b71bc0`).
Where the [integration plan](plans/rl_integration_plan.md) still differs from
the code, this page says so and follows the code.

Related pages: the ROS contract in [rl_interface.md](rl_interface.md), the
container diagram in [architecture.md](architecture.md), the plan in
[plans/rl_integration_plan.md](plans/rl_integration_plan.md), and commands in
the [repository README](../README.md).

Pinned stack: PX4 v1.18.0 SITL, Gazebo Harmonic (`gz_rc_cessna`, world
`pad` for the short flight, `demo` for the demo profile and for RL), ROS 2
Jazzy, Micro XRCE-DDS Agent v2.4.3, `px4_msgs` v1.18.0.

There is **no trained policy** in this repository. The shipped flight is
`profile: short`: PX4 flies a 1 km leg and lands, twice in CI, with
`/rl_landing/reset` between the two disarms. Gazebo stays up. The RL is not
in that loop. `rl_service` flies a deterministic baseline when the profile
is `rl`.

---

How the RL plugs into the running simulation, with the exact commands, is in
[rl_simulation_connection.md](rl_simulation_connection.md).

## Current RL status: shell vs. trained policy

What is on `main` now is the **RL shell**, not a flying or trained agent.

The shell is:

- The two environment cores, `LandingEnv` (air) and `TouchdownEnv` (ground).
  They define the observations, actions, reward, success and failure, and
  the pitch boxes and rate limit. These are unit-tested.
- A Stable-Baselines3 PPO wrapper, `LandingPPOAgent` in
  `src/rl_agent/rl_agent/agent.py`, that can build, save, load, and
  `predict` a policy. It is wired only to the air Gymnasium adapter
  (`GymnasiumLandingEnv`). The ground adapter (`GymnasiumTouchdownEnv`)
  exists, but there is no matching PPO wrapper for it yet.
- That wrapper still needs a simulator `LandingBackend`. None is bundled.
  Running `agent.py` as a script only prints that training is not started.

There is **no trained policy** in the repository (no weights, no
`APPROVED.json`). Nothing in the default workflow learns.

What does fly in SITL is the **RL service pipeline** with a deterministic
baseline policy (`src/rl_service`, CI job `e2e-rl`, `final_mode: rl_land`):
hashed artifact load, 20 Hz inference, `RlCommand` through `rl_gate` into
PX4 Offboard, touchdown, `RL_ROLLOUT`, stop and disarm. A trained PPO would
plug in behind the same `Policy` interface once an SB3 adapter exists. See
[e2e.md](e2e.md#the-rl-end-to-end-test-rl_land-ci-job-e2e-rl).

CI's merge-gating flight is `short`: PX4 flies the short mission to disarm,
`/rl_landing/reset` puts a new model on the pad, and the same mission flies
again. `fake_rl` is scaled to 0 for that job. `e2e-rl` is separate and
`continue-on-error`. Other e2e modes (`px4_land` / `demo`, `integration`,
`nominal`, `failure`) run locally or via `workflow_dispatch`. `nominal` and
`integration` use the scripted `fake_rl` stub. That stub exercises the
handshake, Offboard takeover from the loiter, and (in `nominal`) handover
to PX4 at the approach gate. It is not a learned policy.

What a trained policy still does not have:

1. **Weights.** `rl_service` loads a policy directory and refuses an
   unapproved PPO. The packaged artifact is the hand-written baseline
   (`LEG`, `FINAL`, `FLARE`, `ROLLOUT` in `baseline_policy.py`), not a
   network. The mission does not publish a landing-phase field. The
   baseline picks the phase itself.
2. **An online trainer.** `rl_agent` does not talk to ROS, PX4, or Gazebo.
   The intended loop is to train there, fly an episode through
   `/rl_landing/*`, and call `/rl_landing/reset` between episodes.
3. **The pitch and throttle path is already in the gate.** A finite
   `RlCommand.pitch_rad` is clamped and forwarded as `pitch_direct`.
   `RlCommand.throttle` is forwarded as `throttle_direct` only together
   with that pitch, and it is clamped to `throttle_max` (0.35). The
   airframe has no brakes.

The weights must still pass the acceptance gate in §3.5 and get owner
sign-off before they may run in merge CI.

---

## 1. How the mission works at runtime

The mission service is the only component that commands the aircraft. An RL
client never talks to PX4 directly. It publishes on `/rl_landing/*`; the
mission validates, clamps, and forwards accepted setpoints.

### 1.1 Services

The Compose file is `docker/compose.yaml` (included by the root
`compose.yaml`). Profiles compose the stack:

| Service | Profile | Role |
|---|---|---|
| `micro_xrce_agent` | cpu / gui / gpu | UDP XRCE-DDS agent on port 8888. PX4's ROS 2 client talks to this, not to ROS directly. |
| `px4_sitl` | cpu / gui / gpu | PX4 v1.18 SITL + Gazebo Harmonic, airframe `4003` / `gz_rc_cessna`. Healthcheck must pass before anything else starts. |
| `clock_bridge` | cpu / gui / gpu | `ros_gz_bridge` of Gazebo `/clock` into ROS 2 `/clock`. Shares `px4_sitl`'s network namespace and `GZ_PARTITION` (`fwrl`) so gz-transport discovery works. Healthy only after a `/clock` message has actually arrived in ROS. |
| `mission_service` | cpu / gui / gpu | ROS 2 node `mission_node`. State machine, RL gate, Offboard stream, MAVLink ground setup. Waits for PX4 and `clock_bridge` to be healthy. |
| `fake_rl` | test | Scripted RL client (`fake_rl_node`) that implements the handshake and nine scenarios. |
| `e2e_grader` | test | Records topics and writes a grade JSON. The runner exits with this container's code. |
| `gz_gui`, `qgc` | gui (gpu for QGC too) | Local desktop only. Not started in CI. |

ROS nodes share `ROS_DOMAIN_ID` (default 0) and, in Compose, `USE_SIM_TIME=true`.
All of them must use the same clock; mixed clocks make `rl_gate` reject every
command as stale.

### 1.2 Startup

Typical bring-up, all times in sim seconds once `/clock` is flowing:

1. `micro_xrce_agent` becomes healthy (process up, UDP 8888 listening).
2. `px4_sitl` starts, loads `includes/px4_params/gps_only_fw.params`, connects
   to the agent, and the healthcheck passes (PX4 and Gazebo are up). Restart
   is bounded (`PX4_MAX_RESTARTS`, default 3).
3. `clock_bridge` starts in `px4_sitl`'s network namespace and is marked
   healthy only after ROS has seen `/clock`.
4. `mission_service` starts `mission_node`, reads
   `src/mission_service/config/mission.yaml` (overridable with
   `MISSION_CFG__SECTION__KEY` and `MISSION_FINAL_MODE`).
5. On the first tick it leaves `IDLE` for `PREFLIGHT_CHECKS`. If configured
   (the default), it runs a one-shot MAVLink **ground setup**: parameter
   read-back plus upload of the landing pattern.
6. When position, EPH/EPV, home, PX4 preflight, and ground setup are all OK,
   it goes to `ARM`: `CMD_NAV_TAKEOFF` toward the loiter centre, then arm.
7. With the `test` profile, `fake_rl` and `e2e_grader` start after
   `mission_service` is healthy.

The node ticks the state machine at 20 Hz, streams Offboard heartbeats at
10+ Hz when enabled, publishes `/rl_landing/observation` at 20 Hz and
`/rl_landing/status` at 2 Hz.

### 1.3 State machine

States are `MissionState` in `src/mission_service/mission_service/model.py`
and are published on `/rl_landing/status` (stable numeric values).

There are **three mission profiles**. The shipped yaml default, and CI's
gating e2e, is `short`: takeoff, the 1 km leg, PX4 landing, disarm. `demo`
is the loiter-then-RTL flight. `rl` is the Offboard path below. `short`
goes from `TAKEOFF` to `APPROACH` and does not enter `LOITER_WAIT_RL`.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> PREFLIGHT_CHECKS: PX4 link up
    PREFLIGHT_CHECKS --> ARM: preflight OK
    PREFLIGHT_CHECKS --> ABORTED: setup failed or timeout
    ARM --> TAKEOFF: armed in AUTO_TAKEOFF
    ARM --> ABORTED: arm failed
    TAKEOFF --> APPROACH: short profile, altitude reached
    TAKEOFF --> LOITER_WAIT_RL: demo or rl, altitude reached
    TAKEOFF --> ABORTED: timeout on ground
    TAKEOFF --> FAILSAFE_RTL: timeout airborne

    state "LOITER_WAIT_RL" as L
    L --> RL_GUIDED_APPROACH: TAKEOVER + 10 valid cmds + Offboard
    L --> APPROACH: px4_land, 10 s hold done
    L --> FAILSAFE_RTL: loiter or takeover timeout

    RL_GUIDED_APPROACH --> LANDING: inside handover gate\n(px4_mission_landing)
    RL_GUIDED_APPROACH --> LANDED: PX4 reports landed\n(rl_full only)
    RL_GUIDED_APPROACH --> FAILSAFE_LOITER: silent, abort, geofence,\nPX4 left Offboard

    FAILSAFE_LOITER --> RL_GUIDED_APPROACH: re-handshake, attempts left
    FAILSAFE_LOITER --> FAILSAFE_RTL: not recovered or attempts used
    FAILSAFE_LOITER --> FAILSAFE_HOLD: final_action is hold

    APPROACH --> FAILSAFE_RTL: WP2 reached (demo)
    APPROACH --> LANDED: short profile, PX4 lands the mission
    LANDING --> LANDED: PX4 touchdown
    FAILSAFE_RTL --> LANDED: RTL touchdown
    LANDED --> DISARMED: disarmed
    FAILSAFE_HOLD --> FAILSAFE_HOLD: wait for operator
    ABORTED --> ABORTED: disarm if on ground
```

| State | What the aircraft is doing |
|---|---|
| `IDLE` (0) | Link just came up. Immediately advances. |
| `PREFLIGHT_CHECKS` (1) | Wait for EKF, home, PX4 preflight, and optional MAVLink ground setup. |
| `ARM` (2) | Takeoff mode, then arm. Failures on the ground go to `ABORTED`. |
| `TAKEOFF` (3) | PX4 AUTO.TAKEOFF. `short` climbs to 30 m toward WP1, 400 m east. `demo` and `rl` climb to 80 m toward the loiter centre 500 m north of home. |
| `LOITER_WAIT_RL` (4) | `DO_REPOSITION` loiter, 120 m radius, 80 m AGL. Once the loiter is captured (radius within 30 m, altitude within 10 m, `nav_state` AUTO.LOITER), `ready_for_rl` becomes true (unless `px4_land` is on). |
| `RL_GUIDED_APPROACH` (5) | PX4 is in Offboard. The mission forwards gated RL setpoints. |
| `LANDING` (6) | Default path: the mission has sent `DO_LAND_START` and stopped the Offboard stream. PX4 flies the uploaded straight landing pattern and flare. |
| `APPROACH` (13) | `short`: AUTO.MISSION through the 1 km leg and the PX4 landing. `demo`: waypoint 1 then waypoint 2, then RTL. No Offboard on either. |
| `LANDED` (7) | On the ground. PX4 auto-disarms after `COM_DISARM_LAND` (2 s in the param file), or the mission nudges a disarm. |
| `DISARMED` (8) | Terminal success. |
| `FAILSAFE_LOITER` (9) | Offboard stopped, loiter here, new `session_id`, RL may take over again (max 2 attempts). |
| `FAILSAFE_RTL` (10) | `CMD_NAV_RETURN_TO_LAUNCH`. With `RTL_TYPE` 1, PX4 uses the uploaded landing pattern on the same runway. |
| `FAILSAFE_HOLD` (11) | Terminal: keep loitering, operator action required (`failsafe.final_action: hold`). |
| `ABORTED` (12) | Terminal failure on the ground (preflight, arm, or takeoff timeout). |

Default geometry from `mission.yaml` (`profile: short`):

- WP1 400 m east of the home used at upload, 30 m AGL. WP2 1400 m east, 30 m AGL. `NAV_LAND` about 1743 m east (30 m on a 5° glide past WP2).
- World `pad`. No loiter.

`demo` and `rl` still use the runway target:

- Loiter centre: 500 m north of home, radius 120 m, 80 m AGL.
- Touchdown: 47.397742 N, 8.546923 E (100 m east of the SITL default home), runway heading 90° (east), 300 m × 30 m, 5° glide slope.
- Approach / handover gate: 400 m before touchdown, about 35 m AGL (`400 * tan(5°)`).
- Demo waypoints: WP1 700 m before touchdown at 40 m AGL, WP2 320 m at 30 m AGL. Moving this target does not move the short flight.

### 1.4 When the RL code becomes active

This is the important distinction. **The current mission does not take
Offboard at waypoint 1 and does not hold it until the aircraft stops.** That
behaviour is the v3 plan. With `final_mode: rl_land` the state machine now
keeps the RL in Offboard through touchdown (`RL_ROLLOUT`) to the stop; the
`LEG` / `FINAL` / `FLARE` / `ROLLOUT` phases live in the baseline policy
(`src/rl_service`), not in the mission. The default mode below is unchanged.

**What happens on `profile: rl` (`final_mode: px4_mission_landing` is the yaml default for that profile only).** The shipped `short` profile never enters this handshake. It logs RL messages and does not fly them.

1. After the loiter is captured, `/rl_landing/status` has `ready_for_rl=true`
   and a new `session_id`.
2. The client sends `RlRequest{request=TAKEOVER, session_id=...}` and immediately
   streams valid `RlCommand`s at 10–20 Hz.
3. The mission starts the Offboard stream (`OffboardControlMode` with
   `velocity=true`, plus the last setpoint). Commands are accepted during
   this warm-up even though PX4 is still in loiter.
4. After `warmup_commands` (10) accepted commands, the mission sends
   `CMD_DO_SET_MODE` Offboard (bounded retries, 5 s). When `nav_state` is
   Offboard (14), the state becomes `RL_GUIDED_APPROACH` and
   `rl_in_control` is true.
5. The client steers toward the **approach gate** (400 m before touchdown,
   centreline, ~35 m AGL, course within 20°, EAS 12–20 m/s).
6. Once inside that gate, the mission sends `DO_LAND_START`, **stops the
   Offboard stream**, and goes to `LANDING`. Later commands are rejected
   (`NOT_IN_CONTROL`). PX4 flies the flare and touchdown.

**`final_mode: rl_full` (experimental, set with `MISSION_FINAL_MODE=rl_full`):**
there is no handover. The RL stays in Offboard until PX4 reports `landed`,
then the mission stops the stream and goes to `LANDED`. There is still no
rollout, taxi, stop-and-disarm law, and no per-phase throttle path.

**`profile: demo` (was `px4_land.enabled=true`; not the CI default):** no handshake, no Offboard.
The aircraft loiters 10 s, flies WP1 then WP2, then RTL. Any `RlCommand`
on the WP1–WP2 leg is logged and ignored. The CI default is `short`, which
also ignores RL commands and lands from the uploaded mission instead of RTL.

**The SITL spike** (`scripts/rl_land_spike.py`, CI workflow `rl-land-spike`)
is a separate experiment. It flies the stock mission to the loiter, **stops
`mission_service`** so it cannot fight Offboard, then holds Offboard itself
until the aircraft is slow. That is how Offboard-until-stop was measured. It
is not the mission service path.

What an accepted command actually flies, via `px4_bridge.py`:

- `FixedWingLateralSetpoint`: course, optional airspeed-direction, optional
  lateral acceleration.
- `FixedWingLongitudinalSetpoint`: altitude AMSL (height above touchdown plus
  the touchdown AMSL) or height rate, optional EAS, optional `pitch_direct`.
- `throttle_direct` is forwarded only when `pitch_rad` is finite, from
  `RlCommand.throttle`, clamped to `throttle_max`.

`/fmu/in` timestamps are set to 0 so PX4 writes its own `hrt` clock.
Non-zero host stamps drift under `PX4_SIM_SPEED_FACTOR` > 1 and PX4 then
drops Offboard (`COM_OF_LOSS_T`).

### 1.5 Safety gates, clamps, and fallbacks

`rl_gate` either accepts a command (and may clamp fields) or rejects it with
a stable reason string (`NOT_IN_CONTROL`, `WRONG_SESSION`, `STALE`,
`FUTURE_STAMP`, `OUT_OF_ORDER`, `NO_LATERAL`, `NO_LONGITUDINAL`, `BAD_RANGE`,
`NON_FINITE_TIME`). Link loss drops commands as `PX4_LINK_LOST`.

Configured clamps (`mission.yaml` / `rl_interface.limits`):

| Field | Limit |
|---|---|
| EAS | 12–20 m/s |
| Height rate | −4 to +3 m/s (wins over altitude if both are set) |
| Altitude above touchdown | 15–200 m (the floor is skipped in `rl_full` once along-track is inside the gate) |
| Lateral acceleration | ±6 m/s² |
| Geofence | 2000 m from the touchdown point |
| Pitch | See the phase boxes below. Rate-limited to 10 °/s. NaN pitch leaves TECS in charge. |

Pitch boxes, from `pitch_limits.py`, match the `gz_rc_cessna` airframe
(`FW_P_LIM_MIN/MAX`, `FW_LND_FL_PMIN/MAX`). PX4 does **not** apply
`FW_P_LIM_*` to `pitch_direct` in Offboard, so the gate is the safety net:

| Phase | Pitch box |
|---|---|
| GLOBAL (default / leg) | −15° to +30° |
| FINAL | −15° to +15° |
| FLARE, TOUCHDOWN, ROLLOUT | +2.5° to +15° |

The mission today always calls the gate with the default (`GLOBAL`) phase.
The tighter boxes are already in the RL environments and will matter once
`rl_land` phases exist.

Handover to PX4 landing (default mode) requires all of: along-track within
80 m of the 400 m gate, cross-track within 25 m, height within 12 m, course
within 20°, EAS 12–20 m/s.

Fallbacks while the RL is in control (or during warm-up):

| Event | Reaction |
|---|---|
| No `TAKEOVER` within 120 s of loiter capture | Final action (default RTL) |
| `TAKEOVER` but no valid command for 0.5 s | Warm-up cancelled; still waiting in loiter |
| Offboard switch refused | Warm-up cancelled, hold here |
| No valid command for 0.5 s while in control | `FAILSAFE_LOITER` (`RL_LOST:…`) |
| `ABORT` or `RELEASE` | `FAILSAFE_LOITER` (counts an attempt) |
| PX4 leaves Offboard on its own | Do not fight it; `FAILSAFE_LOITER` |
| Geofence | `FAILSAFE_LOITER` |
| Not recovered in 30 s, or 2 attempts used | RTL (or hold, if configured) |
| Mission process dies in Offboard | After `COM_OF_LOSS_T`, PX4 applies `COM_OBL_RC_ACT` (Hold) |

The planned per-phase go-around (RTL above a decision height, a mission
`safety_landing` law below it) is **not implemented**. Today every RL loss
in `RL_GUIDED_APPROACH` loiters, then RTL.

### 1.6 Sim time at 4×

Faster-than-realtime is supported on v1.18. Three things must stay together
([PX4 ROS 2 guide](https://docs.px4.io/v1.18/en/ros2/user_guide.html)):

1. `clock_bridge` publishes ROS `/clock` from Gazebo.
2. Every ROS node sets `use_sim_time` (`USE_SIM_TIME=true` in Compose).
3. `UXRCE_DDS_SYNCT 0` in the PX4 params.

Then a 20 Hz timer, the pitch-rate `dt`, the grader stop window, and
`rl_gate` age checks are all in **Gazebo seconds**. At 4× they stay 20 Hz
of sim time, not 5 Hz of wall time.

CI e2e and `.env.example` both default to `PX4_SIM_SPEED_FACTOR=4`
(`scripts/ci_e2e.sh`, default local compose up). Set `1` for a realtime
interactive run. A spike ladder on 29 Nov 2026 (Tehran) showed 4× matching
1× on sim-time landing (about 50 s vs 49 s), Offboard held to the stop, and
gravity preserved (the v1.17 `set_physics` gravity bug is fixed upstream in
v1.18.0). After that, CI flies only 4×.

---

## 2. RL inputs and outputs

Two policies are planned. The mission (once `rl_land` exists) will pick
between them from the landing phase. Both cores live in `src/rl_agent` and
are already unit-tested. They do not fly a vehicle; a backend, when one
exists, only returns telemetry.

Every observation is divided by a per-channel scale and clipped to
`[-1, 1]`. Actions are a `Box` in `[-1, 1]` and are then mapped to
engineering units.

### 2.1 Air policy — `LandingEnv`

Flies the approach (plan: WP1 → WP2 → flare point). Default episode end
(`TERMINAL_MODE=approach_gate`) is the 400 m approach gate, not touchdown.
`TERMINAL_MODE=path_end` (C5) ends at an optional reference-path end
instead.

**18 observations**, keys and scales from `RLConfig`:

| # | Key | Scale | Meaning |
|---|---|---|---|
| 0 | `runway_along_m` | 1000 m | Metres still before touchdown (positive on approach) |
| 1 | `runway_cross_m` | 200 m | Metres right of the extended centreline |
| 2 | `height_error_m` | 200 m | Actual height minus the nominal glide-path height |
| 3 | `distance_to_touchdown_m` | 2000 m | Horizontal distance |
| 4 | `roll_rad` | π | |
| 5 | `pitch_rad` | π/2 | |
| 6 | `yaw_error_rad` | π | Heading minus runway heading, wrapped |
| 7 | `course_error_rad` | π | Course minus runway heading, wrapped |
| 8–10 | `roll_rate_rps`, `pitch_rate_rps`, `yaw_rate_rps` | 1 rad/s | Body rates (FRD) |
| 11 | `groundspeed_mps` | 30 m/s | |
| 12 | `airspeed_eas_mps` | 30 m/s | Must be finite and > 0 |
| 13–14 | `wind_north_mps`, `wind_east_mps` | 20 m/s | Missing or invalid wind becomes 0 |
| 15–16 | `pitch_limit_min_rad`, `pitch_limit_max_rad` | π/2 | Current phase box |
| 17 | `pitch_rate_limit_rps` | 1 rad/s | Step limit (10 °/s) |

**4 actions**, mapped in `LandingEnv.map_action`:

| # | Action in [-1, 1] | Becomes |
|---|---|---|
| 0 | Course correction | Runway heading ± 30° |
| 1 | Altitude correction | Nominal glide height ± 15 m, then clipped to 15–200 m (or the path endpoints, if a C2 path is set) |
| 2 | Target EAS | 12–20 m/s |
| 3 | Pitch | Mapped into the phase box, then rate-limited the same way `rl_gate` is |

The mapped command sets `course_rad`, `altitude_m`, `equivalent_airspeed_mps`,
and `pitch_rad`. Unused fields are NaN.

**Reward** (weights in `RLConfig`): progress toward the gate, minus
cross-track, height error, course error, and EAS error, minus pitch-margin,
saturation, overshoot, and step penalties. Terminal: +100 on success, −100
on failure.

**Success:** at the gate (or path end) within the same corridor the mission
uses for handover (along ±80 m, cross ±25 m, height ±12 m, course ±20°,
EAS 12–20 m/s).

**Failure:** invalid position or telemetry, geofence, missing the gate
(along already past the gate window without being in the corridor), or
passing the touchdown point (`along < 0`). Time limit (2000 steps) truncates.

### 2.2 Ground policy — `TouchdownEnv`

Flies flare through touchdown, rollout, and taxi to a stop (C4).

The plan text said "14 dims" and a pitch box of −2° to +12°. **The code is
different, on purpose.** The module keeps every listed feature (the three
phase flags plus the ground-contact flag make 15 scalars, not 14) and then
appends the same three pitch-limit channels as the air env, so
`OBSERVATION_DIM` is **18**. Pitch is mapped into the airframe flare box,
**+2.5° to +15°**, not −2° to +12°.

| # | Name | Scale | Meaning |
|---|---|---|---|
| 0 | `along_to_stop_m` | 100 m | Metres still short of the stop point. Negative means past the target (the aircraft cannot reverse). |
| 1 | `cross_m` | 30 m | |
| 2 | `height_agl_m` | 15 m | |
| 3 | `vertical_speed_mps` | 5 m/s | ENU, positive up. Sink at contact is `max(0, −vertical_speed)`. |
| 4–5 | `groundspeed_mps`, `airspeed_eas_mps` | 20, 25 m/s | EAS may be 0 on the ground |
| 6–8 | `pitch_rad`, `roll_rad`, `yaw_error_rad` | π/2, π/2, π | |
| 9–10 | `pitch_rate_rps`, `roll_rate_rps` | 1 rad/s | |
| 11 | `ground_contact` | 1 | 0 or 1 |
| 12–14 | `phase_flare`, `phase_ground`, `phase_taxi` | 1 | One-hot. `ground` maps to the TOUCHDOWN box, `taxi` to ROLLOUT. |
| 15–17 | pitch box min/max and rate limit | π/2, π/2, 1 | |

**3 actions:**

| # | Action in [-1, 1] | Becomes |
|---|---|---|
| 0 | Pitch | +2.5° to +15°, then rate-limited |
| 1 | Throttle | 0 to 0.35 |
| 2 | Course offset | ±10° |

**Reward terms** (summed each step; names are in `reward_terms`): coast-speed
tracking against \(v_\mathrm{ref}(d)=\sqrt{2 a_\mathrm{coast} d}\) with
\(a_\mathrm{coast}=3.38\,\mathrm{m/s^2}\) (a starting number, not a sysid
result), small cross-track and throttle-use penalties, pitch-band / margin /
saturation / step, extra penalty for throttle on the ground when already
stopped or already past the target, a large sink-at-contact penalty, a bounce
penalty (later sample above 0.5 m AGL), and an overrun penalty. On every
termination a terminal \(-|e_\mathrm{stop}|\) is added once.

**Success:** groundspeed < 0.2 m/s held for 2 s, `|along| ≤ 3 m`,
`|cross| ≤ 3 m`, touchdown sink ≤ 1.0 m/s, no bounce.

**Failure:** sink > 2 m/s, more than 10 m past the target while still
moving, `|cross| > 15 m`, pitch below the phase floor on the ground, roll
> 10° below 2 m AGL. A halt outside the success box is
`stop_outside_tolerance`. 800 steps truncates (`time_limit`).

### 2.3 What the running stack publishes today

The live ROS contract is unchanged in shape from [rl_interface.md](rl_interface.md).
`RlObservation` does **not** yet include `landing_phase`, `height_agl_m`,
`vertical_speed_mps`, land-detector flags, or a reference path. `RlCommand`
has `pitch_rad` but not `throttle`. `RlStatus` has no `RL_ROLLOUT` and no
`landing_phase`. A client you write today follows that ROS contract, not
the 18-dimensional gym vector. The gym vector is what a future `rl_service`
will build from those topics (and from the extra fields still to be added).

---

## 3. How to train

This section is the intended path from
[plans/rl_integration_plan.md](plans/rl_integration_plan.md) §3. **None of
the training scripts exist in the repo yet.** You cannot start a PPO run
on `main` today. The numbers below are plan estimates, not measured times.

### 3.1 Why not train in Gazebo

A landing episode in SITL is minutes of sim time, even at 4×, and PPO needs
on the order of millions of steps. The plan is to train against a fast
kinematic / simplified-dynamics backend in a future `src/rl_training`
package, then only evaluate a candidate in PX4 SITL.

### 3.2 Backend and system identification (to build)

- **Air:** longitudinal point mass with \(C_L(\alpha)\), \(C_D\), a
  first-order pitch response, and throttle-to-thrust.
- **Ground:** spring-damper contact, rolling friction plus aerodynamic
  drag, bounce, and a measured contact sink. `gz_rc_cessna` has no wheel
  brakes and no wheel steering, so the model should not pretend it can
  stop short or taxi sideways.
- **`sysid.py`:** fit those parameters from SITL ulogs (spike and nominal
  flights; the accepted baseline rolled about 25 m after a touchdown past
  the target).

### 3.3 Domain randomisation (to build)

±20% on friction, drag, mass and thrust; wind; GPS-only height noise
(σ about 0.3–1 m); 0–2 steps of command delay. The aim is a policy that
still works when it is first dropped into SITL.

### 3.4 Planned training commands

Stable-Baselines3 PPO, eight parallel environments, CPU only. Hyperparameters
already live in `RLConfig` (`LEARNING_RATE=3e-4`, `N_STEPS=2048`,
`BATCH_SIZE=64`, `N_EPOCHS=10`, `GAMMA=0.99`, `GAE_LAMBDA=0.95`,
`CLIP_RANGE=0.2`).

```text
# Planned; these scripts are not in the tree yet.
python3 train.py --policy air
python3 train.py --policy ground
python3 evaluate.py --backend kinematic
python3 evaluate.py --backend sitl
```

`rl_service` (also not built) would load an approved policy pair and, from
`landing_phase`, choose the air or ground network, map the action, and
publish `RlCommand`. An unapproved hash should exit with code 2. There is
no random-init path in the image, by design.

### 3.5 Acceptance gate (planned, before a policy may fly in merge CI)

**Kinematic, 500 randomised episodes:**

- at least 99% with touchdown sink ≤ 1.5 m/s
- at least 95% stopped within ±5 m along and ±3 m cross
- 0 overruns beyond 10 m, 0 runway excursions
- no worse than the deterministic baseline
- pitch limiter intervenes on fewer than 1% of steps (`accepts_pitch_limits`)

**SITL:** 5 consecutive `rl_land` passes, an evaluation report, and owner
sign-off. Hashes then go into `APPROVED.json`. Only after that may the
policy fly in merge-gating CI.

A realistic SITL stop target, given the model has no brakes, is about
±3–5 m along and ±3 m cross. The first CI gate in the plan is ±10 m along.

### 3.6 Compute estimates (not measured)

These are the plan's CPU-only figures. Treat them as a planning range:

| Work | Estimate |
|---|---|
| Air policy | about 10–60 minutes on 8 cores |
| Ground policy | 2–5 M steps, about 0.5–1.5 hours on 8 cores |
| A hyperparameter sweep | a few CPU-hours |
| SITL acceptance (10 flights) | about 2 hours (shorter at 4× than the original 10 min/flight figure) |
| GPU | not required |

---

## 4. What still needs to be built

| Item | Status |
|---|---|
| Mission state machine, `rl_gate`, Offboard stream, failsafes, fake RL, e2e grader | In the repo and used in CI |
| `rl_landing_interfaces` (`RlObservation`, `RlCommand` with `pitch_rad`, handshake) | In the repo. Missing planned fields: `throttle`, `landing_phase`, height AGL, land-detector flags, reference path |
| `LandingEnv` / `GymnasiumLandingEnv` (C1–C3, C5) and `TouchdownEnv` (C4) | In `src/rl_agent`, covered by `scripts/ci_rl_unit.sh` |
| Pitch boxes and rate limit, shared by the gate and the envs | In `pitch_limits.py` |
| Faster-than-realtime SITL at 4× with sim time | In the repo (v1.18 includes the gravity fix) |
| SITL spike and `rl_land` Offboard-until-stop grader check | In the repo. The mission does not yet satisfy `rl_land` |
| `src/rl_training`, air/ground dynamics, `sysid.py` | **Not present** (`tests/support/kinematic_mock.py` is only a contract-test stub) |
| `train.py`, `evaluate.py`, `Px4SitlBackend` | **Not present** |
| `rl_service` with a real policy, `APPROVED.json`, policy-hash guard | **Not present** |
| Deterministic full-landing baseline (flare law, taxi PI, no throttle past the target) | **Not present**. `fake_rl.brain.guidance` is only a lookahead to the approach gate |
| Mission `rl_land` phases, `RL_ROLLOUT`, per-phase gate, `safety_landing.py` | **Not present**. `final_mode: rl_full` only keeps Offboard until `landed` |
| Forward `throttle_direct` from an `RlCommand.throttle` | **Not present** (`px4_bridge` always sends NaN) |
| `COM_DISARM_LAND=-1` (mission disarms after a stop) | **Not done**. The param file has `COM_DISARM_LAND 2.0` |
| Simulated downward rangefinder (EKF stays GPS-only) | **Not present** |
| Wheel brakes in the Gazebo model | Rejected unless you approve a sim-only override |

Suggested next PR, when you want it: the training backend, sysid from
existing ulogs, then `train.py` / `evaluate.py`. A parallel mission PR
would add `rl_land` phases and the interface fields above.

---

## 5. How to use what you have now

Requirements: Linux x86_64, Docker Engine 24+ with Compose v2. The first
`px4_sitl` build compiles PX4 and takes a while. Copy `.env.example` to
`.env` first (`HOST_UID` / `HOST_GID` should be your `id -u` / `id -g`;
the helper scripts fill that in).

### 5.1 Local stack

```bash
cp .env.example .env
# HOST_UID/HOST_GID: use your id -u / id -g (helper scripts fill that in).
# Defaults: COMPOSE_PROFILES=cpu,e2e, E2E_MODE=short, PX4_SIM_SPEED_FACTOR=4.

scripts/ci_build.sh
# or: docker compose --profile cpu --profile test build

# Default mission: two short flights, reset between disarms, exit = grader.
# Compose has no YAML for --exit-code-from; profiles come from .env.
docker compose up --abort-on-container-exit --exit-code-from e2e_grader

# Headless stack only (no grader)
COMPOSE_PROFILES=cpu scripts/run.sh cpu
# or: COMPOSE_PROFILES=cpu docker compose up

# Gazebo GUI + QGroundControl
xhost +local:docker
scripts/gui_up.sh

docker compose logs -f mission_service
docker compose --profile cpu --profile test --profile e2e --profile gui down
```

Flight artefacts land in `./artifacts/<RUN_ID>/` (mission JSON logs, the
grader report, PX4 ulogs when the copy succeeds).

### 5.2 End-to-end flights and the spike

The same short dual-flight is the default `docker compose up` in §5.1.
`scripts/ci_e2e.sh` still exports `PX4_SIM_SPEED_FACTOR=4` unless you set it,
resets the world, starts `cpu` + `test`, and exits with the grader (CI path;
unchanged). Mode `px4_land` / `short` does not start `fake_rl`.

```bash
# CI / scripted path (same grade as default compose up)
scripts/ci_e2e.sh short
# or: python3 scripts/e2e_runner.py --mode short --retries 0 --timeout 900

# The earlier loiter-then-RTL flight (demo profile)
scripts/ci_e2e.sh px4_land

# Takeoff, loiter captured, ready_for_rl. Grader stops there.
scripts/ci_e2e.sh integration

# Fake RL flies to the gate; PX4 lands. Needs a long loiter first
# (the runner sets FAKE_RL_TAKEOVER_DELAY_S=80).
scripts/ci_e2e.sh nominal

# Safe-fallback scenarios (dropout is the default)
scripts/ci_e2e.sh failure dropout
scripts/ci_e2e.sh failure silent
scripts/ci_e2e.sh failure abort

# RL end to end: rl_service (baseline policy) lands in Offboard and
# holds it to the stop. See rl_simulation_connection.md.
scripts/ci_e2e.sh rl_land
```

CI (`.github/workflows/ci.yml`) on every push to `main` and every pull
request: `lint`, `unit`, `rl-unit`, four image builds, then e2e `short`
at 4× (two flights, one reset) and `e2e-rl` (`rl_land`, `continue-on-error`).
A `workflow_dispatch` can pick `px4_land` / `integration` / `nominal` / `failure`.

The Offboard-until-stop spike is a separate workflow,
`.github/workflows/rl-land-spike.yml`, started by hand. Default factor is
4. A dispatch with `speed_factor` 2 or 1 flies only that factor.

```bash
# locally, same path the workflow uses
scripts/ci_rl_land_spike.sh
```

### 5.3 Unit tests (no Docker, no ROS)

```bash
# mission, gate, grader, fake_rl brain, contract tests (kinematic mock)
python3 -m pip install pytest pytest-cov pyyaml numpy gymnasium
scripts/ci_unit.sh

# vendored RL cores only
scripts/ci_rl_unit.sh

# static checks (ruff, mypy, yamllint, hadolint, shellcheck, README presence)
scripts/ci_lint.sh
```

### 5.4 Fake RL stub

`src/fake_rl` is the reference client. Scenarios (`FAKE_RL_SCENARIO`):

| Scenario | Behaviour |
|---|---|
| `nominal` | Handshake, guide to the approach gate, let PX4 land |
| `silent` | `TAKEOVER` but no commands (warm-up must cancel) |
| `garbage` | NaN / impossible values |
| `stale` | Stamps 1 s in the past |
| `too_early` | Commands before ready, never `TAKEOVER` |
| `wrong_session` | Wrong `session_id` |
| `dropout` | Nominal, then silence → `FAILSAFE_LOITER` → RTL |
| `abort` | Nominal, then `ABORT` |
| `blip` | Silent 2 s, then re-handshake on the new session and finish |

The guidance law (`fake_rl.brain.guidance`) is a simple intercept-then-lookahead
to the gate at 15 m/s EAS. It is good enough to exercise the handshake and
the default landing. It is not the planned flare/taxi baseline.

To plug in your own client, follow the minimal example in
[rl_interface.md](rl_interface.md): wait for `ready_for_rl`, send
`TAKEOVER`, stream commands at 10–20 Hz with the current `session_id`,
and stop when `rl_in_control` goes false (or keep going only in `rl_full`).
Join `fwrl_simnet` or use the same `ROS_DOMAIN_ID`, and use sim time.

### 5.5 Logs and ulogs

- `docker compose logs -f mission_service` (JSON lines; `state_transition`,
  `rl_command`, `rl_request`).
- `artifacts/<RUN_ID>/` for the grader JSON, copied logs, and PX4 `.ulg`
  files.
- `scripts/render_ulog_demo.py` plots a ulog (the `docs/media/demo.*` clip
  is a plot of the accepted `px4_land` flight, not a Gazebo recording).

### 5.6 What a "deterministic baseline" is today

In CI, the merge-gating flight is `short`: PX4 flies the short mission
twice, with a reset between the disarms, and the RL is not in the loop.
The accepted touchdown of the older demo flight (`20261121T185816Z`) stopped about 55 m short of the target;
Parsa accepted that stop, and the grader's along-track window is temporarily
60 m. The planned PPO baseline (flare law + taxi) is not in the tree.

---

## 6. Known limitations

- **No trained policy.** Training is offline in `rl_agent`. Between SITL
  episodes, call `/rl_landing/reset` (Gazebo stays up, the next model name
  spawns on the pad, the mission rewinds to item 0).
- **Offboard starts at the loiter** on `profile: rl`, not at WP1. The
  shipped `short` profile never enters Offboard. Under `rl`,
  `px4_mission_landing` ends Offboard at the approach gate; `rl_land`
  holds it through touchdown to the stop (flown by the baseline policy,
  not a trained one).
- **Pitch overshoot.** PX4 does not clamp `pitch_direct` in Offboard. A
  gate and env rate limit of 10 °/s is in place. On the 29 Nov 2026 4×/1×
  ladder, peak pitch was still 26.4° at 4× versus 21.5° at 1× (both inside
  the +30° global box). Further tightening is open work.
- **Ground throttle has little or no effect.** `gz_rc_cessna` wheels are
  free-rolling, with no brakes and no steering. Spike measurements did not
  show useful taxi from `throttle_direct`. `px4_bridge` forwards
  `RlCommand.throttle` only together with a finite pitch, clamped to 0.35. Where the aircraft stops is mostly
  where it touches down plus an unbraked coast (about 25 m in the accepted
  baseline). The RL will have to aim short and creep only if throttle
  later proves usable.
- **`CMD_DO_SET_MISSION_CURRENT` (MAVLink 224)** is logged by PX4 v1.18 as
  unsupported. The upload marks item 0 current and sends
  `MISSION_SET_CURRENT` 0, because a restarted SITL otherwise keeps the
  finished landing item. Mission mode is still `CMD_DO_SET_MODE`
  AUTO.MISSION.
- **GPS-only height.** There is no rangefinder. Expect a few metres of
  vertical error (`epv_m`). That is why the default mode lets PX4 fly the
  flare.
- **`COM_DISARM_LAND` is 2.0 s** in the default params. `rl_land` uses
  `gps_only_fw_rl_land.params` (−1) so the mission disarms after the stop.
- **Go-around floor and decision height** (a 5 m figure was sketched in
  the plan) are not coded and not approved.
- The e2e grader used to fail a race when its first samples were stamped
  at t=0, before `/clock`, and looked tens of seconds in the future. It
  now drops those zero-clock rows (`ef47415`).
- Artifact uploads in CI use `continue-on-error` while the Actions storage
  quota is full (into early December 2026).
- A second `docker compose up` tears down the first project's network.
  Run one stack at a time.

---

## See also

- [rl_simulation_connection.md](rl_simulation_connection.md) — how the RL connects to the sim, and the commands to run it
- [rl_interface.md](rl_interface.md) — ROS topics, units, handshake, reject reasons
- [architecture.md](architecture.md) — containers and the rendered state-machine figure
- [plans/rl_integration_plan.md](plans/rl_integration_plan.md) — v3 design record (C1–C5, training, later PRs)
- [plans/rl_land_spike.md](plans/rl_land_spike.md) — spike measurements and the 4×/1× ladder
- [config_reference.md](config_reference.md) — `mission.yaml` and `.env` keys
- [ci.md](ci.md) — GitHub Actions jobs and `workflow_dispatch`
- [testing.md](testing.md) / [e2e.md](e2e.md) — how tests are organised
- [src/rl_agent/README.md](../src/rl_agent/README.md) — vendored env package
