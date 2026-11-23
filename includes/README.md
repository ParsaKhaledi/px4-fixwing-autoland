# includes/

Files mounted read-only into the containers.

| Folder | Mounted at | Content |
|---|---|---|
| `px4_params/` | `/px4_params` | PX4 parameter files (GPS-only EKF2 setup) |
| `gz/` | `runway.sdf`, `baylands.sdf` → `/px4/Tools/simulation/gz/worlds/` | optional runway; GUI uses baked-in `baylands`, cpu/CI use `default` |
