# Graph Report - PX4 fixed-wing RL landing simulation (2026-11-22)

## Corpus Check
- 79 files · ~49,013 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 27 file(s) not represented in the graph (top: (none) 8, .msg 5, .mmd 3)

## Summary
- 1062 nodes · 2302 edges · 68 communities (48 shown, 20 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 218 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `a5f3f0ad`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- MissionStateMachine
- build_observation
- config.py
- math
- log
- with
- event
- test_state_machine.py
- environment
- model.py
- json
- grader_node.py
- run_closed_loop
- render_ulog_demo.py
- MissionNode
- args
- test_repo_hygiene.py
- build_validation_report.py
- test_e2e_runner_unit.py
- e2e_grader
- pathlib
- gz_gui
- hooks
- mission.yaml
- rules
- gz_gui_gpu
- services
- px4_sitl
- environment
- landing_target
- x-common-env
- limits
- loiter
- rl_interface
- timeouts
- healthcheck
- px4_land
- mission_service
- handover_gate
- micro_xrce_agent
- px4_sitl/entrypoint.sh
- test_e2e_sitl.py
- gui_up.sh
- compose.yaml
- failsafe
- gz_gui.sh
- run.sh
- healthcheck.sh
- ros_apps/entrypoint.sh
- ci_build.sh
- ci_e2e.sh
- ci_lint.sh
- ci_unit.sh
- px4_fw_rl_landing_sim
- mavlink_link.py
- LogRecord
- mission_service/node.py
- subprocess
- state_machine.py
- e2e_runner.py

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

## Communities (68 total, 20 thin omitted)

### Community 0 - "MissionStateMachine"
Cohesion: 0.11
Nodes (6): global_to_local_ned(), Px4Command, SetOffboardStream, VehicleSnapshot, MissionStateMachine, _Takeover

### Community 1 - "build_observation"
Cohesion: 0.06
Nodes (24): LandingTargetCfg, MissionConfig, angle_diff(), enu_to_ned(), local_ned_to_global(), ned_to_enu(), ned_to_runway(), quaternion_to_euler() (+16 more)

### Community 2 - "config.py"
Cohesion: 0.06
Nodes (32): apply_env_overrides(), _build(), _check(), _coerce(), config_from_dict(), ConfigError, FailsafeCfg, HandoverGateCfg (+24 more)

### Community 3 - "math"
Cohesion: 0.10
Nodes (28): CommandOut, FakeRlBrain, guidance(), ObsView, RequestOut, StatusView, wrap_pi(), FakeRlNode (+20 more)

### Community 4 - "log"
Cohesion: 0.15
Nodes (4): log(), MavlinkError, MavlinkLink, main()

### Community 5 - "with"
Cohesion: 0.05
Nodes (49): if, needs, runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group (+41 more)

### Community 6 - "event"
Cohesion: 0.23
Nodes (10): event(), get_logger(), setup_logging(), lines(), test_bad_level_falls_back_and_generated_run_id(), test_json_lines_carry_context(), test_kv_format(), test_module_toggle_and_level() (+2 more)

### Community 7 - "test_state_machine.py"
Cohesion: 0.14
Nodes (35): ForwardSetpoint, RlRequestIn, RlRequestType, cfg_warmup(), commands(), ground_snap(), _on_centreline(), _px4_land() (+27 more)

### Community 8 - "environment"
Cohesion: 0.09
Nodes (41): environment, ARTIFACTS_DIR, E2E_LOITER_ALT_TOL_M, E2E_LOITER_RADIUS_TOL_M, E2E_MAX_OBS_DELAY_S, E2E_MODE, E2E_TIMEOUT_S, E2E_TOUCHDOWN_ALONG_M (+33 more)

### Community 9 - "model.py"
Cohesion: 0.11
Nodes (22): RlInterfaceCfg, FwSetpoint, RlCommandIn, check_command(), reject(), _clamp(), _finite(), GateResult (+14 more)

### Community 11 - "grader_node.py"
Cohesion: 0.12
Nodes (19): Grader, main(), _closest_waypoint(), fit_circle(), grade(), loiter_checks(), GradeResult, ObsSample (+11 more)

### Community 12 - "run_closed_loop"
Cohesion: 0.13
Nodes (14): _counter(), run_closed_loop(), RunResult, touchdown_error_m(), MockPx4, path(), test_attempts_exhausted_goes_straight_to_rtl(), test_no_rl_at_all() (+6 more)

### Community 13 - "render_ulog_demo.py"
Cohesion: 0.13
Nodes (10): main(), state_at(), update(), _dataset(), _decorate_track(), load(), metrics(), render() (+2 more)

### Community 14 - "MissionNode"
Cohesion: 0.07
Nodes (19): HealthBeacon, StatusInfo, MissionNode, apply_airspeed(), apply_attitude(), apply_global_position(), apply_home(), apply_land_detected() (+11 more)

### Community 15 - "args"
Cohesion: 0.11
Nodes (26): APP_GID, APP_UID, PX4_MSGS_TAG, PX4_TAG, QGC_VERSION, ROS_TAG, XRCE_AGENT_TAG, args (+18 more)

### Community 16 - "test_repo_hygiene.py"
Cohesion: 0.06
Nodes (21): check(), missing_readmes(), compare_readback(), consistency_problems(), load_params_file(), ParamsFileError, ParamSpec, parse_params_text() (+13 more)

### Community 18 - "build_validation_report.py"
Cohesion: 0.24
Nodes (4): build(), find_browser(), build(), find_browser()

### Community 19 - "test_e2e_runner_unit.py"
Cohesion: 0.26
Nodes (9): main(), run_attempt(), FakeCompose, ps(), test_clean_pass(), test_main_retries_are_bounded(), test_main_returns_grader_result(), test_px4_crash_is_detected() (+1 more)

### Community 20 - "e2e_grader"
Cohesion: 0.12
Nodes (17): mission_service, command, depends_on, image, networks, profiles, restart, volumes (+9 more)

### Community 21 - "pathlib"
Cohesion: 0.16
Nodes (3): prune(), main(), test_prune_dry_run_deletes_nothing()

### Community 22 - "gz_gui"
Cohesion: 0.15
Nodes (13): px4_sitl, depends_on, entrypoint, depends_on, image, network_mode, profiles, restart (+5 more)

### Community 23 - "hooks"
Cohesion: 0.15
Nodes (12): additional_dependencies, args, entry, files, id, language, name, pass_filenames (+4 more)

### Community 24 - "mission.yaml"
Cohesion: 0.15
Nodes (12): preflight, max_eph_m, max_epv_m, require_mission_upload, require_param_readback, retries, command_attempts, command_retry_s (+4 more)

### Community 25 - "rules"
Cohesion: 0.17
Nodes (11): min-spaces-from-content, extends, ignore, max, rules, comments, document-start, line-length (+3 more)

### Community 26 - "gz_gui_gpu"
Cohesion: 0.18
Nodes (11): resources, deploy, entrypoint, image, network_mode, profiles, restart, volumes (+3 more)

### Community 27 - "services"
Cohesion: 0.20
Nodes (9): networks, simnet, services, driver, name, x-gui-env, DISPLAY, QT_X11_NO_MITSHM (+1 more)

### Community 28 - "px4_sitl"
Cohesion: 0.20
Nodes (10): micro_xrce_agent, condition, build, depends_on, image, networks, profiles, restart (+2 more)

### Community 29 - "environment"
Cohesion: 0.33
Nodes (10): DISPLAY, GZ_GUI_RENDER_ENGINE, LIBGL_ALWAYS_SOFTWARE, NVIDIA_DRIVER_CAPABILITIES, NVIDIA_VISIBLE_DEVICES, QT_X11_NO_MITSHM, XDG_RUNTIME_DIR, environment (+2 more)

### Community 30 - "landing_target"
Cohesion: 0.20
Nodes (10): landing_target, alt_amsl_m, approach_gate_distance_m, final_mode, glide_slope_deg, lat_deg, lon_deg, runway_heading_deg (+2 more)

### Community 31 - "x-common-env"
Cohesion: 0.22
Nodes (9): x-common-env, ARTIFACTS_DIR, FASTDDS_BUILTIN_TRANSPORTS, LOG_FORMAT, LOG_LEVEL, LOG_MODULES_OFF, RMW_IMPLEMENTATION, ROS_DOMAIN_ID (+1 more)

### Community 32 - "limits"
Cohesion: 0.22
Nodes (9): alt_max_m, alt_min_m, eas_max_mps, eas_min_mps, geofence_radius_m, height_rate_max_mps, height_rate_min_mps, lateral_accel_max_mps2 (+1 more)

### Community 33 - "loiter"
Cohesion: 0.22
Nodes (9): loiter, alt_agl_m, alt_tolerance_m, center_east_m, center_lat_deg, center_lon_deg, center_north_m, radius_m (+1 more)

### Community 34 - "rl_interface"
Cohesion: 0.22
Nodes (9): rl_interface, command_timeout_s, max_command_age_s, max_future_skew_s, min_command_rate_hz, observation_rate_hz, status_rate_hz, takeover_timeout_s (+1 more)

### Community 35 - "timeouts"
Cohesion: 0.22
Nodes (9): timeouts, arm_s, disarm_s, landing_s, loiter_capture_s, offboard_switch_s, preflight_s, px4_link_s (+1 more)

### Community 36 - "healthcheck"
Cohesion: 0.54
Nodes (8): interval, retries, start_period, test, timeout, healthcheck, healthcheck, healthcheck

### Community 37 - "px4_land"
Cohesion: 0.25
Nodes (8): px4_land, enabled, loiter_hold_s, wp1_alt_agl_m, wp1_distance_m, wp2_alt_agl_m, wp2_distance_m, wp2_reach_m

### Community 38 - "mission_service"
Cohesion: 0.29
Nodes (7): command, image, networks, profiles, restart, volumes, mission_service

### Community 39 - "handover_gate"
Cohesion: 0.29
Nodes (7): handover_gate, along_tolerance_m, course_tolerance_deg, cross_tolerance_m, height_tolerance_m, max_airspeed_mps, min_airspeed_mps

### Community 40 - "micro_xrce_agent"
Cohesion: 0.33
Nodes (6): command, image, networks, profiles, restart, micro_xrce_agent

### Community 41 - "px4_sitl/entrypoint.sh"
Cohesion: 0.60
Nodes (5): copy_logs(), log(), on_term(), PX4_PARAM_UXRCE_DDS_AG_IP, entrypoint.sh script

### Community 42 - "test_e2e_sitl.py"
Cohesion: 0.47
Nodes (3): run(), test_failure_rl_dropout_safe_fallback(), test_nominal_smoke()

### Community 43 - "gui_up.sh"
Cohesion: 0.40
Nodes (4): HOST_GID, HOST_UID, LIBGL_ALWAYS_SOFTWARE, gui_up.sh script

### Community 45 - "compose.yaml"
Cohesion: 0.50
Nodes (3): include, path, name

### Community 46 - "failsafe"
Cohesion: 0.50
Nodes (4): failsafe, final_action, max_rl_attempts, rl_lost_loiter_s

### Community 62 - "mavlink_link.py"
Cohesion: 0.15
Nodes (7): decode_param_value(), _FakeConn, _FakeMav, _Home, test_decode_param_value_bytewise_int_and_float(), test_read_home_decodes_deg_e7_and_mm(), test_read_home_times_out_when_px4_does_not_answer()

### Community 63 - "LogRecord"
Cohesion: 0.11
Nodes (5): _ContextFilter, _GlobalLevelFilter, JsonFormatter, KvFormatter, _ModuleToggleFilter

### Community 65 - "subprocess"
Cohesion: 0.26
Nodes (6): down(), list_images(), remove_images(), _run(), test_takeoff_to_loiter_with_param_readback(), test_docker_down_dry_run()

### Community 67 - "e2e_runner.py"
Cohesion: 0.29
Nodes (3): Attempt, compose(), exited_services()

## Knowledge Gaps
- **7 isolated node(s):** `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID`, `HOST_UID`, `LIBGL_ALWAYS_SOFTWARE`, `GZ_SIM_RESOURCE_PATH` (+2 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 469 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **20 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `run_closed_loop()` connect `run_closed_loop` to `MissionStateMachine`, `build_observation`, `state_machine.py`, `math`, `test_state_machine.py`, `model.py`, `render_ulog_demo.py`, `MissionNode`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `MissionStateMachine` (e.g. with `MissionNode` and `MissionConfig`) actually correct?**
  _`MissionStateMachine` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID`, `HOST_UID` to the rest of the system?**
  _7 weakly-connected nodes found - possible missing edges._
- **Should `MissionStateMachine` be split into smaller, more focused modules?**
  _Cohesion score 0.10547875064004096 - nodes in this community are weakly interconnected._
- **Why does `MissionStateMachine` connect `MissionStateMachine` to `mission_service/node.py`, `build_observation`, `state_machine.py`, `test_state_machine.py`, `model.py`, `run_closed_loop`, `MissionNode`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `VehicleSnapshot` (e.g. with `MissionNode` and `build_observation()`) actually correct?**
  _`VehicleSnapshot` has 17 INFERRED edges - model-reasoned connections that need verification._
- **Should `build_observation` be split into smaller, more focused modules?**
  _Cohesion score 0.05807622504537205 - nodes in this community are weakly interconnected._