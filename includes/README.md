# includes/

Files mounted read-only into the containers.

| Folder | Mounted at | Content |
|---|---|---|
| `px4_params/` | `/px4_params` | PX4 parameter files (GPS-only EKF2 setup) |
| `gz/` | `runway.sdf` → `/px4/Tools/simulation/gz/worlds/runway.sdf` | optional custom runway; GUI uses stock `baylands`, cpu/CI use `default` |
