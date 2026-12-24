# RL service interface (inputs and outputs)

This page is the contract an RL client has to satisfy. `src/rl_service` is the
in-tree client (compose profile `rl`, baseline policy, the `rl_land` e2e).
The `fake_rl` package (test profile) implements the same topics, including
the deliberate failure cases, and it is the scripted reference. The RL never
talks to PX4 directly.

- Transport: ROS 2 (Jazzy) DDS on the same `ROS_DOMAIN_ID` as the stack (default 0).
- Message package: `rl_landing_interfaces` (`src/rl_landing_interfaces/msg`).
- Every command goes through the mission service, which validates it, clamps
  it and forwards it to PX4. The shipped mission profile is `short` and does
  not fly these commands. `profile: rl` does.

## Topics

| Topic | Type | Direction | Rate | QoS |
|---|---|---|---|---|
| `/rl_landing/landing_target` | `LandingTarget` | mission → RL | once (latched), on change | reliable, transient local, depth 1 |
| `/rl_landing/status` | `RlStatus` | mission → RL | 2 Hz and on each state change | reliable, volatile, depth 10 |
| `/rl_landing/observation` | `RlObservation` | mission → RL | 20 Hz (`observation_rate_hz`) | reliable, volatile, depth 10 |
| `/rl_landing/request` | `RlRequest` | RL → mission | on event | reliable, volatile, depth 10 |
| `/rl_landing/command` | `RlCommand` | RL → mission | **10–20 Hz** while in control (`min_command_rate_hz` = 10) | reliable, volatile, depth 10 |

## Frames and units

- SI units throughout: metres, m/s, radians, seconds.
- **NED frame**: North-East-Down, with its origin at the touchdown point
  (`landing_target`). It is the PX4 azimuthal-equidistant projection, the same
  one PX4 uses for `vehicle_local_position`.
- **Runway frame**:
  - `along` = metres *before* touchdown, measured along the landing direction (positive on approach).
  - `cross` = metres right of the extended centreline.
  - `height` = metres above the touchdown point.
- Headings and courses are measured clockwise from true North, in [-π, π).
- **Height source**: GPS-only aiding, so height comes from the EKF2 (GNSS height
  reference plus the stock barometer). There is no rangefinder, so expect a few
  metres of vertical error (`epv_m`). For that reason PX4 flies the final flare
  in the default mode.
- `NaN` means "not available". In commands, set every unused field to `NaN`.
- Timestamps: `header.stamp` is ROS time.
  - The observation stamp is when the PX4 sample was converted.
  - A command's stamp must be the time the command was computed for. Use
    `node.get_clock().now()` or the observation stamp plus your compute time.
  - `px4_timestamp_us` is PX4 boot time. Use it for latency checks, not as a clock.

## Observation (`RlObservation`, 20 Hz)

| Field | Unit | Meaning |
|---|---|---|
| `seq` | - | +1 per observation; echo it in `RlCommand.obs_seq` |
| `px4_timestamp_us` | µs | PX4 `timestamp_sample` of the position estimate |
| `mission_state` | enum | `RlStatus.STATE_*` |
| `rl_in_control` | bool | PX4 is in Offboard and following your commands |
| `session_id` | str | current session |
| `position_ned_m[3]` | m | position relative to touchdown |
| `velocity_ned_mps[3]` | m/s | |
| `runway_along_m`, `runway_cross_m` | m | runway frame (see above) |
| `height_above_touchdown_m` | m | |
| `distance_to_touchdown_m` | m | horizontal |
| `q_wxyz[4]`, `roll_rad`, `pitch_rad`, `yaw_rad` | rad | FRD → NED attitude |
| `angular_velocity_frd_rps[3]` | rad/s | body rates |
| `course_rad`, `groundspeed_mps` | rad, m/s | from velocity |
| `airspeed_eas_mps`, `airspeed_tas_mps` | m/s | PX4 `airspeed_validated` (NaN if invalid) |
| `wind_ne_mps[2]` | m/s | EKF2 wind estimate |
| `runway_heading_rad`, `gate_along_m`, `gate_height_m` | | copy of the landing geometry |
| `eph_m`, `epv_m` | m | 1-σ position error |
| `position_valid` | bool | EKF2 xy, z and global position all valid |

## Command (`RlCommand`, 10–20 Hz)

| Field | Unit | Rule |
|---|---|---|
| `header.stamp` | s | must be no older than `max_command_age_s` (0.3 s) and no more than 0.05 s in the future |
| `seq` | - | strictly increasing within a session |
| `obs_seq` | - | the observation this command was computed from (logged for latency) |
| `session_id` | str | must equal `RlStatus.session_id` |
| `course_rad` | rad | desired course over ground |
| `airspeed_direction_rad` | rad | desired air-relative direction; takes precedence over `course_rad` |
| `lateral_accel_mps2` | m/s² | feed-forward with a direction, or on its own; clamped to ±6 |
| `altitude_m` | m | height **above touchdown**; converted to AMSL; clamped to [15, 200] |
| `height_rate_mps` | m/s | climb rate (up is positive); wins over altitude; clamped to [-4, 3] |
| `equivalent_airspeed_mps` | m/s | clamped to [12, 20]; NaN = PX4 trim airspeed |
| `pitch_rad` | rad | desired pitch. NaN leaves TECS in charge. A finite value is clamped to the phase box and to 10°/s. PX4 does not clamp `pitch_direct` in Offboard |
| `throttle` | 0..1 | direct throttle (`throttle_direct`). Used only together with a finite `pitch_rad`, clamped to `limits.throttle_max` (0.35). NaN (the client default) leaves TECS in charge. Outside [0, 1] is `BAD_RANGE` |

