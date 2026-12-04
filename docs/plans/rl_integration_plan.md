# RL landing integration plan, v3: the RL flies from WP1 to a full stop at the landing point

**Feasibility verdict:** a full RL landing to a stop is feasible in SITL. Stopping *exactly* on the point is not.
- `gz_rc_cessna` has **no wheel brakes and no wheel steering**. Its wheels roll freely, and thrust only pushes forward.
- So where the aircraft stops is set by where it touches down, plus a coast it cannot shorten, plus forward taxi creep under throttle.

A realistic target in SITL is **±3–5 m along-track and ±3 m cross-track**, with the CI gate starting at ±10 m. That needs one experiment first (§1.4): confirming that PX4 accepts throttle in Offboard while the aircraft is on the ground. If that fails, the fallback is sim-only brakes in the model, which needs your approval, or a looser coast-only tolerance of about ±15 m.

**Correction to the context:** the brief said current touchdowns are "~54–58 m short". The repo's own logs show they are **past** the target. In nominal run `20261121T175145Z`, the aircraft was below 1 m at 26 m past the target and stopped 51.6 m past it. So it rolled about 25 m without brakes. Because the aircraft can't reverse, the RL must aim to touch down short of the target and then creep forward.

Your decisions are applied:
- C1–C3 are approved.
- The ZIP is deleted in the extraction commit.
- RL failure flights run nightly and do not gate merges.
- The WP2 handback is gone.

Nothing was built or changed in the repo. The only outside reads were PX4 docs, px4_msgs v1.17.0 and the PX4 Gazebo models, following the repo's upstream-docs rule.

## What changed from v2

| Topic | v2 | v3 |
|---|---|---|
| After WP2 | RL hands back; PX4 lands with RTL | **RL keeps control**: final approach, flare, touchdown, rollout, stop at the landing point |
| PX4 control path | Lateral setpoint plus longitudinal setpoint (course, altitude, EAS through TECS) | The same messages. In flare and on the ground, `pitch_direct` and `throttle_direct` bypass TECS. Per-phase `Longitudinal`/`LateralControlConfiguration` add limits |
| `RlCommand` | 6 guidance fields | Adds `pitch_rad` and `throttle` |
| Phases | Leg only | LEG, FINAL, FLARE, TOUCHDOWN, ROLLOUT, TAXI, STOPPED. The mission decides the phase |
| Mission states | Reused `RL_GUIDED_APPROACH` | Adds `RL_ROLLOUT` (14) and a `landing_phase` field. `final_mode: rl_full` becomes the real path |
| RL core | C1–C3 | C1–C3 (approved), plus **C4** (new `TouchdownEnv`) and **C5** (approach env for the final segment) |
| Policies | One (approach) | Two: an air policy for LEG and FINAL, and a ground policy for FLARE through STOPPED. Plus a deterministic baseline for both |
| Fallbacks | Leg only (resume the mission or RTL) | Per phase: go-around by RTL above decision height; below it, the **mission's own safety flare and rollout law**; on the ground, throttle 0 then disarm |
| PX4 params | Unchanged | `COM_DISARM_LAND` disabled (mission disarms after the stop). Check whether `FW_THR_IDLE` must be 0 |
| Training backend | Point mass in the air | Adds lift and drag, pitch response, thrust and a ground-contact and rolling model, identified from SITL ulogs |
| e2e merge gate | `rl_leg` + baseline, 60 m touchdown gate | `rl_land` + baseline. **Stop error ≤ 10 m, sink ≤ 1.0 m/s, cross ≤ 3 m**. The 60 m gate stays only for the nightly `px4_land` |
| Failure flights | Leg failures nightly | Failures in every phase run nightly, none gate merges |
| First step | Extraction | **PR 0, a SITL spike** on PX4 ground behaviour, because the remaining PRs depend on it |

## 1. Control interface and phases

### 1.1 What PX4 v1.17 and `gz_rc_cessna` support

