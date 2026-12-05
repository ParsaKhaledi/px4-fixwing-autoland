# Plan: Offboard flap, ground throttle, pitch clamp

Branch: `feat/rl-landing`. Pull request #5 stays a draft. Do not merge.

This plan is committed before the code. Numbers in the "Measured" lines are
from the spike that already flew. Everything else is the change this plan
authorizes, or a hypothesis the rerun has to confirm.

## What already flew

Actions run
[46186283773](https://github.com/ParsaKhaledi/px4-fixwing-autoland/actions/runs/46186283773),
commit `6ba614f`, `PX4_SIM_SPEED_FACTOR=4`, 4194 samples. The ulog was not
uploaded. The JSON in the job log is the measurement.

| Item | Measured |
|---|---|
| Offboard flap | `nav_state` alternated between 4 (`AUTO_LOITER`) and 14 (`OFFBOARD`) from 13.4 s to 33.9 s, 16 changes. Landed at 25.45 s, during the flap |
| Pitch | Commanded 0.489 rad (28°). The harness published a configuration limit of 0.209 rad (12°). Max measured pitch 1.314 rad (about 75°). `pitch_stayed_within_limit` false |
| Ground throttle | After landed, throttle 0 vs 0.35 changed groundspeed by 0.0002 m/s (0.0226 vs 0.0228) |
| Land flags | `ground_contact` never true, `maybe_landed` never true, `landed` first true at 25.45 s. The first landed sample did not itself change `nav_state` |
| Ground truth | `vehicle_local_position_groundtruth` is in the log |

`nav_state` 4 is also what fixed-wing Hold looks like. Shipped
`COM_OBL_RC_ACT` is 5 (Hold) and `COM_OF_LOSS_T` is 1.0 s
(`includes/px4_params/gps_only_fw.params`). A loss of Offboard and a mission
loiter command are the same number in this log. The rerun has to tell them
apart.

## A. Hold Offboard until stopped

Hard requirement, already in `docs/plans/rl_integration_plan.md`: Offboard
stays on from the WP1 takeover through final, flare, touchdown, and rollout
until the aircraft has stopped. Only an RL-failure fallback may leave it.

PX4 leaves Offboard when `OffboardControlMode` or the setpoint stream is older
than `COM_OF_LOSS_T` (1.0 s). The v1.17 guide asks for a stream of at least
2 Hz. The spike timer is a ROS wall timer at 20 Hz. Under lockstep, PX4's
clock runs at `PX4_SIM_SPEED_FACTOR`, so a wall gap is that many times longer
in sim time. At factor 4, a wall gap over 0.25 s is already a 1.0 s sim gap.
A healthy 20 Hz stream is 0.2 s of sim time and should survive. A stall on
the CI runner would not. That is a hypothesis until the rerun records the
interval in both clocks.

The harness also stops sending `DO_SET_MODE` after the first Offboard sample.
Re-entries about every 3 s are therefore not the harness's 1 s mode-command
period. Candidates the rerun must log: a mission container that
`restart: on-failure` brought back (it commands loiter), a failsafe flag on
`vehicle_status`, and the sim-time gap between Offboard heartbeats.

Fix, in the spike harness (this is the publisher that flapped):

- Publish period in wall time is `(COM_OF_LOSS_T / 5) / speed_factor`, and
  never slower than 20 Hz. The target gap in PX4 time is 0.2 s at factors
  1, 2, and 4, five times inside the 1.0 s timeout.
- Stamp `OffboardControlMode` and the setpoints with 0. PX4 v1.17
  (`Tools/msg/templates/ucdr/msg.h.em`) writes `hrt_absolute_time()` when
  the timestamp is 0. A non-zero host stamp is shifted by the uXRCE time
  offset, and that offset does not follow lockstep above 1x, so
  `OffboardChecks` sees the heartbeat as older than `COM_OF_LOSS_T`.
  Copying `vehicle_status.timestamp` would be shifted a second time.
  Keep the fast period either way.
- After the switch, send no mode other than Offboard. Keep both
  `pitch_direct` and `throttle_direct` finite for the whole capture, including
  on the ground. Do not re-command Offboard on a timer in a way that hides a
  dropout: the grader below is the check. A single `DO_SET_MODE` at entry,
  plus a stream that never ages out, is the hold.
- Record, per speed factor: every `nav_state` change, the median and maximum
  heartbeat interval in wall time and in PX4 timestamp time, and whether the
  mission container was still stopped.

Proof: one CI job runs factors 4, then 2, then 1. Factor 2 is the same images
and the same script, so it is cheap next to doing 1 and 4. The job prints
the comparison. A speed-caused flap grows with the factor when the interval
is measured in PX4 time. After this change, all three factors should show no
`nav_state` other than 14 from the first Offboard sample until groundspeed
has been under 0.5 m/s for 3 s. If one factor still flaps, the report says
which, with the intervals, and does not call it fixed.

Grader (`src/fake_rl/fake_rl/grading.py`, mode `rl_land`): fail when
`nav_state` is not 14 anywhere between the first Offboard sample and the
first time groundspeed has stayed under 0.5 m/s for 3 s. The existing stop
check stays at groundspeed under 0.2 m/s for 3 s. The 0.5 m/s window is only
the Offboard-hold assertion. Unit test both.

## B. Ground throttle

The 0.0002 m/s delta was measured while `landed` was already true. Two
different causes look the same in groundspeed:

- PX4 stopped applying `throttle_direct` after the land detector fired, or
  the fixed-wing controller forced idle (`FW_THR_IDLE`).
- The command reached the motor, and the `gz_rc_cessna` propeller at rest
  did not overcome wheel friction. There is no wheel drive on this model.

The rerun subscribes to `actuator_motors` if PX4 publishes it on the uXRCE
topics this image already bridges. It records mean motor control during the
idle window and the high-throttle window. If the topic is absent, say so.

- If the actuator value changes with the command and the speed does not, the
  finding is the model. Do not add brakes or a sim-only taxi hack. The stop
  gate stays the coast-only gate of about ±15 m from
  `docs/plans/rl_integration_plan.md`.
- If the actuator value stays at idle while we command 0.35, fix the
  publisher or the setpoint (finite `throttle_direct`, no landed cut on our
  side). If the cut is inside PX4 and a parameter does not turn it off,
  document that and do not invent a bypass.

## C. Pitch clamp in `rl_gate`

Confirmed from the PX4 sources (v1.17 and main), airframe
`4003_gz_rc_cessna`:

| Parameter | Value | Where |
|---|---|---|
| `FW_P_LIM_MIN` | −15° | airframe override |
| `FW_P_LIM_MAX` | +30° | firmware default |
| `FW_LND_FL_PMIN` | +2.5° | firmware default |
| `FW_LND_FL_PMAX` | +15° | firmware default |

PX4 does not clamp `pitch_direct` in Offboard.
`FwLateralLongitudinalControl.cpp` forwards it (around line 226). The
`FW_P_LIM` clamp (around lines 301–306) runs only when manual control is
enabled. This vehicle sets `COM_RC_IN_MODE` 4, so that clamp does not run.
The 12° `LongitudinalControlConfiguration` the spike published is not the
`FW_P_LIM` path, and the measured 75° is past both that limit and the 28°
command. The extra angle is overshoot from a step, so the gate limits the
angle and the step rate.

`check_command` clamps pitch when the command carries one. The clamp is
configurable and on by default.

| Phase | Pitch |
|---|---|
| Global (anything that is not a landing phase below) | −15° to +30° |
| `FINAL` | −15° to +15° |
| `FLARE`, `TOUCHDOWN`, `ROLLOUT` | +2.5° to +15° |

The step limit defaults to 10°/s, measured from the last accepted pitch and
the command's sample time. The first finite pitch in a session is limited
from 0, so a 28° step cannot be forwarded in one cycle. A command with no
pitch (NaN) keeps today's TECS path and is not clamped.

Remove the hard-coded 12° pitch limit. That is the spike's
`PITCH_LIMIT_RAD` and the touchdown action map's +12° ceiling. Airspeed
limits of 12 m/s and the loiter radius are unrelated and stay.

When this note was written the mission RTL-landed. On this branch the shipped profile is `short` (PX4 flies that mission to disarm) and `rl_land` holds Offboard to the stop. The gate is ready for the later direct-pitch
commands. The spike uses the same clamp when it commands pitch, so the
rerun is not another 28° step.

The policy has to learn these boxes. Clipping in `rl_gate` is the safety
net, not the training signal. `LandingEnv`, `GymnasiumLandingEnv`, and
`TouchdownEnv` therefore:

1. Map the pitch action into the phase box. Global is −15° to +30°, FINAL
   is −15° to +15°, and FLARE, TOUCHDOWN, and ROLLOUT are +2.5° to +15°.
   The air policy gains a fourth action for pitch. The ground policy's
   existing pitch action uses the flare box. The Gymnasium box stays
   `[-1, 1]`; the mapped radians are the phase box, so a legal action
   cannot ask for pitch outside it.
2. Apply `clamp_pitch_command` from `pitch_limits.py` in the env before the
   command reaches the backend. That is the same step limit as the gate
   (10°/s from the last command, and from 0 on the first command).
3. Subtract reward for pitch near an edge, a command sitting on an edge,
   measured pitch outside the box, and a large requested step. The ground
   env also penalises throttle while slow on the ground and throttle once
   the aircraft is past the stop. The air policy has no throttle action, so
   that term lives on `TouchdownEnv`.
4. Append the current box and the rate limit to the observation (three
   extra channels). The air observation becomes 18. The ground observation
   keeps its original 15 features and adds the same three.
5. `accepts_pitch_limits` fails a rollout when the limiter changes the
   command on 1% or more of the steps. Unit tests cover a smooth command
   and a bang-bang command. A real PPO training run is not part of this
   change: there is still no simulator backend wired to these envs.

## D. Why `ground_contact` stayed false

PX4's fixed-wing land detector (`FixedwingLandDetector`) decides `landed`
from low groundspeed, vertical speed, and horizontal acceleration held for
`LNDFW_TRIG_TIME`. `ground_contact` and `maybe_landed` are the multicopter
and rover contact steps. The fixed-wing detector does not publish them as
the contact flag. The spike already saw `landed` without either.

The rerun records the three flags again. If `ground_contact` is still never
true on a flight that sets `landed`, the finding is that this airframe's
land detector does not set `ground_contact`. Callers use `landed`. No
sim-only contact hack.

## Checks

- `pytest -m unit` for the gate, the grader window, and the spike reducer.
- `graphify update .` after the code commits.
- `ruff`, `mypy`, and the coverage table stay green. The spike workflow is
  not a merge gate. Its artifact upload stays `continue-on-error`.
- The spike job runs factors 4, 2, and 1 and prints the comparison. The
  workflow file is not on `main`, so `workflow_dispatch` returns 404 until
  it is. The pull-request path filter on that file is what starts the job.
  Do not merge to register it.

## Out of scope

Merging. Brakes. A rangefinder. Changing `COM_DISARM_LAND` in the shipped
params file. Flying the mission's own RTL landing under Offboard. The
mission still hands back to PX4 for the landing; this change fixes the
publisher and the gate the later landing will use.
