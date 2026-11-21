# Design decisions

Every choice below was checked against the PX4 **v1.17.0** source (tag verified
with `git ls-remote`) and the PX4 user guide. The paths are in the PX4 repository.

## 1. Fixed-wing offboard interface: lateral/longitudinal setpoints

**Decision.** The RL outputs course (or air-relative direction or lateral
acceleration), height above touchdown (or climb rate) and equivalent airspeed. The
mission forwards these as `FixedWingLateralSetpoint` and
`FixedWingLongitudinalSetpoint`, while streaming
`OffboardControlMode{velocity=true, position=false}`.

**Evidence.**
- `msg/versioned/FixedWingLateralSetpoint.msg` and `FixedWingLongitudinalSetpoint.msg`
  are exposed in `src/modules/uxrce_dds_client/dds_topics.yaml` as
  `/fmu/in/fixed_wing_lateral_setpoint` and `/fmu/in/fixed_wing_longitudinal_setpoint`.
- In `src/modules/commander/ModeUtil/control_mode.cpp`, Offboard with
  `velocity=true` enables the velocity, altitude, climb-rate, acceleration,
  attitude and rate flags.
- The fixed-wing mode manager publishes nothing in that case:
  `FixedWingModeManager::set_control_mode_current` takes offboard only with the
  position flag. `FwLateralLongitudinalControl` then tracks the external
  lateral and longitudinal setpoints.
- PX4 still enforces its own airspeed, roll, pitch and climb limits on top.
- The PX4 docs (*ROS 2 → Control Interface*) list a fixed-wing lateral/longitudinal
  setpoint type for v1.17. This repo publishes the uORB messages directly and does
  not depend on the `px4-ros2-interface-lib`.

**Alternatives rejected.**
- Legacy `TrajectorySetpoint` position offboard for FW: the vehicle only flies
  towards points or loiters, and there is no flare.
- Raw attitude or rate offboard: the RL would have to learn stall protection, and
  the reality gap is larger.

**Caveat.** This is not proven in SITL yet (no Docker on the build machine). The
first SITL run has to confirm it, using the e2e nominal job.

## 2. The landing flare stays with PX4 (default `final_mode: px4_mission_landing`)

- PX4's fixed-wing **Land mode** is a circular emergency descent, not a runway landing.
- A straight landing with flare needs a **mission landing pattern**:
  `DO_LAND_START` → approach waypoint → `NAV_LAND`. See the *Fixed-wing Landing*
  page and `src/modules/navigator/mission_base.cpp`.
- Over DDS there is no setpoint type that means "flare and land here".
- So:
  1. at startup the mission uploads a 3-item pattern ending at the target, with
     the gate at 400 m on a 5° glide slope;
  2. the RL steers to the gate;
  3. the mission sends `VEHICLE_CMD_DO_LAND_START` (189), which the navigator
     turns into a mission start from the land-start item;
  4. PX4 flies the final approach and flare (`FW_LND_*` params).
- The fallback uses the same geometry: `RTL_TYPE 1` returns via the mission
  landing pattern.
- `final_mode: rl_full` (experimental) keeps the RL in control to touchdown, for
  research only.

## 3. GPS-only navigation (EKF2)

`includes/px4_params/gps_only_fw.params`:

| Param | Value | Why |
|---|---|---|
| `EKF2_GPS_CTRL` | 7 | GNSS lat/lon + altitude + 3D velocity |
| `EKF2_HGT_REF` | 1 | GNSS is the height reference |
| `EKF2_EV_CTRL`, `EKF2_OF_CTRL`, `EKF2_RNG_CTRL`, `EKF2_AGP_CTRL`, `EKF2_DRAG_CTRL` | 0 | no vision, flow, rangefinder, aux-global or drag aiding |
| `EKF2_BARO_CTRL` | 1 | stock baro kept as a secondary height source (GNSS stays the reference) |
| `EKF2_MAG_TYPE` | 0 | stock magnetometer for heading at standstill (FW yaw comes from GNSS course in flight) |
| `EKF2_ARSP_THR` / `EKF2_FUSE_BETA` | 8 / 1 | airspeed and sideslip for the wind estimate (FW defaults) |
| `COM_ARM_WO_GPS` | 0 | arming denied without GPS |

- Model sensors are the stock `rc_cessna` set (IMU, GNSS, baro, mag). They live
  in the vehicle model, not the world. Airspeed is simulated by PX4
  (`SENS_EN_ARSPDSIM 1` in airframe 4003).
- `gps_only_fw_strict.params` (experimental) also disables baro, mag and airspeed
  fusion, so it is literally GNSS + IMU. That makes heading before takeoff and the
  wind estimate weaker. See the open questions.
- Every parameter in the file is read back over MAVLink before arming. A mismatch
  means `ABORTED`.

## 4. Parameter delivery

- PX4's `rcS` applies every `PX4_PARAM_<NAME>=<value>` environment variable with
  `param set` before the airframe defaults run.
- The PX4 entrypoint turns the params file into those variables. It also resolves
  the agent container's IP into `UXRCE_DDS_AG_IP`, because PX4 only takes a
  numeric IP.
- Read-back closes the loop.

## 5. MAVLink side channel

uXRCE-DDS does not carry the MAVLink parameter or mission protocols, so pymavlink
(pinned to 2.4.50) talks to PX4's onboard MAVLink instance (UDP 14580). It is used
only at startup, and only for reading params and uploading the landing pattern.
All flight-time control goes over DDS.

## 6. Compose layout

- The agent runs in its own container, so its health is separate and it can be
  restarted on its own.
- The GUI services join `px4_sitl`'s network namespace
  (`network_mode: service:px4_sitl`), so Gazebo transport discovery and QGC's UDP
  14550 work as on localhost.
- Profiles:
  - `cpu`: headless, used by CI.
  - `gui`: local X11 with software GL.
  - `gpu`: NVIDIA, untested.
  - `test`: fake RL and the grader.
- The GUI is never needed for a test.

## 7. Testing without dynamics

The state machine is pure Python. `tests/support/kinematic_mock.py` mimics the
PX4 behaviours we rely on (takeoff → loiter, Offboard following, the offboard-loss
hold, the landing pattern, auto-disarm), so the full RL contract, including the
failure cases, runs in seconds. It is **not** a flight-dynamics model. Numeric
flight tolerances are graded only in SITL (the e2e jobs).