These are checked facts:
- **Offboard fixed-wing setpoints:** position, attitude with thrust, body rate, thrust and torque, and direct actuator (`ActuatorMotors`/`ActuatorServos`).
- **The v1.17 lateral and longitudinal interface** that the repo already uses: px4_msgs v1.17.0 `FixedWingLongitudinalSetpoint` has `pitch_direct` and `throttle_direct`. When both are finite, they override TECS.
- **Limits:** `LongitudinalControlConfiguration` sets `pitch_min/max`, `throttle_min/max` and sink and climb targets. `LateralControlConfiguration` exists too.
- **DDS topics:** all of these are inputs in v1.17 `dds_topics.yaml`: `/fmu/in/fixed_wing_{lateral,longitudinal}_setpoint`, `/fmu/in/{lateral,longitudinal}_control_configuration`, `/fmu/in/actuator_servos`, `/fmu/in/vehicle_attitude_setpoint`.
- **Wheel steering:** the PX4 wheel controller (`FW_W_EN`) only runs in automatic runway takeoff and the landing rollout, not in Offboard.
- **The `rc_cessna` model:** `LeftWheel`, `RightWheel` and `CenterWheel` are free revolute joints with 0.02 damping. There is **no steering joint and no brake**. Ground steering is only the aerodynamic rudder, which works only at speed.

### 1.2 Recommended control path

Keep one Offboard path (`OffboardControlMode` as today) with the lateral and longitudinal setpoints. Select the longitudinal mode per phase:

| Phase | Who controls | Lateral | Longitudinal | PX4 limits sent by the mission |
|---|---|---|---|---|
| Takeoff, loiter, to WP1 | PX4 | — | — | — |
| **LEG** (WP1→WP2) | RL, air policy | course | altitude (TECS) + EAS | as v2 |
| **FINAL** (WP2 → flare height) | RL, air policy | course | altitude on the WP2 → flare-point path + EAS; climb rate limited | sink target ≤ 3 m/s, throttle 0.05–0.8 |
| **FLARE** (h ≤ ~3.5 m) | RL, ground policy | course, lateral accel ≤ 2 m/s² | `pitch_direct` + `throttle_direct` | pitch −2° to +12°, throttle 0–0.3 |
| **TOUCHDOWN** (contact + 1 s) | RL, ground policy | wings level | pitch hold, throttle 0 forced | throttle 0–0 |
| **ROLLOUT** | RL, ground policy | course hold (rudder only) | pitch −2° to +5°, throttle 0 | throttle 0–0 |
| **TAXI** (only if stopped or slow short of the target) | RL, ground policy | course hold | throttle creep | throttle 0–0.35, only while groundspeed < 3 m/s **and** before the target |
| **STOPPED** | Mission | — | throttle 0, then end the Offboard stream and disarm | — |

**Options considered and rejected:**
- **Offboard attitude or body rates with thrust.** These bypass PX4's lateral and longitudinal limits and change the control mode in mid-flight. Keep them only as a fallback if the `pitch_direct` path behaves badly near the ground.
- **Direct actuators.** There are no wheel or brake actuators to drive, and this would bypass every PX4 limit.

### 1.3 Phase transitions

The mission is the only authority. Transitions use hysteresis and are published as `landing_phase`.

| From → to | Condition |
|---|---|
| LEG → FINAL | WP2 reached (within 15 m, or along ≤ 320 m). No mode change; the reference path switches to WP2 → flare point |
| FINAL → FLARE | `height_agl ≤ flare_alt_m` (3.5 m), or time to touchdown \(h/|\dot h| \le 2.5\) s |
| FLARE → TOUCHDOWN | `land_detected.ground_contact` (to verify for fixed-wing in the spike), or h ≤ 0.3 m with \(|v_z| \le 0.5\) m/s for 0.3 s |
| TOUCHDOWN → ROLLOUT | 1 s after contact, no bounce (h stays below 0.5 m) |
| Bounce (h > 0.5 m after contact) | Back to FLARE once. A second bounce triggers the safety law (§4) |
| ROLLOUT → TAXI | Groundspeed < 3 m/s, and still more than `stop_tol` short of the target |
| → STOPPED | Groundspeed < 0.2 m/s for 2 s. Then the mission sends throttle 0, ends Offboard, disarms, and goes to `DISARMED` |

