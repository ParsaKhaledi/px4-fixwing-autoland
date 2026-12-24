# Test coverage map

Every component and rule has at least one test. `scripts/check_coverage_table.py`
(pre-commit and CI lint) fails if a row has no test or names a file that doesn't exist.

Levels:
- **U** = unit (offline)
- **C** = contract (offline closed loop with the kinematic mock)
- **I** = SITL integration
- **E** = SITL e2e

I and E need Docker and `RUN_SITL=1`. They were executed on this host on
21 November 2026; the pass/fail record is
[validation_report.md](validation_report.md), not this table.

| Component / rule | What is checked | Tests |
|---|---|---|
| Geodesy and runway frame | PX4 projection round trip, angle wrap, NED/ENU, runway along/cross | `tests/unit/test_geo.py` (U) |
| Mission config validation | schema, cross-field checks, all errors listed, env overrides, fail fast | `tests/unit/test_config.py` (U) |
| PX4 params file (GPS-only EKF2) | parsing, GPS_CTRL 7, EV/OF/RNG/AGP/DRAG 0, read-back compare, consistency with mission.yaml | `tests/unit/test_px4_params.py` (U), `tests/integration/test_sitl_integration.py` (I) |
| Landing pattern | DO_LAND_START → gate waypoint → NAV_LAND geometry | `tests/unit/test_landing_pattern.py` (U) |
| RL command gate | every reject reason, clamping, height-rate precedence, AMSL conversion | `tests/unit/test_rl_gate.py` (U) |
| Mission state machine | every transition, timeouts, bounded retries, link loss, PX4 restart, rl_full | `tests/unit/test_state_machine.py` (U) |
| Observation builder | frames, units, NaN handling | `tests/unit/test_observation.py` (U) |
| RL handshake and failure contract | nominal + 8 fault scenarios, attempts, link blip, no RL | `tests/unit/test_rl_contract.py` (C), `tests/e2e/test_e2e_sitl.py` (E) |
| Fake RL scenarios | each scenario's scripted behaviour, takeover delay, guidance law | `tests/unit/test_fake_rl_brain.py` (U) |
| Grader | circle fit, tolerance modes, timestamp checks, failure mode grades only the fallback, `short` grades two full flights with the reset between them, `rl_land` fails if nav_state leaves OFFBOARD before the 0.2 m/s stop or before the 0.5 m/s flap window | `tests/unit/test_health_and_grading.py` (U) |
| RL pipeline grade (rl_land + rl_service) | policy hash announced, inference rate, accepted/rejected commands, direct pitch/throttle reached PX4, RL_ROLLOUT sequence, stop point | `tests/unit/test_health_and_grading.py` (U), `tests/e2e/test_e2e_runner_unit.py` (U) |
| rl_service (policy artifact + inference loop) | manifest + sha256 check, unapproved PPO refused, baseline phases LEG→FINAL→FLARE→ROLLOUT, handshake, stale skip, 20 Hz stats | `tests/unit/test_rl_service.py` (U) |
| rl_land closed loop | rl_service + rl_gate + state machine on the kinematic mock: Offboard from takeover to stop, touchdown, disarm | `tests/unit/test_rl_land_closed_loop.py` (C) |
| rl_land PX4 params | identical to the default except `COM_DISARM_LAND -1` | `tests/unit/test_px4_params.py` (U) |
| Health beacon | file freshness for the Docker healthcheck | `tests/unit/test_health_and_grading.py` (U) |
| Structured logging | JSON/kv, run id, module toggles, per-module level, artifacts file | `tests/unit/test_logging.py` (U) |
| Topic names and MAVLink decoding | versioned `_v1` topics, bytewise int params, one `PARAM_REQUEST_LIST` for read-back | `tests/unit/test_topics_and_mavlink.py` (U) |
| Training reset model name | v1.18 spawn name `rc_cessna_0`; delete fails if `gz model --list` still shows it; the next create uses `rc_cessna_1` (then `_2`, …) so leaked gz-sim 8.16 GPS publishers are not reused; ready requires the pad (`PX4_HOME_*`), not the new EKF home | `tests/unit/test_sim_reset.py` (U), `tests/unit/test_geo.py` (U), `tests/unit/test_gz_wrapper.py` (U) |
| E2E runner | world reset, crash detection, timeout, bounded retries | `tests/e2e/test_e2e_runner_unit.py` (U) |
| Cleanup scripts | artifact pruning, dry run, project-scoped docker commands | `tests/unit/test_cleanup.py` (U) |
| Repo rules | README in every folder, compose profiles, healthchecks, depends_on healthy, single network, no `latest`, multi-stage non-root Dockerfiles, `.env.example` complete, CI headless (cpu only), module docstrings | `tests/unit/test_repo_hygiene.py` (U) |
| Gazebo worlds | `<world name>` matches the file stem; no remote `<uri>`; pad centre is the short touchdown and the bound is 15 m outside it; demo has the north takeoff runway and the east landing runway | `tests/unit/test_gz_worlds.py` (U) |
| GHCR retention | last successful build kept; index children and attestations not deleted | `tests/unit/test_ghcr_retain.py` (U) |
| RL landing spike harness | not-executed report has null measurements; quaternion pitch; sample reducer; ulog name scan; Offboard-hold reducer; speed-factor ladder | `tests/unit/test_rl_land_spike.py` (U) |
| Faster-than-realtime sim time | `USE_SIM_TIME` switch; `clock_bridge` compose service; `UXRCE_DDS_SYNCT 0`; gravity fix is upstream in PX4 v1.18.0 (PX4#27488); achieved-speed summary | `tests/unit/test_sim_time.py` (U), `tests/unit/test_rl_land_spike.py` (U) |
| Model scale bake (Shape B) | `S_max=10` reject; √S / S³ / S⁵ factors; SDF length/mass/inertia/area/motor; T/W sanity; pre-tune param merge; Autotune episode + 1× vs 4× prefer; gain merge; service CLI/env; e2e_runner √S EAS + fail-fast scale; compose MODEL_SCALE selects baked params; stock×S short gates (along/total 60·S, cross 30·S, waypoints 30·S) | `tests/unit/test_model_scale_contract.py` (U), `tests/unit/test_model_scale_sdf.py` (U), `tests/unit/test_model_scale_tw_check.py` (U), `tests/unit/test_model_scale_param_bake.py` (U), `tests/unit/test_model_scale_gain_compare.py` (U), `tests/unit/test_model_scale_autotune_stub.py` (U), `tests/unit/test_model_scale_autotune_runner.py` (U), `tests/unit/test_model_scale_autotune_service.py` (U), `tests/unit/test_e2e_model_scale_env.py` (U), `tests/unit/test_px4_params.py` (U), `tests/unit/test_config.py` (U), `tests/unit/test_repo_hygiene.py` (U) |
| RL core C1–C5 | gym config, two-point path, map-once, TouchdownEnv terms and terminations, path-end terminal, pitch-box rate limit and the 1% acceptance gate | `tests/unit/test_rl_agent_core.py` (U) |
| Takeoff → loiter in SITL | param read-back, arming gates, loiter radius and altitude | `tests/integration/test_sitl_integration.py` (I) |
| Full mission in SITL | nominal landing tolerances; RL dropout → safe fallback | `tests/e2e/test_e2e_sitl.py` (E) |
