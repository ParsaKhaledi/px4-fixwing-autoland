# Architecture

The stack is PX4 SITL and Gazebo behind the Micro XRCE-DDS agent. The mission
service is the only component that commands PX4. The RL, when one is running,
talks only to the mission service. The shipped profile is `short`: takeoff
straight into an uploaded east-west mission, then the PX4 landing. `demo` is
the loiter-then-RTL path in the state table below. `rl` is the Offboard landing.

```mermaid
flowchart LR
  subgraph sim [PX4 and Gazebo]
    PX4[PX4 v1.18 SITL]
    GZ[Gazebo gz_rc_cessna]
    PX4 --- GZ
  end
  AGENT[Micro XRCE-DDS agent]
  MS[mission_service]
  RLS[rl_service]
  FRL[fake_rl]
  GR[e2e grader]
  PX4 <-->|uXRCE-DDS UDP 8888| AGENT
  AGENT <-->|ROS 2 topics| MS
  MS -->|MAVLink UDP 14580 params and mission| PX4
  RLS <-->|/rl_landing/*| MS
  FRL <-->|/rl_landing/*| MS
  MS -->|status and observation| GR
```

![Architecture](assets/architecture.png)

Shipped default is profile `short`: no RL container, PX4 flies the uploaded
east-west mission and lands. Compose profile `rl` starts `rl_service` (hashed
baseline policy, `final_mode: rl_land`). Compose profile `test` starts
`fake_rl` and `e2e_grader` for scripted handshake / failure modes.

## Containers (docker/compose.yaml)

| Service | Image | Profiles | Role |
|---|---|---|---|
| `micro_xrce_agent` | `fwrl/micro_xrce_agent` | cpu, gpu, gui | Micro XRCE-DDS Agent v2.4.3 on UDP 8888: bridges PX4 uORB ↔ ROS 2 |
| `px4_sitl` | `fwrl/px4_sitl` | cpu, gpu, gui | PX4 v1.18.0 SITL plus Gazebo Harmonic server (headless), airframe 4003 `gz_rc_cessna` |
| `mission_service` | `fwrl/ros_apps` | cpu, gpu, gui | ROS 2 Jazzy node: mission state machine, RL gate, offboard bridge, MAVLink side channel |
| `rl_service` | `fwrl/ros_apps` | rl | loads the hashed baseline policy and flies `/rl_landing/*` for `rl_land` |
| `fake_rl` | `fwrl/ros_apps` | test | reference or fault-injecting RL client (not used by `rl_land`) |
| `e2e_grader` | `fwrl/ros_apps` | test | records status and observations, writes `grade_<mode>.json`, exits 0/1/3 |
| `gz_gui` | `fwrl/px4_sitl` | gui | Gazebo GUI client (software GL), shares `px4_sitl`'s network namespace |
| `qgc` | `fwrl/qgc` | gui, gpu | QGroundControl v5.1.5 (AppImage, extracted), shares `px4_sitl`'s network namespace |
| `gz_gui_gpu` | `fwrl/px4_sitl` | gpu | Gazebo GUI with an NVIDIA device reservation (untested) |

The `fwrl/` prefix is `${IMAGE_REGISTRY:-fwrl}`. A local build leaves it
unset. CI sets `ghcr.io/parsakhaledi` and sets the tag to the commit sha.

- One named network: `fwrl_simnet`.
- Start order is driven by healthchecks: agent healthy → px4 healthy (gz running,
  `vehicle_status` published, uXRCE client "Running, connected") → mission healthy
  (heartbeat file fresh and PX4 link up) → test services.

## Data paths