**Touchdown aim point:** about 35 m before the target. That is the measured 25 m coast plus a margin, because the aircraft can creep forward but never back. `aim_before_target_m` is configurable. The final glide path runs from WP2 (320 m, 30 m) to the flare point, about 5.5°.

### 1.4 PR 0 spike: experiments to run before writing the rest

Run as a SITL script with a report under `docs/plans/`:
1. In Offboard airborne, `pitch_direct` and `throttle_direct` are both accepted, and the configuration limits clamp them.
2. **After touchdown, still in Offboard:** does `throttle_direct` move the aircraft, so taxi works? Does PX4 force idle when landed?
3. With `COM_DISARM_LAND = -1`, PX4 stays armed after landing and the mission can disarm.
4. Timing of the fixed-wing land detector flags (`ground_contact`, `maybe_landed`, `landed`), and whether `ground_contact` is set at all.
5. Coast distance versus touchdown speed, from 3–4 touchdowns.
6. Whether SITL ground truth (`vehicle_local_position_groundtruth`) is in the ulog, for the true metrics in §5.

If experiment 2 fails, the options are a looser coast-only tolerance (about ±15 m), or a sim-only brake joint in a model override under `includes/gz/`, driven by `DO_SET_ACTUATOR`. The brake option needs your approval.

## 2. Interface and RL core changes

### 2.1 Message changes (all additive)

- **`RlCommand`:** add `pitch_rad` (absolute, sent as `pitch_direct`) and `throttle` (0–1, sent as `throttle_direct`).
  - `rl_gate` requires both to be finite in FLARE, TOUCHDOWN, ROLLOUT and TAXI, and rejects them in LEG and FINAL.
  - Each phase has its own clamps. Throttle is forced to 0 when the aircraft is past the target, or faster than the taxi limit.
