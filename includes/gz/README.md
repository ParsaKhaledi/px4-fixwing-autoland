# includes/gz

Custom Gazebo Harmonic worlds mounted into `px4_sitl`.

| File | `PX4_GZ_WORLD` | What it is |
|---|---|---|
| (stock in image) | `default` | Grey plane. **cpu / CI default.** |
| (stock in image) | `baylands` | PX4 baylands SDF + Fuel terrain. **gui / gpu default** (`scripts/gui_up.sh`). |
| `runway.sdf` | `runway` | Optional green field + 300 m × 30 m asphalt strip. |

Compose bind-mounts `runway.sdf` at
`/px4/Tools/simulation/gz/worlds/runway.sdf` when you want it. The image also
copies it in. First GUI start of `baylands` needs outbound HTTPS to
`fuel.gazebosim.org` (compose clears the broken host `127.0.0.1` proxy on
`px4_sitl`).

Sensors belong in the vehicle model, never in the world.