- **uXRCE-DDS** (PX4 ↔ agent ↔ ROS 2). The topics used are:
  - `/fmu/out/vehicle_status_v1`, `vehicle_local_position_v1`,
    `vehicle_global_position`, `vehicle_attitude`, `home_position_v1`,
    `airspeed_validated_v1`, `vehicle_land_detected`, `wind`, `vehicle_command_ack`
  - `/fmu/in/vehicle_command`, `offboard_control_mode`,
    `fixed_wing_lateral_setpoint`, `fixed_wing_longitudinal_setpoint`,
    `lateral_control_configuration`, `longitudinal_control_configuration`

  Since PX4 v1.16, versioned messages carry a `_vN` suffix on DDS (see `mission_service/topics.py`).
- **MAVLink side channel** (mission → PX4 UDP 14580, PX4's onboard link). The DDS
  bridge does not carry the parameter or mission protocols, so MAVLink is used only
  at startup to:
  1. read back every parameter in the params file and check it,
  2. read `HOME_POSITION` when `home_position_v1` never arrives (PX4 publishes home
     once, often before the uXRCE writer exists), and
  3. upload the landing pattern (`DO_LAND_START` → gate waypoint → `NAV_LAND`).
- **RL interface**: ROS 2 topics under `/rl_landing/*`, documented in [rl_interface.md](rl_interface.md).

## Mission state machine

![State machine](assets/state_machine.png)

`mission_service/state_machine.py` is pure Python with no ROS. Each 20 Hz tick
takes a `VehicleSnapshot` plus the queued RL requests and commands, and returns
actions: PX4 commands, offboard stream on/off, setpoints to forward, and the
ground-setup request. `node.py` does the I/O. This split is what makes the
offline closed-loop tests possible.

Every transition is logged as `state_transition from_state=… to_state=… reason=…`
and saved to `artifacts/<run_id>/transitions.json`.

| State | Exit condition |
|---|---|
| IDLE | PX4 link up |
| PREFLIGHT_CHECKS | params read back and consistent, landing pattern uploaded, home set, EKF xy/z/global valid, eph ≤ 3 m, epv ≤ 5 m |
| ARM | `NAV_TAKEOFF` then `COMPONENT_ARM_DISARM`, both retried with a bound. Profile `short` uses an east heading; `demo`/`rl` use the loiter centre |
| TAKEOFF | PX4 reached takeoff altitude (and, on `demo`/`rl`, switched to loiter) |
| APPROACH | Profile `short`: waypoint 1 (400 m east, 30 m) then waypoint 2 (1400 m east, 30 m) then the 5° PX4 final. Profile `demo` (`px4_land`): older WP1/WP2 then RTL into the landing pattern. RL commands on these legs are logged and ignored |
| LOITER_WAIT_RL | Profile `rl` / `demo` only: loiter captured → `ready_for_rl`; takeover handshake. In `px4_land`, `ready_for_rl` stays false and the hold is 10 s |
| RL_GUIDED_APPROACH | Profile `rl`: Offboard from WP1 takeover. `rl_land` stays in Offboard through flare; `rl_full` is experimental |
| RL_ROLLOUT | Profile `rl` + `final_mode: rl_land`: on ground, Offboard held until groundspeed stop, then disarm (`COM_DISARM_LAND -1`) |
| LANDING | `vehicle_land_detected.landed` (PX4-flown finals, not `rl_land`) |
| LANDED → DISARMED | PX4 auto-disarm (`COM_DISARM_LAND`) or a disarm nudge |
| FAILSAFE_LOITER | RL re-takes over (new session), or after 30 s / attempts exhausted → final action |
| FAILSAFE_RTL | `NAV_RETURN_TO_LAUNCH`; with `RTL_TYPE 1` PX4 flies the mission landing pattern |
| FAILSAFE_HOLD | operator action required (`final_action: hold`) |
| ABORTED | ground-side failure (preflight, arm, takeoff on ground, repeated PX4 restarts) |

PX4 link supervision: while the link is down, commands are dropped (`PX4_LINK_LOST`).
If the link comes back with the vehicle disarmed on the ground after it had been
airborne (a PX4 restart), the machine returns to IDLE and starts over, up to `retries.command_attempts` times; after that it goes to ABORTED.
Compose restarts the `px4_sitl` container `on-failure:3`.
