# includes/gz

Custom Gazebo Harmonic worlds mounted into `px4_sitl`.

| File | `PX4_GZ_WORLD` | What it is |
|---|---|---|
| `pad.sdf` | `pad` | Green field, white landing pad and a darker bound at the short touchdown. **cpu and GUI default.** The pad is paint. Collision stays the infinite ground plane. |
| `demo.sdf` | `demo` | Takeoff runway running north from spawn, landing runway running east through the demo touchdown. Used by the demo and RL flights. |
| `baylands.sdf` | `baylands` | PX4 baylands world with local `model://` includes. Terrain and water are baked into the image at `/opt/gz_models` (CC-BY-4.0). Explicit: set `PX4_GZ_WORLD=baylands`. The park mesh is rotated and shifted so the cessna at world `0 0 0` sits on a clear east-west strip. |
| (stock in image) | `default` | Grey plane. Not the default of this stack. |

Compose bind-mounts the SDF files under
`/px4/Tools/simulation/gz/worlds/` so an edit is picked up without a rebuild.
The image also copies them in. Baylands does not contact Gazebo Fuel.

Sensors belong in the vehicle model, never in the world.
