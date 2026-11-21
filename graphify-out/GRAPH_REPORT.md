# Graph Report - PX4 fixed-wing RL landing simulation (2026-11-21)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 1061 nodes · 2302 edges · 62 communities (46 shown, 16 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 218 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `6d59932a`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 5
- Community 6
- Community 7
- Community 8
- Community 9
- Community 10
- Community 11
- Community 12
- Community 13
- Community 14
- Community 15
- Community 16
- Community 17
- Community 18
- Community 19
- Community 20
- Community 21
- Community 22
- Community 23
- Community 24
- Community 25
- Community 26
- Community 27
- Community 28
- Community 29
- Community 30
- Community 31
- Community 32
- Community 33
- Community 34
- Community 35
- Community 36
- Community 37
- Community 38
- Community 39
- Community 40
- Community 41
- Community 42
- Community 43
- Community 45
- Community 46
- Community 47
- Community 48
- Community 49
- Community 50
- Community 51
- Community 52
- Community 53
- Community 54
- Community 57

## God Nodes (most connected - your core abstractions)
1. `MissionStateMachine` - 57 edges
2. `VehicleSnapshot` - 56 edges
3. `run_closed_loop()` - 37 edges
4. `event()` - 33 edges
5. `MissionNode` - 32 edges
6. `Px4Command` - 24 edges
7. `to_loiter()` - 23 edges
8. `FakeRlBrain` - 20 edges
9. `build_observation()` - 20 edges
10. `environment` - 20 edges

## Surprising Connections (you probably didn't know these)
- `run_closed_loop()` --uses--> `Px4Command`  [INFERRED]
  tests/support/harness.py → src/mission_service/mission_service/model.py
- `MockPx4` --uses--> `Px4Command`  [INFERRED]
  tests/support/kinematic_mock.py → src/mission_service/mission_service/model.py
- `commands()` --uses--> `Px4Command`  [INFERRED]
  tests/unit/test_state_machine.py → src/mission_service/mission_service/model.py
- `run_closed_loop()` --uses--> `RequestGroundSetup`  [INFERRED]
  tests/support/harness.py → src/mission_service/mission_service/model.py
- `test_idle_to_arm_requests_ground_setup_and_sends_takeoff_then_arm()` --uses--> `RequestGroundSetup`  [INFERRED]
  tests/unit/test_state_machine.py → src/mission_service/mission_service/model.py

## Import Cycles
- None detected.

## Communities (62 total, 16 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.09
Nodes (8): global_to_local_ned(), Px4Command, RequestGroundSetup, SetOffboardStream, StatusInfo, VehicleSnapshot, MissionStateMachine, _Takeover

### Community 1 - "Community 1"
Cohesion: 0.06
Nodes (24): LandingTargetCfg, MissionConfig, angle_diff(), enu_to_ned(), local_ned_to_global(), ned_to_enu(), ned_to_runway(), quaternion_to_euler() (+16 more)

### Community 2 - "Community 2"
Cohesion: 0.06
Nodes (33): apply_env_overrides(), _build(), _check(), _coerce(), config_from_dict(), ConfigError, FailsafeCfg, HandoverGateCfg (+25 more)

### Community 3 - "Community 3"
Cohesion: 0.10
Nodes (28): CommandOut, FakeRlBrain, guidance(), ObsView, RequestOut, StatusView, wrap_pi(), FakeRlNode (+20 more)

### Community 4 - "Community 4"
Cohesion: 0.07
Nodes (11): log(), decode_param_value(), MavlinkError, MavlinkLink, MissionNode, _FakeConn, _FakeMav, _Home (+3 more)

### Community 5 - "Community 5"
Cohesion: 0.05
Nodes (49): if, needs, runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group (+41 more)

### Community 6 - "Community 6"
Cohesion: 0.08
Nodes (16): _ContextFilter, event(), get_logger(), _GlobalLevelFilter, JsonFormatter, KvFormatter, make_run_id(), _ModuleToggleFilter (+8 more)

### Community 7 - "Community 7"
Cohesion: 0.14
Nodes (35): ForwardSetpoint, RlRequestIn, RlRequestType, cfg_warmup(), commands(), ground_snap(), _on_centreline(), _px4_land() (+27 more)

### Community 8 - "Community 8"
Cohesion: 0.09
Nodes (41): environment, ARTIFACTS_DIR, E2E_LOITER_ALT_TOL_M, E2E_LOITER_RADIUS_TOL_M, E2E_MAX_OBS_DELAY_S, E2E_MODE, E2E_TIMEOUT_S, E2E_TOUCHDOWN_ALONG_M (+33 more)

