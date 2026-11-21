# includes/gz

Empty on purpose. The stock PX4 `default` world and the `rc_cessna` model, with
its stock sensors, are used as shipped in PX4 v1.17.0.

To add a world (for example one with wind):
1. put the `.sdf` here and mount it into `px4_sitl` at
   `/px4/Tools/simulation/gz/worlds/`,
2. set `PX4_GZ_WORLD`.

Sensors always belong in the vehicle model, never in the world.
