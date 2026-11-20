# Roadmap: simulation → RL integration → hardware

## Phase 0: this repository (done offline)
- [x] Mission state machine, RL gate, failsafes, logging, config validation
- [x] RL interface spec + ROS 2 messages + fake RL with 9 scenarios
- [x] Offline closed-loop contract tests (kinematic mock), unit tests, linters
- [x] Docker/compose layout with cpu/gui/gpu/test profiles, CI workflow

## Phase 1: SITL bring-up (needs a Docker host)
1. `scripts/ci_build.sh`, then `scripts/run.sh cpu`. Check that all three services become healthy.
2. Check `artifacts/<run>/ground_setup.json`: every param read back and the landing pattern uploaded.
3. `scripts/ci_e2e.sh integration`: takeoff → loiter capture.
4. `scripts/ci_e2e.sh nominal`: confirm that the FW lateral/longitudinal offboard
   path flies (decision 1) and that `DO_LAND_START` starts the landing pattern.
5. `scripts/ci_e2e.sh failure dropout`: RL loss → loiter → RTL landing.
6. Tune the gate and landing (`FW_LND_*`, `NAV_LOITER_RAD`, gate tolerances) and set the grader tolerances.
7. Record a real Gazebo demo GIF to replace the illustrative one. Turn on
   `RUN_SITL_E2E` in GitHub.

## Phase 2: RL integration
1. Train or plug in the RL service against `docs/rl_interface.md` (start from the minimal client).
2. Domain randomisation in SITL: wind (`PX4_GZ_WORLD` with wind plugin), GPS noise
   and dropouts, start positions, landing heading.
3. Run it as an extra compose service in the `test` network. Score with the grader
   (touchdown along/cross error, approach stability).
4. Decide on `final_mode`. `rl_full` should stay research-only until it is proven.

## Phase 3: hardware (fixed-wing with PX4 v1.17 FMU)
1. Same params file (minus SITL-only ones); companion computer runs mission
   service + agent over serial (`UXRCE_DDS_CFG`); RL on the companion.
2. A physical RC kill switch and manual override. Revisit `COM_RC_IN_MODE` (4 = no
   RC in SITL) and `NAV_DLL_ACT`.
3. HITL first, then flights with the RL only in loiter, then gate approaches with a
   safety pilot, then landings.
4. Use RTK GPS or accept a larger touchdown box: GPS-only height without a
   rangefinder is the main limitation for the flare.