### Community 9 - "Community 9"
Cohesion: 0.11
Nodes (22): RlInterfaceCfg, FwSetpoint, RlCommandIn, check_command(), reject(), _clamp(), _finite(), GateResult (+14 more)

### Community 10 - "Community 10"
Cohesion: 0.11
Nodes (6): main(), main(), HealthBeacon, is_healthy(), main(), test_health_beacon()

### Community 11 - "Community 11"
Cohesion: 0.13
Nodes (17): Grader, _closest_waypoint(), fit_circle(), grade(), loiter_checks(), GradeResult, ObsSample, StatusSample (+9 more)

### Community 12 - "Community 12"
Cohesion: 0.13
Nodes (14): _counter(), run_closed_loop(), RunResult, touchdown_error_m(), MockPx4, path(), test_attempts_exhausted_goes_straight_to_rtl(), test_no_rl_at_all() (+6 more)

### Community 13 - "Community 13"
Cohesion: 0.13
Nodes (10): main(), state_at(), update(), _dataset(), _decorate_track(), load(), metrics(), render() (+2 more)

### Community 14 - "Community 14"
Cohesion: 0.12
Nodes (15): apply_airspeed(), apply_attitude(), apply_global_position(), apply_home(), apply_land_detected(), apply_local_position(), apply_mission_result(), apply_odometry() (+7 more)

### Community 15 - "Community 15"
Cohesion: 0.11
Nodes (26): APP_GID, APP_UID, PX4_MSGS_TAG, PX4_TAG, QGC_VERSION, ROS_TAG, XRCE_AGENT_TAG, args (+18 more)

### Community 16 - "Community 16"
Cohesion: 0.12
Nodes (14): compare_readback(), consistency_problems(), load_params_file(), ParamsFileError, ParamSpec, parse_params_text(), ReadbackResult, test_compare_readback() (+6 more)

### Community 17 - "Community 17"
Cohesion: 0.11
Nodes (7): check(), missing_readmes(), compose(), test_coverage_table_complete(), test_dockerfiles_multistage_and_non_root(), test_env_example_covers_compose_variables(), test_every_folder_has_a_readme()

### Community 18 - "Community 18"
Cohesion: 0.15
Nodes (9): build(), find_browser(), build(), find_browser(), down(), list_images(), remove_images(), _run() (+1 more)

### Community 19 - "Community 19"
Cohesion: 0.17
Nodes (12): Attempt, compose(), exited_services(), main(), run_attempt(), FakeCompose, ps(), test_clean_pass() (+4 more)

### Community 20 - "Community 20"
Cohesion: 0.12
Nodes (17): mission_service, command, depends_on, image, networks, profiles, restart, volumes (+9 more)

### Community 21 - "Community 21"
Cohesion: 0.17
Nodes (5): prune(), main(), test_docker_down_dry_run(), test_prune_dry_run_deletes_nothing(), test_prune_keeps_newest()

### Community 22 - "Community 22"
Cohesion: 0.15
Nodes (13): px4_sitl, depends_on, entrypoint, depends_on, image, network_mode, profiles, restart (+5 more)

### Community 23 - "Community 23"
Cohesion: 0.15
Nodes (12): additional_dependencies, args, entry, files, id, language, name, pass_filenames (+4 more)

### Community 24 - "Community 24"
Cohesion: 0.15
Nodes (12): preflight, max_eph_m, max_epv_m, require_mission_upload, require_param_readback, retries, command_attempts, command_retry_s (+4 more)

### Community 25 - "Community 25"
Cohesion: 0.17
Nodes (11): min-spaces-from-content, extends, ignore, max, rules, comments, document-start, line-length (+3 more)

### Community 26 - "Community 26"
Cohesion: 0.18
Nodes (11): resources, deploy, entrypoint, image, network_mode, profiles, restart, volumes (+3 more)

### Community 27 - "Community 27"
Cohesion: 0.20
Nodes (9): networks, simnet, services, driver, name, x-gui-env, DISPLAY, QT_X11_NO_MITSHM (+1 more)

### Community 28 - "Community 28"
Cohesion: 0.20
Nodes (10): micro_xrce_agent, condition, build, depends_on, image, networks, profiles, restart (+2 more)

### Community 29 - "Community 29"
Cohesion: 0.33
Nodes (10): DISPLAY, GZ_GUI_RENDER_ENGINE, LIBGL_ALWAYS_SOFTWARE, NVIDIA_DRIVER_CAPABILITIES, NVIDIA_VISIBLE_DEVICES, QT_X11_NO_MITSHM, XDG_RUNTIME_DIR, environment (+2 more)

