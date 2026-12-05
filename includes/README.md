# includes/

Files mounted read-only into the containers.

| Folder | Mounted at | Content |
|---|---|---|
| `px4_params/` | `/px4_params` | PX4 parameter files (GPS-only EKF2 setup) |
| `gz/` | `pad.sdf`, `demo.sdf`, `baylands.sdf` → `/px4/Tools/simulation/gz/worlds/` | pad is the default world; demo is the two-runway world; baylands is explicit |
