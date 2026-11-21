# tests/support

- `kinematic_mock.py`: `MockPx4`, a kinematic (not dynamic) stand-in for the PX4
  behaviours the mission relies on:
  - NAV_TAKEOFF to the loiter point
  - loiter / DO_REPOSITION
  - Offboard following FW setpoints
  - offboard loss → hold
  - DO_LAND_START / RTL straight landing
  - auto-disarm
- `harness.py`: `run_closed_loop(cfg, scenario, ...)` wires the real state
  machine, the real fake-RL brain and the mock together.