You need at least one lateral field and one longitudinal field (altitude or
height rate). The mission forwards each accepted command as a
`px4_msgs/FixedWingLateralSetpoint` plus a `FixedWingLongitudinalSetpoint`, and
streams `OffboardControlMode{velocity=true}` (see [design_decisions.md](design_decisions.md)).

### Reject reasons

Every rejected command is logged as `rl_command accepted=false reason=...` and
counted in `RlStatus.rejected_cmds` and `last_reject_reason`.

| Reason | Cause |
|---|---|
| `NOT_IN_CONTROL` | no takeover in progress and the RL is not in control |
| `WRONG_SESSION` | `session_id` does not match |
| `NON_FINITE_TIME` | stamp is zero, negative or NaN |
| `FUTURE_STAMP` | stamp more than `max_future_skew_s` ahead |
| `STALE` | stamp older than `max_command_age_s` |
| `OUT_OF_ORDER` | `seq` not greater than the last accepted one |
| `BAD_RANGE` | implausible value (\|angle\| > π, EAS ≤ 0, inf, …) |
| `NO_LATERAL` / `NO_LONGITUDINAL` | a required axis is missing |
| `PX4_LINK_LOST` | the PX4 link is down, so commands are dropped |

Clamped commands are accepted with reason `OK_CLAMPED` and the clamped field names are logged.

