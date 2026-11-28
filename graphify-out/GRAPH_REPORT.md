# Graph Report - px4-fixwing-autoland  (2026-11-28)

## Corpus Check
- 98 files · ~85,341 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 29 file(s) not represented in the graph (top: (none) 8, .msg 5, .mmd 3)

## Summary
- 1476 nodes · 3198 edges · 97 communities (68 shown, 29 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 299 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `59c46aed`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- MissionStateMachine
- mission_service/node.py
- config.py
- math
- qgc
- steps
- event
- test_state_machine.py
- environment
- LandingEnv
- os
- grader_node.py
- run_closed_loop
- render_ulog_demo.py
- rl_land_spike.py
- args
- px4_params.py
- test_repo_hygiene.py
- test_e2e_runner_unit.py
- MissionNode
- e2e_runner.py
- ghcr_retain.py
- px4_sitl
- hooks
- mission.yaml
- rules
- gz_gui_gpu
- services
- TouchdownEnv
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
- build_observation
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
- landing_pattern.py
- health.py
- test_rl_gate.py
- pathlib
- GymnasiumLandingEnv
- e2e_mode
- math
- retain
- build
- unit
- e2e
- subprocess
- fake_rl
- env
- simnet
- x-ros-app
- qgc/entrypoint.sh
- test_rl_agent_core.py
- dataclasses
- mavlink_link.py
- retain
- event
- ci_image_build.sh
- LandingPPOAgent
- log
- math
- grader_node.py
- MockPx4
- ghcr_retain.py
- FakeBackend
- lint
- ci_rl_unit.sh

## God Nodes (most connected - your core abstractions)
1. `MissionStateMachine` - 57 edges
2. `VehicleSnapshot` - 56 edges
3. `LandingEnv` - 37 edges
4. `run_closed_loop()` - 37 edges
5. `event()` - 34 edges
6. `MissionNode` - 32 edges
7. `with` - 29 edges
8. `Px4Command` - 24 edges
9. `to_loiter()` - 23 edges
10. `environment` - 23 edges

## Surprising Connections (you probably didn't know these)
- `test_gym_wrapper_uses_the_given_config()` --uses--> `RLConfig`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/config.py
- `test_path_end_terminal_reaches_the_path_and_still_fails_past_touchdown()` --uses--> `RLConfig`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/config.py
- `test_gym_wrapper_uses_the_given_config()` --uses--> `GymnasiumLandingEnv`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/gym_landing_env.py
- `test_path_end_terminal_reaches_the_path_and_still_fails_past_touchdown()` --uses--> `LandingEnv`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/landing_env.py
- `_quiet()` --uses--> `TouchdownConfig`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/touchdown_env.py

## Import Cycles
- None detected.

## Communities (97 total, 29 thin omitted)

### Community 0 - "MissionStateMachine"
Cohesion: 0.06
Nodes (21): global_to_local_ned(), Px4Command, SetOffboardStream, VehicleSnapshot, apply_airspeed(), apply_attitude(), apply_global_position(), apply_home() (+13 more)

### Community 2 - "config.py"
Cohesion: 0.06
Nodes (33): apply_env_overrides(), _build(), _check(), _coerce(), config_from_dict(), ConfigError, FailsafeCfg, HandoverGateCfg (+25 more)

### Community 3 - "math"
Cohesion: 0.12
Nodes (20): CommandOut, FakeRlBrain, guidance(), ObsView, RequestOut, StatusView, wrap_pi(), FakeRlNode (+12 more)

### Community 4 - "qgc"
Cohesion: 0.25
Nodes (8): build, entrypoint, image, network_mode, profiles, restart, volumes, qgc

### Community 5 - "steps"
Cohesion: 0.38
Nodes (12): steps, steps, steps, steps, steps, continue-on-error, id, if (+4 more)

### Community 6 - "event"
Cohesion: 0.10
Nodes (6): _ContextFilter, _GlobalLevelFilter, JsonFormatter, KvFormatter, make_run_id(), _ModuleToggleFilter

### Community 7 - "test_state_machine.py"
Cohesion: 0.13
Nodes (35): ForwardSetpoint, RlRequestIn, RlRequestType, cfg_warmup(), commands(), ground_snap(), _on_centreline(), _px4_land() (+27 more)

### Community 8 - "environment"
Cohesion: 0.05
Nodes (64): environment, ALL_PROXY, ARTIFACTS_DIR, DISPLAY, E2E_LOITER_ALT_TOL_M, E2E_LOITER_RADIUS_TOL_M, E2E_MAX_OBS_DELAY_S, E2E_MODE (+56 more)

### Community 9 - "LandingEnv"
Cohesion: 0.11
Nodes (17): LandingEnv, create_gate_data(), create_test_data(), test_action_mapping(), test_altitude_correction(), test_invalid_action(), test_invalid_eas(), test_normal_termination() (+9 more)

### Community 10 - "os"
Cohesion: 0.14
Nodes (4): prune(), current_ids(), test_prune_dry_run_deletes_nothing(), test_prune_keeps_newest()

### Community 11 - "grader_node.py"
Cohesion: 0.13
Nodes (17): Grader, _closest_waypoint(), fit_circle(), grade(), loiter_checks(), GradeResult, ObsSample, StatusSample (+9 more)

### Community 12 - "run_closed_loop"
Cohesion: 0.18
Nodes (13): _counter(), run_closed_loop(), RunResult, touchdown_error_m(), path(), test_attempts_exhausted_goes_straight_to_rtl(), test_no_rl_at_all(), test_nominal_handshake_handover_and_landing() (+5 more)

### Community 13 - "render_ulog_demo.py"
Cohesion: 0.12
Nodes (10): main(), state_at(), update(), _dataset(), _decorate_track(), load(), metrics(), render() (+2 more)

### Community 14 - "rl_land_spike.py"
Cohesion: 0.09
Nodes (25): _emit(), _finite(), main(), not_executed_report(), parse_args(), pitch_rad_from_quaternion(), reduce_samples(), render_markdown() (+17 more)

### Community 15 - "args"
Cohesion: 0.13
Nodes (22): APP_GID, APP_UID, GZ_BAYLANDS, PX4_MSGS_TAG, PX4_TAG, QGC_VERSION, ROS_TAG, XRCE_AGENT_TAG (+14 more)

### Community 16 - "px4_params.py"
Cohesion: 0.12
Nodes (14): compare_readback(), consistency_problems(), load_params_file(), ParamsFileError, ParamSpec, parse_params_text(), ReadbackResult, test_compare_readback() (+6 more)

### Community 17 - "test_repo_hygiene.py"
Cohesion: 0.12
Nodes (7): check(), missing_readmes(), test_coverage_table_complete(), test_dockerfiles_multistage_and_non_root(), test_env_example_covers_compose_variables(), test_every_folder_has_a_readme(), test_qground_runtime_dir_is_not_a_project_folder()

### Community 18 - "test_e2e_runner_unit.py"
Cohesion: 0.25
Nodes (11): main(), FakeCompose, ps(), test_actions_run_dir_is_world_writable(), test_clean_pass(), test_explicit_host_uid_is_not_replaced(), test_generated_env_and_compose_use_current_uid(), test_main_retries_are_bounded() (+3 more)

### Community 20 - "e2e_runner.py"
Cohesion: 0.19
Nodes (7): Attempt, compose(), ensure_env(), exited_services(), prepare_run_dir(), render_env(), run_attempt()

### Community 21 - "ghcr_retain.py"
Cohesion: 0.06
Nodes (32): absorb_referencing_versions(), child_digests(), GhcrClient, GhcrError, is_index(), main(), media_type(), next_page() (+24 more)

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

### Community 28 - "TouchdownEnv"
Cohesion: 0.11
Nodes (3): GymnasiumTouchdownEnv, TouchdownBackend, TouchdownEnv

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
Cohesion: 0.14
Nodes (14): px4_sitl, depends_on, depends_on, command, depends_on, image, networks, profiles (+6 more)

### Community 39 - "handover_gate"
Cohesion: 0.29
Nodes (7): handover_gate, along_tolerance_m, course_tolerance_deg, cross_tolerance_m, height_tolerance_m, max_airspeed_mps, min_airspeed_mps

### Community 40 - "with"
Cohesion: 0.08
Nodes (24): with, build-args, cache-from, cache-to, compression-level, context, driver, file (+16 more)

### Community 41 - "px4_sitl/entrypoint.sh"
Cohesion: 0.60
Nodes (5): copy_logs(), log(), on_term(), PX4_PARAM_UXRCE_DDS_AG_IP, entrypoint.sh script

### Community 42 - "build_observation"
Cohesion: 0.21
Nodes (8): MissionConfig, MissionState, build_observation(), Observation, snap_at(), test_invalid_position_gives_nan(), test_observation_runway_frame(), test_unknown_touchdown_alt_gives_nan()

### Community 43 - "gui_up.sh"
Cohesion: 0.33
Nodes (5): HOST_GID, HOST_UID, LIBGL_ALWAYS_SOFTWARE, PX4_GZ_WORLD, gui_up.sh script

### Community 45 - "compose.yaml"
Cohesion: 0.50
Nodes (3): include, path, name

### Community 46 - "failsafe"
Cohesion: 0.50
Nodes (4): failsafe, final_action, max_rl_attempts, rl_lost_loiter_s

### Community 62 - "landing_pattern.py"
Cohesion: 0.12
Nodes (9): LandingTargetCfg, local_ned_to_global(), runway_point_to_ned(), build_landing_pattern(), build_px4_land_mission(), _wp(), MissionItem, test_pattern_geometry() (+1 more)

### Community 63 - "health.py"
Cohesion: 0.28
Nodes (3): HealthBeacon, is_healthy(), test_health_beacon()

### Community 64 - "test_rl_gate.py"
Cohesion: 0.12
Nodes (21): RlInterfaceCfg, FwSetpoint, check_command(), reject(), _clamp(), _finite(), GateResult, GateState (+13 more)

### Community 65 - "pathlib"
Cohesion: 0.12
Nodes (8): build(), find_browser(), build(), find_browser(), run(), test_failure_rl_dropout_safe_fallback(), test_nominal_smoke(), test_takeoff_to_loiter_with_param_readback()

### Community 66 - "GymnasiumLandingEnv"
Cohesion: 0.11
Nodes (6): PPOConfig, GymnasiumLandingEnv, LandingBackend, main(), test_gymnasium_adapter_contract(), test_gym_step_maps_each_action_once()

### Community 67 - "e2e_mode"
Cohesion: 0.12
Nodes (16): default, description, options, type, default, description, required, type (+8 more)

### Community 68 - "math"
Cohesion: 0.14
Nodes (7): angle_diff(), enu_to_ned(), ned_to_enu(), ned_to_runway(), quaternion_to_euler(), RunwayCoordinates, wrap_pi()

### Community 69 - "retain"
Cohesion: 0.15
Nodes (12): concurrency, cancel-in-progress, group, env, IMAGE_REGISTRY, PYTHON_VERSION, jobs, rl-unit (+4 more)

### Community 70 - "build"
Cohesion: 0.25
Nodes (8): needs, runs-on, strategy, timeout-minutes, build, image, fail-fast, matrix

### Community 71 - "unit"
Cohesion: 0.29
Nodes (10): permissions, permissions, unit, actions, contents, packages, permissions, permissions (+2 more)

### Community 72 - "e2e"
Cohesion: 0.20
Nodes (10): env, needs, runs-on, timeout-minutes, E2E_MAX_RETRIES, E2E_MODE, E2E_SCENARIO, E2E_TIMEOUT_S (+2 more)

### Community 74 - "subprocess"
Cohesion: 0.26
Nodes (6): down(), list_images(), remove_images(), _run(), main(), test_docker_down_dry_run()

### Community 75 - "fake_rl"
Cohesion: 0.11
Nodes (19): mission_service, command, depends_on, image, networks, profiles, restart, user (+11 more)

### Community 76 - "env"
Cohesion: 0.33
Nodes (6): DOCKER_BUILD_RECORD_UPLOAD, GITHUB_ACTOR, GITHUB_TOKEN, KEEP_SHA, PACKAGE_OWNER, env

### Community 77 - "simnet"
Cohesion: 0.33
Nodes (5): networks, simnet, driver, internal, name

### Community 79 - "x-ros-app"
Cohesion: 0.33
Nodes (6): x-ros-app, build, image, networks, user, volumes

### Community 82 - "test_rl_agent_core.py"
Cohesion: 0.11
Nodes (15): _Backend, _gate_sample(), _ground(), _GroundBackend, _quiet(), _sample(), _terms(), test_bounce_blocks_success() (+7 more)

### Community 83 - "dataclasses"
Cohesion: 0.12
Nodes (3): RLConfig, test_config(), TouchdownConfig

### Community 84 - "mavlink_link.py"
Cohesion: 0.14
Nodes (7): decode_param_value(), _FakeConn, _FakeMav, _Home, test_decode_param_value_bytewise_int_and_float(), test_read_home_decodes_deg_e7_and_mm(), test_read_home_times_out_when_px4_does_not_answer()

### Community 85 - "retain"
Cohesion: 0.40
Nodes (5): retain, if, needs, runs-on, timeout-minutes

### Community 86 - "event"
Cohesion: 0.23
Nodes (11): event(), get_logger(), setup_logging(), lines(), test_bad_level_falls_back_and_generated_run_id(), test_json_lines_carry_context(), test_kv_format(), test_module_toggle_and_level() (+3 more)

### Community 88 - "LandingPPOAgent"
Cohesion: 0.15
Nodes (4): LandingPPOAgent, test_no_remote_uris(), test_world_name_matches_file_stem(), world_files()

### Community 89 - "log"
Cohesion: 0.17
Nodes (4): log(), MavlinkError, MavlinkLink, main()

### Community 90 - "math"
Cohesion: 0.22
Nodes (11): test_angle_diff_wraps_shortest_way(), test_one_degree_latitude_is_about_111_km(), test_projection_roundtrip_is_centimetre_accurate(), test_quaternion_gimbal_clamp_does_not_raise(), test_quaternion_to_euler_yaw_only(), test_runway_frame_landing_east(), test_runway_point_roundtrip(), test_wrap_pi() (+3 more)

### Community 95 - "lint"
Cohesion: 0.50
Nodes (4): lint, permissions, runs-on, timeout-minutes

## Knowledge Gaps
- **8 isolated node(s):** `px4_fw_rl_landing_sim`, `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID`, `HOST_UID`, `LIBGL_ALWAYS_SOFTWARE` (+3 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 653 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **29 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `MissionStateMachine` connect `MissionStateMachine` to `test_rl_gate.py`, `mission_service/node.py`, `test_state_machine.py`, `build_observation`, `run_closed_loop`, `MissionNode`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `MissionStateMachine` (e.g. with `MissionNode` and `MissionConfig`) actually correct?**
  _`MissionStateMachine` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `px4_fw_rl_landing_sim`, `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID` to the rest of the system?**
  _8 weakly-connected nodes found - possible missing edges._
- **Should `MissionStateMachine` be split into smaller, more focused modules?**
  _Cohesion score 0.06497849976110846 - nodes in this community are weakly interconnected._
- **Why does `run_closed_loop()` connect `run_closed_loop` to `MissionStateMachine`, `mission_service/node.py`, `test_rl_gate.py`, `math`, `test_state_machine.py`, `build_observation`, `render_ulog_demo.py`, `MissionNode`, `MockPx4`, `landing_pattern.py`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `VehicleSnapshot` (e.g. with `MissionNode` and `build_observation()`) actually correct?**
  _`VehicleSnapshot` has 17 INFERRED edges - model-reasoned connections that need verification._
- **Should `config.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06103896103896104 - nodes in this community are weakly interconnected._