### Community 30 - "Community 30"
Cohesion: 0.20
Nodes (10): landing_target, alt_amsl_m, approach_gate_distance_m, final_mode, glide_slope_deg, lat_deg, lon_deg, runway_heading_deg (+2 more)

### Community 31 - "Community 31"
Cohesion: 0.22
Nodes (9): x-common-env, ARTIFACTS_DIR, FASTDDS_BUILTIN_TRANSPORTS, LOG_FORMAT, LOG_LEVEL, LOG_MODULES_OFF, RMW_IMPLEMENTATION, ROS_DOMAIN_ID (+1 more)

### Community 32 - "Community 32"
Cohesion: 0.22
Nodes (9): alt_max_m, alt_min_m, eas_max_mps, eas_min_mps, geofence_radius_m, height_rate_max_mps, height_rate_min_mps, lateral_accel_max_mps2 (+1 more)

### Community 33 - "Community 33"
Cohesion: 0.22
Nodes (9): loiter, alt_agl_m, alt_tolerance_m, center_east_m, center_lat_deg, center_lon_deg, center_north_m, radius_m (+1 more)

### Community 34 - "Community 34"
Cohesion: 0.22
Nodes (9): rl_interface, command_timeout_s, max_command_age_s, max_future_skew_s, min_command_rate_hz, observation_rate_hz, status_rate_hz, takeover_timeout_s (+1 more)

### Community 35 - "Community 35"
Cohesion: 0.22
Nodes (9): timeouts, arm_s, disarm_s, landing_s, loiter_capture_s, offboard_switch_s, preflight_s, px4_link_s (+1 more)

### Community 36 - "Community 36"
Cohesion: 0.54
Nodes (8): interval, retries, start_period, test, timeout, healthcheck, healthcheck, healthcheck

### Community 37 - "Community 37"
Cohesion: 0.25
Nodes (8): px4_land, enabled, loiter_hold_s, wp1_alt_agl_m, wp1_distance_m, wp2_alt_agl_m, wp2_distance_m, wp2_reach_m

### Community 38 - "Community 38"
Cohesion: 0.29
Nodes (7): command, image, networks, profiles, restart, volumes, mission_service

### Community 39 - "Community 39"
Cohesion: 0.29
Nodes (7): handover_gate, along_tolerance_m, course_tolerance_deg, cross_tolerance_m, height_tolerance_m, max_airspeed_mps, min_airspeed_mps

### Community 40 - "Community 40"
Cohesion: 0.33
Nodes (6): command, image, networks, profiles, restart, micro_xrce_agent

### Community 41 - "Community 41"
Cohesion: 0.60
Nodes (5): copy_logs(), log(), on_term(), PX4_PARAM_UXRCE_DDS_AG_IP, entrypoint.sh script

### Community 42 - "Community 42"
Cohesion: 0.47
Nodes (3): run(), test_failure_rl_dropout_safe_fallback(), test_nominal_smoke()

### Community 43 - "Community 43"
Cohesion: 0.40
Nodes (4): HOST_GID, HOST_UID, LIBGL_ALWAYS_SOFTWARE, gui_up.sh script

### Community 45 - "Community 45"
Cohesion: 0.50
Nodes (3): include, path, name

### Community 46 - "Community 46"
Cohesion: 0.50
Nodes (4): failsafe, final_action, max_rl_attempts, rl_lost_loiter_s

## Knowledge Gaps
- **7 isolated node(s):** `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID`, `HOST_UID`, `LIBGL_ALWAYS_SOFTWARE`, `GZ_SIM_RESOURCE_PATH` (+2 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 468 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **16 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `run_closed_loop()` connect `Community 12` to `Community 0`, `Community 1`, `Community 3`, `Community 7`, `Community 9`, `Community 13`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `MissionStateMachine` (e.g. with `MissionNode` and `MissionConfig`) actually correct?**
  _`MissionStateMachine` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID`, `HOST_UID` to the rest of the system?**
  _7 weakly-connected nodes found - possible missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.09350307287093942 - nodes in this community are weakly interconnected._
- **Why does `MissionStateMachine` connect `Community 0` to `Community 1`, `Community 4`, `Community 6`, `Community 7`, `Community 9`, `Community 10`, `Community 12`, `Community 14`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `VehicleSnapshot` (e.g. with `MissionNode` and `build_observation()`) actually correct?**
  _`VehicleSnapshot` has 17 INFERRED edges - model-reasoned connections that need verification._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.05807622504537205 - nodes in this community are weakly interconnected._