A sim-time timer that is catching up after missing `/clock` fires once per overdue period and would stamp those fires in the past (`STALE`, and the same gap on an observation is the grader's delay). The RL client and the observation publisher drop those fires. The fire that jumps to the live clock is the one that is published. `max_command_age_s` stays 0.3 s.

## Handshake

![RL handshake](assets/rl_sequence.png)

1. Wait for `RlStatus.ready_for_rl == true` (state `LOITER_WAIT_RL`, loiter captured).
2. Send `RlRequest{request=TAKEOVER, session_id=<status.session_id>}`.
3. Immediately stream valid commands. After `warmup_commands` (10) valid
   commands, the mission switches PX4 to **Offboard** (bounded retries).
4. `rl_in_control` becomes true and the state is `RL_GUIDED_APPROACH`.
5. Steer to the approach gate: `gate_along_m` (400 m) before touchdown, on the
   centreline, at `gate_height_m` (≈35 m, from the 5° glide slope), with course
   within 20° of the runway heading and EAS between 12 and 20 m/s.
6. Once inside the gate, the mission sends `DO_LAND_START`. PX4 then flies the
   uploaded straight landing pattern with flare. `rl_in_control` becomes false
   and later commands are rejected with `NOT_IN_CONTROL`. Stop sending.
7. In `final_mode: rl_full` (experimental) there is no handover: the RL keeps
   control to touchdown, and the altitude floor is not applied.
8. In `final_mode: rl_land` there is no handover either. On touchdown (PX4
   landed flag, or 5 s stopped below 5 m) the state becomes `RL_ROLLOUT`
   (`STATE_RL_ROLLOUT = 14`); the RL keeps Offboard through the ground roll.
   After 5 s under 0.2 m/s the mission disarms. Needs
   `gps_only_fw_rl_land.params` (`COM_DISARM_LAND -1`).

`HELLO` is only logged. `RELEASE` and `ABORT` return control to the mission,
which then loiters (each counts as one attempt).

## Failure behaviour

| Event | Mission reaction |
|---|---|
| No TAKEOVER within `takeover_timeout_s` (120 s) of loiter capture | keep loitering until then, then the final action (default **RTL**) |
| TAKEOVER, but no valid commands within 0.5 s | takeover cancelled; still waiting in loiter |
| Offboard switch refused (retries exhausted) | takeover cancelled, hold here |
| No valid command for `command_timeout_s` (0.5 s) on both the sim clock and the wall clock while in control | `FAILSAFE_LOITER` (`RL_LOST:<last reason>`): PX4 loiters at the current point. Sim time alone crossing 0.5 s while the wall clock has not is the RL process not being scheduled, not a quiet policy |
| `ABORT` / `RELEASE` | `FAILSAFE_LOITER` |
| PX4 leaves Offboard by itself (its own failsafe, e.g. `COM_OF_LOSS_T`) | the mission does not fight it: `FAILSAFE_LOITER` |
| More than `geofence_radius_m` (2 km) from touchdown | `FAILSAFE_LOITER` (`GEOFENCE`) |
| In `FAILSAFE_LOITER` | a new `session_id` is published with `ready_for_rl=true`; the RL may hand-shake again (up to `max_rl_attempts` = 2 in total) |
| Not recovered within `rl_lost_loiter_s` (30 s), or attempts used up | final action: `FAILSAFE_RTL` (RTL_TYPE 1 → the same mission landing pattern) or `FAILSAFE_HOLD` |
| Mission service dies while in Offboard | PX4 loses the offboard stream: after `COM_OF_LOSS_T` (1 s) it applies `COM_OBL_RC_ACT` = 5 (Hold) |

## Training reset (`LandingBackend.reset`)

`/rl_landing/reset` (`std_srvs/Trigger`) puts the aircraft back on the ground
at the spawn pose so a client can fly again without restarting Gazebo. Call
this service and do not open a PX4 or Gazebo client.

It is accepted in every mission state, including the air. A second call while
one is in progress returns `success=false` and `message=BUSY`. On success
`message` is `ready`: the new PX4 is on the ground within 5 m of
`PX4_HOME_LAT/LON` (the pad), and so is the MAVLink home. Being within 5 m
of whatever home the new EKF latched is not enough. The link is fresh,
ground setup has passed, and the mission is still in preflight
(`detail=ok`). It does not arm until that reply has gone out: the ARM
state can be a single tick, shorter than the waiter's poll, and a takeoff
started inside the call is not a second flight. `TIMEOUT` means that did
not happen within 60 s of wall
time. Shutdown and the model delete are under a second. The rest of
`ready` is the new autopilot: `px4-rc.gzsim` sleeps 1 s after the spawn,
then preflight waits for a global position. The first measured boot-to-arm
on this branch was about 21 s of wall time, and a hot respawn can spend
longer on the GPS drift check. `FAILED` means the simulator side could not
shut PX4 down or delete the model. A delete that leaves `rc_cessna_0` in
`gz model --list` is `FAILED`, and the entrypoint hold stays so PX4 does
not attach to the aircraft that just landed.

The service shuts PX4 down with the POSIX `shutdown` command, deletes the
cessna from the running Gazebo world, and lets the entrypoint spawn a new
one (`PX4_GZ_MODEL_NAME` unset; stock `PX4_GZ_MODEL_POSE=0,0,0,0,0,0`, and a scaled model uses spawn z `0.15*(S-1)`). The new
model is the next name (`rc_cessna_1`, then `rc_cessna_2`), not
`rc_cessna_0` again. gz-sim 8.16 keeps the deleted model's navsat,
magnetometer, and barometer publishers, so a second create of the same name
puts the touchdown GPS and the pad GPS on one topic. `px4_instance` stays
0, so MAVLink and uXRCE do not move. Gazebo stays up. `/clock` is not
rewound. There is no force-disarm and no pose jump of the flying model. A
second `set_spherical_coordinates` and a second `set_physics` are still
skipped. The new PX4 loads the previous mission from the SITL dataman,
including the index it finished on (the landing). The upload marks item 0
current and sends `MISSION_SET_CURRENT` 0. PX4 v1.18 does not implement
command 224, so that command cannot rewind the index.

## Minimal client (Python, rclpy)

```python
import math, rclpy
from rclpy.node import Node
from rl_landing_interfaces.msg import RlCommand, RlObservation, RlRequest, RlStatus


class Rl(Node):
    def __init__(self):
        super().__init__("my_rl")
        self.status, self.obs, self.seq, self.asked = None, None, 0, ""
        self.create_subscription(RlStatus, "/rl_landing/status", lambda m: setattr(self, "status", m), 10)
        self.create_subscription(RlObservation, "/rl_landing/observation", lambda m: setattr(self, "obs", m), 10)
        self.req = self.create_publisher(RlRequest, "/rl_landing/request", 10)
        self.cmd = self.create_publisher(RlCommand, "/rl_landing/command", 10)
        self.create_timer(0.05, self.tick)  # 20 Hz

    def tick(self):
        s, o = self.status, self.obs
        if s is None or o is None:
            return
        if s.ready_for_rl and self.asked != s.session_id:
            self.req.publish(RlRequest(request=RlRequest.TAKEOVER, session_id=s.session_id, rl_name="my_rl"))
            self.asked = s.session_id
        if self.asked == s.session_id or s.rl_in_control:
            course, height, eas = my_policy(o)  # your network here
            self.seq += 1
            c = RlCommand(
                seq=self.seq,
                obs_seq=o.seq,
                session_id=s.session_id,
                course_rad=course,
                airspeed_direction_rad=math.nan,
                lateral_accel_mps2=math.nan,
                altitude_m=height,
                height_rate_mps=math.nan,
                equivalent_airspeed_mps=eas,
                # The ROS default 0.0 would be a finite pitch / idle throttle: send NaN.
                pitch_rad=math.nan,
                throttle=math.nan,
            )
            c.header.stamp = self.get_clock().now().to_msg()
            self.cmd.publish(c)
```

To build your RL container, use `docker/ros_apps/Dockerfile` (it builds `px4_msgs`
and `rl_landing_interfaces`) and join the `fwrl_simnet` network, or run it on the
host with the same `ROS_DOMAIN_ID`.