- **`RlObservation`:**
  - phase and reference path: `landing_phase`, plus `path_start/end_{along,height}_m` (generalising v2's leg fields: WP1→WP2 on the leg, WP2 → flare point on final), `aim_along_m`, `flare_height_m`
  - vertical state: `vertical_speed_mps`, `height_agl_m`
  - land detector flags: `ground_contact`, `maybe_landed`, `landed`
  - The distance to the stop point is `runway_along_m`, because the target is the touchdown point.
- **`RlStatus`:** `landing_phase`, and `STATE_RL_ROLLOUT = 14`.
- **`px4_bridge`:** fills `pitch_direct`/`throttle_direct`, and publishes the two configuration messages on each phase change and at 2 Hz.

### 2.2 RL core changes

| Id | Change | Status |
|---|---|---|
| C1 | `GymnasiumLandingEnv(backend, config=None)` | Approved |
| C2 | Reference path between two optional points, instead of a line through the touchdown point | Approved |
| C3 | Map each action once | Approved |
| C4 | New `rl_agent/touchdown_env.py`: `TouchdownEnv` for FLARE through STOPPED (below) | **Needs approval** |
| C5 | `LandingEnv` gets a configurable terminal: "path end reached" for LEG and FINAL. `touchdown_point_passed` stays a failure only for the air policy, whose episode ends at the flare point | **Needs approval** |

**C4, `TouchdownEnv`:**
- **Observation, 14 dims, normalized:**
  - position: along to the stop point, cross
  - vertical: height AGL, vertical speed
  - speed: groundspeed, EAS
  - attitude: pitch, roll, yaw error, pitch rate, roll rate
  - flags: ground contact, phase one-hot (flare, ground, taxi)
- **Action, Box(3):** pitch (mapped to −2°…+12°), throttle (mapped to 0…0.35), course offset (±10°).
- **Reward:**
  - a large penalty on sink rate at contact
  - penalties for pitch out of band and for bounce
  - progress toward a coast-speed profile \(v_{ref}(d)=\sqrt{2a_{coast}d}\)
  - a terminal \(-|e_{stop}|\)
  - a heavy penalty for overrunning the target
  - small penalties for cross-track and throttle use
- **Success:** stopped (groundspeed < 0.2 m/s for 2 s), with |along| ≤ 3 m, |cross| ≤ 3 m, touchdown sink ≤ 1.0 m/s, and no bounce.
- **Failure:**
  - touchdown sink > 2 m/s
  - more than 10 m past the target while still moving
  - |cross| > 15 m (off the runway)
  - pitch < −3° on the ground, or roll > 10° below 2 m
  - time limit

**Two policies rather than one.** Recommended because:
- flight and ground have very different dynamics and time scales
- their reward terms pull against each other
- each can be validated and given a baseline on its own
- the switch between them is a deterministic mission phase, not something the policy learns

`rl_service` picks the policy from `landing_phase`. The manifest approves both hashes as a pair. A single policy is possible later, with a phase input.

## 3. Baseline controller, training, acceptance

### 3.1 Deterministic baseline (in `rl_service`, flies the CI gate now)

- **LEG and FINAL:** v2's `GuidancePolicy`, following the C2 path. Now WP1→WP2, then WP2 → flare point.
- **FLARE:** an exponential flare. The reference sink is \(\dot h_{ref}=-h/\tau\), with τ ≈ 1.5 s, clipped to −2…−0.3 m/s. Pitch is trim plus \(k(\dot h_{ref}-\dot h)\), and throttle ramps down to 0 by 1 m.
- **TOUCHDOWN and ROLLOUT:** throttle 0, pitch +2°, wings level, hold the course.
- **TAXI:**
  - \(v_{ref}=\min(v_{taxi},\sqrt{2a_{coast}d})\) with a PI loop on throttle
  - cut throttle once \(v^2/2a_{coast}\ge d\)
  - \(a_{coast}\) is estimated online from that flight's rollout deceleration
  - never apply throttle past the target

### 3.2 Training path

The kinematic backend in `src/rl_training` is extended:
- **Air:** longitudinal point mass with \(C_L(\alpha)\), \(C_D\), first-order pitch response, and throttle to thrust.
- **Ground:** spring-damper contact, rolling friction plus aerodynamic drag, bounce, and contact sink measured.
- **System identification:** `sysid.py` fits these parameters from SITL ulogs. The spike flights give touchdown, coast and response data; the nominal run gives a 25 m coast.
- **Randomisation:** ±20% on friction, drag, mass and thrust; wind; GPS-only height noise (σ 0.3–1 m); 0–2 steps of latency.
- **Training runs:** `train.py --policy air|ground` (SB3 PPO, 8 environments), then `evaluate.py --backend kinematic|sitl`.
- **SITL evaluation:** uses `Px4SitlBackend`, one episode per flight.
- **Compute (CPU only, to be measured):**
  - air policy as in v2: about 10–60 min
  - ground policy: episodes of 400–800 steps, 2–5 M steps in about 0.5–1.5 h on 8 cores
  - a sweep is a few CPU-hours
  - SITL acceptance: 10 flights of about 10 min each, about 2 h
  - No GPU.

### 3.3 Acceptance gate before PPO flies, and the untrained-policy guard

**Kinematic, 500 randomised episodes:**
- at least 99% with touchdown sink ≤ 1.5 m/s
- at least 95% stopped within ±5 m along and ±3 m cross
- 0 overruns beyond 10 m, 0 runway excursions
- no worse than the baseline

**SITL:** 5 consecutive `rl_land` passes, with an evaluation report and your sign-off. Then the hashes go into `APPROVED.json`. The PPO flight moves from nightly to merge-gating after 5 nightly passes.

**Untrained policies** are excluded as in v2: the image has no random-init code path, and an unapproved hash means `rl_service` exits with code 2.

## 4. Safety limits and fallbacks per phase

Each phase has its own `rl_gate` profile and PX4 configuration (§1.2). These apply everywhere:
- geofence
- PX4 link loss
- PX4 leaving Offboard: if `snap.failsafe` is set, the mission does not fight PX4
- an RL attempt is one per flight

| Phase | Trigger | Fallback |
|---|---|---|
| LEG | As v2: timeout (0.5 s), invalid commands, `ABORT`, corridor, leg timeout | Resume the PX4 mission at WP2 if there's room (approved), otherwise RTL. PX4 then lands as today |
| FINAL, above `decision_height_m` (10 m) | RL loss, `ABORT`, or an **unstable approach**: \|cross\| > 15 m, glide deviation > 8 m, EAS outside 12–19 m/s, sink > 3 m/s, course error > 15° | **Go-around**: RTL (`RTL_TYPE 1` climbs and flies the PX4 landing pattern) |
| FINAL below DH, FLARE, TOUCHDOWN | RL loss or invalid commands (`ABORT` is ignored below DH) | **Commit to landing.** The mission's own `safety_landing.py` sends setpoints on the same Offboard stream: pitch +4°, throttle 0, wings level. It's deterministic, unit-tested, and independent of `rl_service` |
| ROLLOUT, TAXI | RL loss, \|cross\| > 10 m, past the target, or speed above the taxi limit | Throttle 0 forced, wings level. Wait for STOPPED, then disarm |
| Mission service dies in Offboard | PX4 offboard loss after `COM_OF_LOSS_T` | `COM_OBL_RC_ACT` (Hold). A documented residual risk below DH |

**`mission.yaml`:** a new `rl_land` section, which requires `rl_leg` and `final_mode: rl_full`. It holds:
- geometry: `aim_before_target_m`, `flare_alt_m`, `decision_height_m`
- unstable-approach limits
- per-phase `rl_gate` limits
- `taxi`: `max_throttle`, `max_speed_mps`
- `stop`: speed 0.2 m/s held 2 s, tolerance
- bounce policy

Startup validation exits with code 2 on inconsistencies. **PX4 params:** `COM_DISARM_LAND = -1`, plus read-back of that value.

## 5. Tests and CI

**Unit tests:**
- RL core: C1–C5, including the `TouchdownEnv` observation, actions, every reward term and every termination.
- Kinematic backend physics:
  - coast distance from 13 m/s is 25 m ±20%
  - no ground penetration
  - contact sink is measured
- Baseline:
  - the flare cuts sink below 1 m/s
  - taxi stops within ±3 m in the kinematic model
  - no throttle past the target
- Per-phase `rl_gate`: required fields, clamps, forced-zero rules.
- State machine: every phase transition, bounce, each phase's fallback, the stop and disarm.
- `safety_landing` law.
- Policy factory guard.

**Contract tests** (kinematic closed loop, `MockPx4` upgraded with direct pitch and throttle and the ground model):
- a baseline full landing to a stop
- `fake_rl` with a new `FAKE_RL_FAIL_PHASE` setting (leg, final above DH, final below DH, flare, rollout), each ending in the matching fallback, never `ABORTED`

**Integration** (`rl_service` over ROS 2, the real `MissionStateMachine` and `rl_gate`, the kinematic node, no PX4): a baseline land to stop within ±3 m, plus `fake_rl` dropout above DH and in flare. Latency p95 < 100 ms, command rate ≥ 10 Hz.

**e2e SITL `rl_land`, pass criteria:**

| Check | Criterion |
|---|---|
| Sequence | … APPROACH → RL_GUIDED_APPROACH → RL_ROLLOUT → DISARMED. Phases LEG → FINAL → FLARE → TOUCHDOWN → ROLLOUT (→ TAXI) → STOPPED. No failsafe |
| Leg | As v2 (RMS cross ≤ 10 m, height RMS ≤ 5 m, …) |
| Final | Glide deviation RMS ≤ 3 m, \|cross\| ≤ 10 m, EAS in band, sink ≤ 3 m/s |
| Touchdown | Sink ≤ 1.0 m/s (1.5 m/s is a hard fail), pitch 0–12°, roll ≤ 5°, along between 80 m before and 5 m past the target, \|cross\| ≤ 5 m, no bounce > 0.5 m |
| Rollout | \|cross\| ≤ 5 m throughout; never more than 10 m past the target |
| **Stop** | **\|along\| ≤ 10 m** (tightened to 5 m after tuning, 3 m for PPO), \|cross\| ≤ 3 m, speed < 0.2 m/s held 3 s, then disarmed |

The grader works from EKF data live. A post-flight ulog step reports the same numbers from ground truth, for information only, if the spike confirms the ground-truth topic is logged.

**CI gating:**

| Job | Gates merges? |
|---|---|
| lint, unit, contract, rl-unit, build, integration (kinematic ROS) | Yes |
| e2e `rl_land` + baseline (1 flight, 2 retries) | **Yes** |
| e2e `fake_rl` failures in every phase | No: nightly and on demand (per your decision) |
| e2e `px4_land`, the no-RL baseline with the 60 m gate | No: nightly |
| e2e `rl_land` + PPO | No until 5 nightly passes |

Artifact uploads keep `continue-on-error: true`.

## 6. PR breakdown

All commits by ParsaKhaledi <parsakhaledi1997@gmail.com>. Nothing is merged without your approval, and nothing is built in this run.

0. **SITL spike** (§1.4): a script and a findings report. The remaining PRs depend on its results.
1. **Extract the ZIP** into `src/rl_agent` and delete it in the same commit (approved). Lint, comments, and CI collection of the vendored tests.
2. **RL core:** C1–C3 (approved), then C4–C5 after approval. Update the spec and tests.
3. **Interfaces:** the `msg` changes, `px4_bridge` direct pitch and throttle, the control configuration messages, and the PX4 params change.
4. **Mission:** `rl_leg` (v2), plus `rl_land` phases, per-phase `rl_gate`, `safety_landing`, the fallbacks, the yaml and the validation.
5. **`rl_service`:** phase routing, the two-policy factory with its manifest, and the full-landing baseline.
6. **Kinematics and integration:** the kinematic ground model with system identification, the `MockPx4` upgrade, the kinematic mission node, and the integration CI job.
7. **Image and flights:** the image, compose, the `rl_land` e2e as the merge gate, and the nightly workflow (phase failures, `px4_land`, PPO).
8. **Training:** training and evaluation for the air and ground policies, and `Px4SitlBackend`.
9. **PPO models**, once they pass §3.3.

Docs, READMEs, `graphify update .`, and AGENTS.md / CLAUDE.md / Cursor rule updates go into each PR.

## 7. Open questions

1. Do you approve C4 (`TouchdownEnv`) and C5?
2. Is a stop gate of ±10 m now, tightened to ±5 m after tuning, acceptable? Or do you require tighter?
3. If taxi under throttle doesn't work in Offboard, may I add **sim-only** brakes or nose-wheel steering to an `rc_cessna` override model?
4. Should I add a simulated downward rangefinder (not fused into EKF2) for flare height, or stay GPS-only?
5. Do you approve `COM_DISARM_LAND = -1` with the mission disarming after the stop?
6. Below decision height, should the fallback be the mission's safety flare (my recommendation) rather than an RTL go-around?
7. Still open: the license of the RL code.

## Decisions

Recorded on 2026-11-28, after the v3 text above. That text is unchanged.
Where this section disagrees with an open question or a "needs approval"
line above, this section is the one that applies. The license of the RL
code (question 7) is still open.

| Topic | Decision |
|---|---|
| C4 `TouchdownEnv` | **Approved.** Implemented in this branch after C1–C3, with tests. |
| C5 path-end terminal | **Approved.** Implemented in this branch after C1–C3, with tests. |
| Sim-only brakes or nose-wheel steering | **Not approved.** Do not add them. |
| Stop tolerance | If Offboard ground throttle / taxi works, the stop gate is **±10 m**. If it does not, use a coast-only tolerance of **about ±15 m**. Spike experiment 2 chooses which one. There is no brake fallback. |
| Downward rangefinder | **Approved as a later change.** Planned below. Not implemented in this run. |
| RL failure below decision height | **RTL go-around.** A minimum safe go-around height, under which the mission safety flare is used instead, is proposed below and **needs owner confirmation**. |
| `COM_DISARM_LAND = -1` | **Approved.** The mission disarms after the stop. The shipped params file is not changed in this run; the interfaces change applies it. The spike run writes `-1` into a copy of the params file for that flight only. |
| Nominal Offboard hold | **Hard requirement.** From WP1 takeover through final, flare, touchdown, rollout and taxi until STOPPED (groundspeed under 0.2 m/s, held), the RL keeps PX4 in OFFBOARD. No handback to a PX4 auto mode on the nominal path. Only an RL-failure fallback may leave Offboard. |
| Merge | This branch is a draft. Do not merge it without a later owner approval. |

### Nominal Offboard hold (hard requirement)

On the nominal path the aircraft is in PX4 `NAVIGATION_STATE_OFFBOARD`
(`nav_state` 14) continuously from the WP1 takeover until it is STOPPED:
groundspeed under 0.2 m/s, held (the e2e check uses 3 s, the same hold as
the stop row in §5). That span is final, flare, touchdown, rollout and
taxi. The mission does not hand back to mission, RTL, land, or loiter on
this path. An RL failure is the only reason to leave Offboard (RTL
go-around, or the safety flare below `min_go_around_height_m`).

The spike records this. After the first Offboard it stops sending mode
commands, so a land-detector mode change or an auto-disarm is visible.
`COM_DISARM_LAND=-1` is set for that run. The report row is
`offboard_held_to_stop` in `docs/plans/rl_land_spike.md`.

The e2e grader mode `rl_land` fails when `nav_state` is anything other
than OFFBOARD between the first OFFBOARD sample and STOPPED, or when the
vehicle disarms before that stop. Failure flights stay on mode `failure`
and may leave Offboard. This plan expected the merge-gating flight to stay
`px4_land` until a mission PR flew `rl_land`. On this branch the gating
flight is `short` (two PX4 landings with `/rl_landing/reset` between them).
`rl_land` is the separate `e2e-rl` job. The check is already in
`src/fake_rl/fake_rl/grading.py`, so that later flight cannot pass if it
drops out of Offboard.

### Minimum safe go-around height (needs owner confirmation)

Below `decision_height_m` (10 m in v3) an RL failure is an RTL go-around
(`RTL_TYPE 1` climbs and flies the PX4 landing pattern). That replaces the
v3 row that committed to the safety flare for the whole band below decision
height. A climb from very low height may still be the wrong escape, so this
plan adds `min_go_around_height_m`, **proposed at 5 m and not confirmed**:

| Height AGL | RL failure fallback |
|---|---|
| At or above `decision_height_m` (10 m) | Go-around: RTL |
| Below `decision_height_m` and at or above `min_go_around_height_m` | Go-around: RTL |
| Below `min_go_around_height_m` | Mission safety flare and rollout (`safety_landing.py`) |

`min_go_around_height_m` has to stay below `decision_height_m` and at or
above `flare_alt_m` (3.5 m). **5 m is only a number for the later mission
PR to code against. It is not approved until the owner confirms it or
replaces it.**

### Simulated downward rangefinder (planned, not implemented)

Flare height in v3 is GPS-only. The owner asked for a simulated downward
rangefinder that is **not** fused into EKF2. A later PR does this. This
run does not.

- Add a downward distance sensor on `gz_rc_cessna` in Gazebo only, as a
  model overlay under `includes/gz/`. Do not change PX4's EKF aid mask.
- Publish the range on the distance-sensor path PX4 SITL already has.
  Confirm the topic against `dds_topics.yaml` for v1.17 before coding.
- Leave `EKF2_RNG_CTRL` at 0, as in
  `includes/px4_params/gps_only_fw.params`. EKF altitude stays GPS. The
  range is a second height for the flare decision only.
- The mission copies that range into the flare height it publishes
  (`height_agl_m`). If the range is missing or non-finite, flare height
  falls back to GPS height and the flight log says so.
- Do not arm the sensor as an EKF aid. Do not add wheel brakes or
  steering in that change.

### What this run builds

The v3 body says nothing was built. That was true when v3 was written.
This branch then commits this plan, the SITL spike script (see
`rl_land_spike.md` for whether the experiments were flown), a
`workflow_dispatch` job that runs that script on the cpu stack, the
`rl_land` Offboard-hold grader check, the extracted `src/rl_agent`
package, and RL core changes C1–C5. Interfaces, the mission state machine,
`rl_service`, kinematics, images, and training stay out of this run. The
mission code still RTL-lands; it does not yet hold Offboard until the stop.
