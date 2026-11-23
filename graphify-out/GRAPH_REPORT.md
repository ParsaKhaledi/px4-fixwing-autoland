# Graph Report - px4-fixwing-autoland  (2026-11-23)

## Corpus Check
- 83 files · ~61,097 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 29 file(s) not represented in the graph (top: (none) 8, .msg 5, .mmd 3)

## Summary
- 1227 nodes · 2612 edges · 86 communities (63 shown, 23 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 223 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `36219bad`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- MissionStateMachine
- MissionNode
- config.py
- math
- qgc
- steps
- event
- test_state_machine.py
- environment
- event
- os
- grader_node.py
- run_closed_loop
- render_ulog_demo.py
- RlCommandIn
- args
- test_repo_hygiene.py
- test_repo_hygiene.py
- e2e_runner.py
- test_e2e_runner_unit.py
- e2e_grader
- ghcr_retain.py
- px4_sitl
- hooks
- mission.yaml
- rules
- gz_gui_gpu
- services
- mavlink_link.py
- healthcheck
- landing_target
- x-common-env
- limits
- loiter
- rl_interface
- timeouts
- px4_land
- mission_service
- handover_gate
- with
- px4_sitl/entrypoint.sh
- setup_logging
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
- geo.py
- math
- test_rl_gate.py
- subprocess
- build_validation_report.py
- e2e_mode
- model.py
- retain
- build
- unit
- e2e
- pathlib
- fake_rl
- env
- config.py
- landing_pattern.py
- conftest.py
- x-ros-app
- retain
- qgc/entrypoint.sh
- ci_image_build.sh

## God Nodes (most connected - your core abstractions)
1. `MissionStateMachine` - 57 edges
2. `VehicleSnapshot` - 56 edges
3. `run_closed_loop()` - 37 edges
4. `event()` - 34 edges
5. `MissionNode` - 32 edges
6. `with` - 28 edges
7. `Px4Command` - 24 edges
8. `environment` - 23 edges
9. `to_loiter()` - 23 edges
10. `FakeRlBrain` - 20 edges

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

## Communities (86 total, 23 thin omitted)

### Community 0 - "MissionStateMachine"
Cohesion: 0.08
Nodes (19): global_to_local_ned(), Px4Command, SetOffboardStream, VehicleSnapshot, apply_airspeed(), apply_attitude(), apply_global_position(), apply_home() (+11 more)

### Community 1 - "MissionNode"
Cohesion: 0.09
Nodes (6): HealthBeacon, is_healthy(), MissionNode, fw_setpoint_msgs(), offboard_mode_msg(), test_health_beacon()

### Community 2 - "config.py"
Cohesion: 0.11
Nodes (19): apply_env_overrides(), _build(), _coerce(), config_from_dict(), ConfigError, load_config(), _raise(), _section() (+11 more)

### Community 3 - "math"
Cohesion: 0.13
Nodes (20): CommandOut, FakeRlBrain, guidance(), ObsView, RequestOut, StatusView, wrap_pi(), FakeRlNode (+12 more)

### Community 4 - "qgc"
Cohesion: 0.15
Nodes (13): px4_sitl, depends_on, depends_on, depends_on, condition, depends_on, entrypoint, image (+5 more)

### Community 5 - "steps"
Cohesion: 0.40
Nodes (11): steps, steps, steps, steps, continue-on-error, id, if, name (+3 more)

### Community 6 - "event"
Cohesion: 0.10
Nodes (6): _ContextFilter, _GlobalLevelFilter, JsonFormatter, KvFormatter, make_run_id(), _ModuleToggleFilter

### Community 7 - "test_state_machine.py"
Cohesion: 0.15
Nodes (34): RlRequestIn, RlRequestType, cfg_warmup(), commands(), ground_snap(), _on_centreline(), _px4_land(), rl_cmd() (+26 more)

### Community 8 - "environment"
Cohesion: 0.05
Nodes (64): environment, ALL_PROXY, ARTIFACTS_DIR, DISPLAY, E2E_LOITER_ALT_TOL_M, E2E_LOITER_RADIUS_TOL_M, E2E_MAX_OBS_DELAY_S, E2E_MODE (+56 more)

### Community 9 - "event"
Cohesion: 0.15
Nodes (5): log(), event(), MavlinkError, MavlinkLink, main()

### Community 10 - "os"
Cohesion: 0.14
Nodes (3): prune(), test_prune_dry_run_deletes_nothing(), test_prune_keeps_newest()

### Community 11 - "grader_node.py"
Cohesion: 0.11
Nodes (18): Grader, main(), _closest_waypoint(), fit_circle(), grade(), loiter_checks(), GradeResult, ObsSample (+10 more)

### Community 12 - "run_closed_loop"
Cohesion: 0.14
Nodes (14): _counter(), run_closed_loop(), RunResult, touchdown_error_m(), MockPx4, path(), test_attempts_exhausted_goes_straight_to_rtl(), test_no_rl_at_all() (+6 more)

### Community 13 - "render_ulog_demo.py"
Cohesion: 0.13
Nodes (10): main(), state_at(), update(), _dataset(), _decorate_track(), load(), metrics(), render() (+2 more)

### Community 14 - "RlCommandIn"
Cohesion: 0.18
Nodes (9): RlInterfaceCfg, FwSetpoint, check_command(), reject(), _clamp(), _finite(), GateResult, GateState (+1 more)

### Community 15 - "args"
Cohesion: 0.13
Nodes (21): APP_GID, APP_UID, PX4_MSGS_TAG, PX4_TAG, QGC_VERSION, ROS_TAG, XRCE_AGENT_TAG, args (+13 more)

### Community 16 - "test_repo_hygiene.py"
Cohesion: 0.11
Nodes (14): compare_readback(), consistency_problems(), load_params_file(), ParamsFileError, ParamSpec, parse_params_text(), ReadbackResult, test_compare_readback() (+6 more)

### Community 17 - "test_repo_hygiene.py"
Cohesion: 0.11
Nodes (8): check(), missing_readmes(), compose(), test_coverage_table_complete(), test_dockerfiles_multistage_and_non_root(), test_env_example_covers_compose_variables(), test_every_folder_has_a_readme(), test_qground_runtime_dir_is_not_a_project_folder()

### Community 18 - "e2e_runner.py"
Cohesion: 0.14
Nodes (7): Attempt, compose(), current_ids(), ensure_env(), exited_services(), prepare_run_dir(), render_env()

### Community 19 - "test_e2e_runner_unit.py"
Cohesion: 0.25
Nodes (12): main(), run_attempt(), FakeCompose, ps(), test_actions_run_dir_is_world_writable(), test_clean_pass(), test_explicit_host_uid_is_not_replaced(), test_generated_env_and_compose_use_current_uid() (+4 more)

### Community 20 - "e2e_grader"
Cohesion: 0.17
Nodes (12): mission_service, command, depends_on, image, networks, profiles, restart, user (+4 more)

### Community 21 - "ghcr_retain.py"
Cohesion: 0.06
Nodes (33): absorb_referencing_versions(), child_digests(), GhcrClient, GhcrError, is_index(), main(), media_type(), next_page() (+25 more)

### Community 22 - "px4_sitl"
Cohesion: 0.22
Nodes (9): micro_xrce_agent, condition, depends_on, image, networks, profiles, restart, volumes (+1 more)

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

### Community 28 - "mavlink_link.py"
Cohesion: 0.15
Nodes (7): decode_param_value(), _FakeConn, _FakeMav, _Home, test_decode_param_value_bytewise_int_and_float(), test_read_home_decodes_deg_e7_and_mm(), test_read_home_times_out_when_px4_does_not_answer()

### Community 29 - "healthcheck"
Cohesion: 0.54
Nodes (8): interval, retries, start_period, test, timeout, healthcheck, healthcheck, healthcheck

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

### Community 37 - "px4_land"
Cohesion: 0.25
Nodes (8): px4_land, enabled, loiter_hold_s, wp1_alt_agl_m, wp1_distance_m, wp2_alt_agl_m, wp2_distance_m, wp2_reach_m

### Community 38 - "mission_service"
Cohesion: 0.25
Nodes (8): command, image, networks, profiles, restart, user, volumes, mission_service

### Community 39 - "handover_gate"
Cohesion: 0.29
Nodes (7): handover_gate, along_tolerance_m, course_tolerance_deg, cross_tolerance_m, height_tolerance_m, max_airspeed_mps, min_airspeed_mps

### Community 40 - "with"
Cohesion: 0.08
Nodes (24): with, build-args, cache-from, cache-to, compression-level, context, driver, file (+16 more)

### Community 41 - "px4_sitl/entrypoint.sh"
Cohesion: 0.60
Nodes (5): copy_logs(), log(), on_term(), PX4_PARAM_UXRCE_DDS_AG_IP, entrypoint.sh script

### Community 42 - "setup_logging"
Cohesion: 0.25
Nodes (10): get_logger(), setup_logging(), lines(), test_bad_level_falls_back_and_generated_run_id(), test_json_lines_carry_context(), test_kv_format(), test_module_toggle_and_level(), test_per_module_debug() (+2 more)

### Community 43 - "gui_up.sh"
Cohesion: 0.33
Nodes (5): HOST_GID, HOST_UID, LIBGL_ALWAYS_SOFTWARE, PX4_GZ_WORLD, gui_up.sh script

### Community 45 - "compose.yaml"
Cohesion: 0.50
Nodes (3): include, path, name

### Community 46 - "failsafe"
Cohesion: 0.50
Nodes (4): failsafe, final_action, max_rl_attempts, rl_lost_loiter_s

### Community 62 - "geo.py"
Cohesion: 0.14
Nodes (7): angle_diff(), enu_to_ned(), ned_to_enu(), ned_to_runway(), quaternion_to_euler(), RunwayCoordinates, wrap_pi()

### Community 63 - "math"
Cohesion: 0.17
Nodes (11): test_angle_diff_wraps_shortest_way(), test_one_degree_latitude_is_about_111_km(), test_projection_roundtrip_is_centimetre_accurate(), test_quaternion_gimbal_clamp_does_not_raise(), test_quaternion_to_euler_yaw_only(), test_runway_frame_landing_east(), test_runway_point_roundtrip(), test_wrap_pi() (+3 more)

### Community 64 - "test_rl_gate.py"
Cohesion: 0.32
Nodes (12): cmd(), run(), test_altitude_floor_and_rl_full_bypass(), test_clamping(), test_eas_nan_means_px4_default(), test_height_rate_takes_precedence_and_is_clamped(), test_lateral_accel_only_is_enough(), test_out_of_order_and_duplicate() (+4 more)

### Community 65 - "subprocess"
Cohesion: 0.26
Nodes (6): down(), list_images(), remove_images(), _run(), main(), test_docker_down_dry_run()

### Community 66 - "build_validation_report.py"
Cohesion: 0.24
Nodes (4): build(), find_browser(), build(), find_browser()

### Community 67 - "e2e_mode"
Cohesion: 0.12
Nodes (16): default, description, options, type, default, description, required, type (+8 more)

### Community 68 - "model.py"
Cohesion: 0.10
Nodes (12): MissionConfig, ForwardSetpoint, MissionState, RequestGroundSetup, RlCommandIn, StatusInfo, build_observation(), Observation (+4 more)

### Community 69 - "retain"
Cohesion: 0.17
Nodes (11): concurrency, cancel-in-progress, group, env, IMAGE_REGISTRY, PYTHON_VERSION, jobs, unit (+3 more)

### Community 70 - "build"
Cohesion: 0.25
Nodes (8): needs, runs-on, strategy, timeout-minutes, build, image, fail-fast, matrix

### Community 71 - "unit"
Cohesion: 0.25
Nodes (11): permissions, permissions, lint, permissions, runs-on, timeout-minutes, actions, contents (+3 more)

### Community 72 - "e2e"
Cohesion: 0.20
Nodes (10): env, needs, runs-on, timeout-minutes, E2E_MAX_RETRIES, E2E_MODE, E2E_SCENARIO, E2E_TIMEOUT_S (+2 more)

### Community 74 - "pathlib"
Cohesion: 0.17
Nodes (4): run(), test_failure_rl_dropout_safe_fallback(), test_nominal_smoke(), test_takeoff_to_loiter_with_param_readback()

### Community 75 - "fake_rl"
Cohesion: 0.25
Nodes (8): build, command, image, networks, profiles, user, volumes, fake_rl

### Community 76 - "env"
Cohesion: 0.33
Nodes (6): DOCKER_BUILD_RECORD_UPLOAD, GITHUB_ACTOR, GITHUB_TOKEN, KEEP_SHA, PACKAGE_OWNER, env

### Community 77 - "config.py"
Cohesion: 0.14
Nodes (12): _check(), FailsafeCfg, HandoverGateCfg, LoiterCfg, _num(), PreflightCfg, Px4LandCfg, RetriesCfg (+4 more)

### Community 79 - "landing_pattern.py"
Cohesion: 0.21
Nodes (7): LandingTargetCfg, local_ned_to_global(), runway_point_to_ned(), build_landing_pattern(), build_px4_land_mission(), _wp(), MissionItem

### Community 82 - "x-ros-app"
Cohesion: 0.33
Nodes (6): x-ros-app, build, image, networks, user, volumes

### Community 83 - "retain"
Cohesion: 0.40
Nodes (5): retain, if, needs, runs-on, timeout-minutes

## Knowledge Gaps
- **8 isolated node(s):** `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID`, `HOST_UID`, `LIBGL_ALWAYS_SOFTWARE`, `PX4_GZ_WORLD` (+3 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 557 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **23 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `MissionStateMachine` connect `MissionStateMachine` to `MissionNode`, `model.py`, `test_state_machine.py`, `run_closed_loop`, `RlCommandIn`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `MissionStateMachine` (e.g. with `MissionNode` and `MissionConfig`) actually correct?**
  _`MissionStateMachine` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID`, `HOST_UID` to the rest of the system?**
  _8 weakly-connected nodes found - possible missing edges._
- **Should `MissionStateMachine` be split into smaller, more focused modules?**
  _Cohesion score 0.07515777395295467 - nodes in this community are weakly interconnected._
- **Why does `log()` connect `event` to `MissionStateMachine`, `MissionNode`, `e2e_runner.py`, `test_e2e_runner_unit.py`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `VehicleSnapshot` (e.g. with `MissionNode` and `build_observation()`) actually correct?**
  _`VehicleSnapshot` has 17 INFERRED edges - model-reasoned connections that need verification._
- **Should `MissionNode` be split into smaller, more focused modules?**
  _Cohesion score 0.09247311827956989 - nodes in this community are weakly interconnected._