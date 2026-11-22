# Roadmap: simulation → RL integration → hardware

## Phase 0: this repository (done offline)
- [x] Mission state machine, RL gate, failsafes, logging, config validation
- [x] RL interface spec + ROS 2 messages + fake RL with 9 scenarios
- [x] Offline closed-loop contract tests (kinematic mock), unit tests, linters
- [x] Docker/compose layout with cpu/gui/gpu/test profiles, CI workflow

## Phase 1: SITL bring-up
Done on this host, with the limits in [validation_report.md](validation_report.md):

1. Images `fwrl/*:0.1.0` are built. On the graded flights the agent, PX4 and
   the mission service became healthy. A separate `scripts/run.sh cpu` with no
   grader was not left up.
2. `ground_setup.json` on the nominal and integration runs has `ok: true`
   (param read-back and the landing pattern).
3. Integration `20261121T184526Z` passed: takeoff, loiter captured, radius
   error 16.49 m, altitude error 1.88 m. The grader stops there. Earlier
   attempts were removed by another compose and have no grade.
4. Nominal: Offboard and `DO_LAND_START` flew. The grader failed the 30 m
   along-track limit (stop 51.5 m past the target). Loiter radius error was 0.53 m.
5. `failure silent`, `dropout`, and `stale` passed and disarmed after RTL.
   `dropout` took over, then lost the link. `garbage` was still in `FAILSAFE_RTL`
   at the timeout (grader exit 0 because that state is a safe end; it did not land).
6. `FW_LND_USETER` 0, `FW_LND_ABORT` 0 and `PX4_HOME_ALT` 0 are in place. The
   grader's touchdown limit stays at 30 m. The rollout is still longer than
   that. Parsa accepts the baseline stop of about 55 m. The landing was not
   tuned.
7. A Gazebo camera recording was not made (the view stays inside the terrain).
   `docs/media/demo.mp4` is an animated plot of the `px4_land` ulog
   `20261121T185816Z`. The kinematic GIF stays labelled illustrative.
   Those flights were on this host. GitHub Actions had not run them. The
   `RUN_SITL_E2E` gate has since been removed; the workflow now builds and
   flies `px4_land` on every push and pull request ([ci.md](ci.md)).
   `px4_land` flew and landed via RTL.
   Waypoint errors were 1.41 m and 2.16 m. Touchdown was −54.6 m along and
   −2.1 m cross. Parsa accepts that stop. The grader's 30 m check still
   fails and was not changed.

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
