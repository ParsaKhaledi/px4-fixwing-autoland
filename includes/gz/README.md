# includes/gz

Custom Gazebo Harmonic worlds mounted into `px4_sitl`.

| File | `PX4_GZ_WORLD` | What it is |
|---|---|---|
| (stock in image) | `default` | Grey plane. **cpu / CI default.** |
| `baylands.sdf` | `baylands` | PX4 baylands world with local `model://` includes. Terrain and water are baked into the image at `/opt/gz_models` (CC-BY-4.0). **gui / gpu default** (`scripts/gui_up.sh`). The park mesh is rotated and shifted so the cessna at world `0 0 0` sits on a clear east-west strip. |
| `runway.sdf` | `runway` | Optional green field + 300 m × 30 m asphalt strip. |

Compose bind-mounts both SDF files under
`/px4/Tools/simulation/gz/worlds/` so an edit is picked up without a rebuild.
The image also copies them in. Baylands does not contact Gazebo Fuel.

Sensors belong in the vehicle model, never in the world.
