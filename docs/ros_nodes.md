# ROS 2 nodes and the RL command listener

Packages are under [src/](../src/README.md).

| Package | Node | Role |
|---|---|---|
| `mission_service` | `mission_node` | State machine, PX4 commands, RL topics |
| `rl_landing_interfaces` | none | Message definitions under `msg/` |
| `fake_rl` | `fake_rl_node`, `grader_node` | Test client and the flight grader |

`mission_service` is split so the decisions have no ROS dependency.
[state_machine.py](../src/mission_service/mission_service/state_machine.py)
takes a `VehicleSnapshot` and returns actions. [node.py](../src/mission_service/mission_service/node.py)
does the DDS and MAVLink I/O. [model.py](../src/mission_service/mission_service/model.py)
holds the snapshot and the PX4 command types.

On the `px4_land` baseline the node still subscribes to RL requests and
commands. While the aircraft is on the waypoint 1 to waypoint 2 leg it logs
each command and counts them. It does not forward a setpoint and it does not
open an Offboard session. `ready_for_rl` stays false. A normal run starts no
`fake_rl`, so the count is 0.

The RL-guided scenario is separate. After the handshake the mission service
clamps the command and publishes fixed-wing lateral and longitudinal
setpoints, then switches PX4 to Offboard. The contract, units, and rates are
[rl_interface.md](rl_interface.md).

| Topic | Direction | Rate |
|---|---|---|
| `/rl_landing/landing_target` | mission to RL | latched |
| `/rl_landing/status` | mission to RL | 2 Hz |
| `/rl_landing/observation` | mission to RL | 20 Hz |
| `/rl_landing/request` | RL to mission | `TAKEOVER`, `RELEASE`, `ABORT` |
| `/rl_landing/command` | RL to mission | course, height, airspeed while in control |

PX4 topics use the v1.18 versioned names (`vehicle_status_v4`, `vehicle_command_ack_v1`, and `_v1` for the other versioned messages). The
list is [architecture.md](architecture.md). MAVLink on UDP 14580 is only for
parameter read-back, the home position, and the mission upload.
