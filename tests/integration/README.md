# tests/integration

`test_sitl_integration.py` boots PX4 SITL plus the mission service in compose,
using the headless cpu profile and the `silent` fake RL. It grades param
read-back, arming and the takeoff → loiter capture (radius and altitude
tolerance). Skipped unless Docker is present and `RUN_SITL=1`.
