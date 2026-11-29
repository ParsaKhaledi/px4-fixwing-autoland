# Graph Report - px4-fixwing-autoland  (2026-11-30)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 1828 nodes · 4073 edges · 111 communities (81 shown, 30 thin omitted)
- Extraction: 90% EXTRACTED · 10% INFERRED · 0% AMBIGUOUS · INFERRED: 404 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `bae69a0f`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- ghcr_retain.py
- rl_land_spike.py
- run_closed_loop
- environment
- ._ground_setup
- mission_service/config.py
- GymnasiumLandingEnv
- px4_params.py
- LandingEnv
- FakeRlBrain
- TouchdownEnv
- logging_setup.py
- test_state_machine.py
- e2e_runner.py
- MissionStateMachine
- grade
- pathlib
- test_rl_agent_core.py
- event
- rl_gate.py
- args
- mission_service/node.py
- test_repo_hygiene.py
- with
- geo.py
- VehicleSnapshot
- with
- test_rl_gate.py
- os
- typing
- math
- steps
- limits
- state_machine.py
- e2e_mode
- jobs
- gz_gui
- hooks
- mission.yaml
- rules
- mission_service
- fake_rl
- gz_gui_gpu
- grader_node.py
- Grader
- services
- px4_sitl
- x-common-env
- contents
- e2e
- spike
- speed_factor
- landing_target
- healthcheck
- rl-land-spike.yml
- steps
- ci_rl_land_spike.sh
- loiter
- rl_interface
- timeouts
- e2e_grader
- fw_setpoint_msgs
- build
- px4_land
- test_gz_worlds.py
- clock_bridge
- qgc
- handover_gate
- simnet
- px4_sitl/entrypoint.sh
- gui_up.sh
- test_e2e_sitl.py
- setuptools
- preflight
- compose.yaml
- lint
- gz_gui.sh
- ci_e2e.sh
- run.sh
- ._log_rl_summary
- healthcheck.sh
- qgc/entrypoint.sh
- ros_apps/entrypoint.sh
- ci_build.sh
- ci_image_build.sh
- ci_lint.sh
- ci_rl_unit.sh
- ci_unit.sh
- fake_rl/__init__.py
- support/__init__.py
- px4_fw_rl_landing_sim
- e2e/__init__.py
- tests/__init__.py
- unit/__init__.py
- px4_fw_rl_landing_sim
- e2e/__init__.py
- tests/__init__.py
- integration/__init__.py
- unit/__init__.py
- ci_rl_unit.sh
- ci_unit.sh
- px4_fw_rl_landing_sim

## God Nodes (most connected - your core abstractions)
1. `MissionStateMachine` - 60 edges
2. `VehicleSnapshot` - 58 edges
3. `LandingEnv` - 37 edges
4. `run_closed_loop()` - 37 edges
5. `event()` - 34 edges
6. `with` - 30 edges
7. `MissionNode` - 29 edges
8. `to_loiter()` - 28 edges
9. `Px4Command` - 26 edges
10. `environment` - 26 edges

## Surprising Connections (you probably didn't know these)
- `cfg()` --uses--> `MissionConfig`  [INFERRED]
  tests/conftest.py → src/mission_service/mission_service/config.py
- `run_closed_loop()` --uses--> `MissionConfig`  [INFERRED]
  tests/support/harness.py → src/mission_service/mission_service/config.py
- `MockPx4` --uses--> `MissionConfig`  [INFERRED]
  tests/support/kinematic_mock.py → src/mission_service/mission_service/config.py
- `run_closed_loop()` --uses--> `ForwardSetpoint`  [INFERRED]
  tests/support/harness.py → src/mission_service/mission_service/model.py
- `take_over()` --uses--> `ForwardSetpoint`  [INFERRED]
  tests/unit/test_state_machine.py → src/mission_service/mission_service/model.py

## Import Cycles
- None detected.

## Communities (111 total, 30 thin omitted)

### Community 0 - "ghcr_retain.py"
Cohesion: 0.06
Nodes (36): Grader, main(), _closest_waypoint(), fit_circle(), grade(), loiter_checks(), _grade_rl_pipeline(), GradeResult (+28 more)

### Community 1 - "rl_land_spike.py"
Cohesion: 0.06
Nodes (31): absorb_referencing_versions(), child_digests(), GhcrClient, GhcrError, is_index(), main(), media_type(), next_page() (+23 more)

### Community 2 - "run_closed_loop"
Cohesion: 0.05
Nodes (41): apply_env_overrides(), _build(), _check(), _coerce(), config_from_dict(), ConfigError, FailsafeCfg, HandoverGateCfg (+33 more)

### Community 3 - "environment"
Cohesion: 0.06
Nodes (40): _emit(), _finite(), main(), _median(), merge_ulog_report(), not_executed_report(), _offboard_hold(), parse_args() (+32 more)

### Community 4 - "._ground_setup"
Cohesion: 0.06
Nodes (65): environment, environment, ALL_PROXY, ARTIFACTS_DIR, DISPLAY, E2E_LOITER_ALT_TOL_M, E2E_LOITER_RADIUS_TOL_M, E2E_MAX_OBS_DELAY_S (+57 more)

### Community 5 - "mission_service/config.py"
Cohesion: 0.06
Nodes (24): main(), state_at(), update(), _dataset(), _decorate_track(), load(), metrics(), render() (+16 more)

### Community 6 - "GymnasiumLandingEnv"
Cohesion: 0.11
Nodes (17): canonical_phase(), LandingEnv, create_gate_data(), create_test_data(), test_action_mapping(), test_altitude_correction(), test_invalid_action(), test_invalid_eas() (+9 more)

### Community 7 - "px4_params.py"
Cohesion: 0.14
Nodes (42): RlRequestIn, RlRequestType, cfg_warmup(), commands(), _ground_cmd(), ground_snap(), _near_touchdown(), _on_centreline() (+34 more)

### Community 8 - "LandingEnv"
Cohesion: 0.09
Nodes (7): bounds_deg(), bounds_rad(), pitch_penalty_terms(), GymnasiumTouchdownEnv, TouchdownBackend, TouchdownConfig, TouchdownEnv

### Community 9 - "FakeRlBrain"
Cohesion: 0.08
Nodes (18): accepts_pitch_limits(), clamp_fraction(), clamp_pitch_command(), default_rate_rad_s(), _ground(), _GroundBackend, _quiet(), _terms() (+10 more)

### Community 10 - "TouchdownEnv"
Cohesion: 0.09
Nodes (14): MissionConfig, ForwardSetpoint, MissionState, RequestGroundSetup, StatusInfo, build_observation(), Observation, snap_at() (+6 more)

### Community 11 - "logging_setup.py"
Cohesion: 0.09
Nodes (16): _ContextFilter, get_logger(), _GlobalLevelFilter, JsonFormatter, KvFormatter, make_run_id(), _ModuleToggleFilter, setup_logging() (+8 more)

### Community 12 - "test_state_machine.py"
Cohesion: 0.13
Nodes (20): CommandOut, FakeRlBrain, guidance(), ObsView, RequestOut, StatusView, wrap_pi(), FakeRlNode (+12 more)

### Community 13 - "e2e_runner.py"
Cohesion: 0.08
Nodes (5): PPOConfig, GymnasiumLandingEnv, LandingBackend, main(), test_gymnasium_adapter_contract()

### Community 15 - "grade"
Cohesion: 0.12
Nodes (25): RlInterfaceCfg, FwSetpoint, check_command(), reject(), _clamp(), _finite(), GateResult, GateState (+17 more)

### Community 16 - "pathlib"
Cohesion: 0.13
Nodes (5): log(), event(), RlCommandIn, main(), MissionNode

### Community 17 - "test_rl_agent_core.py"
Cohesion: 0.17
Nodes (15): VehicleSnapshot, apply_airspeed(), apply_attitude(), apply_global_position(), apply_home(), apply_land_detected(), apply_local_position(), apply_mission_result() (+7 more)

### Community 18 - "event"
Cohesion: 0.11
Nodes (15): compare_readback(), consistency_problems(), load_params_file(), ParamsFileError, ParamSpec, parse_params_text(), ReadbackResult, test_compare_readback() (+7 more)

### Community 19 - "rl_gate.py"
Cohesion: 0.10
Nodes (5): HealthBeacon, is_healthy(), test_docker_down_dry_run(), test_prune_keeps_newest(), test_health_beacon()

### Community 20 - "args"
Cohesion: 0.08
Nodes (24): with, build-args, cache-from, cache-to, compression-level, context, driver, file (+16 more)

### Community 21 - "mission_service/node.py"
Cohesion: 0.11
Nodes (8): check(), missing_readmes(), compose(), test_coverage_table_complete(), test_dockerfiles_multistage_and_non_root(), test_env_example_covers_compose_variables(), test_every_folder_has_a_readme(), test_qground_runtime_dir_is_not_a_project_folder()

### Community 22 - "test_repo_hygiene.py"
Cohesion: 0.11
Nodes (9): Attempt, compose(), current_ids(), ensure_env(), exited_services(), log_clock_bridge_health(), prepare_run_dir(), render_env() (+1 more)

### Community 23 - "with"
Cohesion: 0.10
Nodes (21): with, build-args, cache-from, compression-level, context, driver, file, if-no-files-found (+13 more)

### Community 24 - "geo.py"
Cohesion: 0.20
Nodes (12): approved_hashes(), load_policy(), sha256_file(), UnapprovedPolicyError, _copy(), _ppo_dir(), test_approved_ppo_still_refused_until_adapter_exists(), test_baseline_marked_trained_is_refused() (+4 more)

### Community 25 - "VehicleSnapshot"
Cohesion: 0.15
Nodes (9): LandingTargetCfg, local_ned_to_global(), runway_point_to_ned(), build_landing_pattern(), build_px4_land_mission(), _wp(), MissionItem, test_pattern_geometry() (+1 more)

### Community 26 - "with"
Cohesion: 0.10
Nodes (20): depends_on, px4_sitl, depends_on, entrypoint, depends_on, image, network_mode, profiles (+12 more)

### Community 27 - "test_rl_gate.py"
Cohesion: 0.18
Nodes (9): BaselinePolicy, wrap_pi(), obs(), policy(), test_established_leg_descends_on_glide_path(), test_final_inside_gate_and_go_around_when_not_established(), test_flare_is_latched_boxed_and_idles_throttle(), test_leg_from_loiter_heads_for_intercept_at_cruise() (+1 more)

### Community 28 - "os"
Cohesion: 0.19
Nodes (19): APP_GID, APP_UID, GZ_BAYLANDS, PX4_MSGS_TAG, PX4_TAG, QGC_VERSION, ROS_TAG, XRCE_AGENT_TAG (+11 more)

### Community 29 - "typing"
Cohesion: 0.25
Nodes (13): main(), run_attempt(), FakeCompose, ps(), test_actions_run_dir_is_world_writable(), test_clean_pass(), test_explicit_host_uid_is_not_replaced(), test_generated_env_and_compose_use_current_uid() (+5 more)

### Community 30 - "math"
Cohesion: 0.15
Nodes (4): CommandOut, RequestOut, Policy, PolicyAction

### Community 31 - "steps"
Cohesion: 0.11
Nodes (17): concurrency, cancel-in-progress, group, env, IMAGE_REGISTRY, PYTHON_VERSION, jobs, lint (+9 more)

### Community 32 - "limits"
Cohesion: 0.15
Nodes (6): build(), find_browser(), build(), find_browser(), prune(), test_prune_dry_run_deletes_nothing()

### Community 33 - "state_machine.py"
Cohesion: 0.11
Nodes (18): alt_max_m, alt_min_m, eas_max_mps, eas_min_mps, geofence_radius_m, height_rate_max_mps, height_rate_min_mps, lateral_accel_max_mps2 (+10 more)

### Community 34 - "e2e_mode"
Cohesion: 0.26
Nodes (17): steps, needs, steps, runs-on, steps, timeout-minutes, e2e, steps (+9 more)

### Community 35 - "jobs"
Cohesion: 0.12
Nodes (16): default, description, options, type, default, description, required, type (+8 more)

### Community 38 - "mission.yaml"
Cohesion: 0.13
Nodes (14): networks, simnet, services, driver, name, x-gui-env, DISPLAY, QT_X11_NO_MITSHM (+6 more)

### Community 39 - "rules"
Cohesion: 0.19
Nodes (5): _FakeConn, _FakeMav, _Home, test_read_home_decodes_deg_e7_and_mm(), test_read_home_times_out_when_px4_does_not_answer()

### Community 40 - "mission_service"
Cohesion: 0.18
Nodes (4): run(), test_failure_rl_dropout_safe_fallback(), test_nominal_smoke(), test_takeoff_to_loiter_with_param_readback()

### Community 41 - "fake_rl"
Cohesion: 0.15
Nodes (8): RLConfig, test_config(), _Backend, _gate_sample(), _sample(), test_gym_wrapper_uses_the_given_config(), test_partial_path_is_rejected(), test_path_end_terminal_reaches_the_path_and_still_fails_past_touchdown()

### Community 42 - "gz_gui_gpu"
Cohesion: 0.20
Nodes (3): LoadedPolicy, RlServiceNode, PolicyObservation

### Community 43 - "grader_node.py"
Cohesion: 0.15
Nodes (12): additional_dependencies, args, entry, files, id, language, name, pass_filenames (+4 more)

### Community 44 - "Grader"
Cohesion: 0.29
Nodes (5): down(), list_images(), remove_images(), _run(), main()

### Community 45 - "services"
Cohesion: 0.17
Nodes (12): mission_service, depends_on, command, depends_on, image, networks, profiles, user (+4 more)

### Community 46 - "px4_sitl"
Cohesion: 0.21
Nodes (12): env, continue-on-error, env, needs, runs-on, timeout-minutes, E2E_MAX_RETRIES, E2E_MODE (+4 more)

### Community 48 - "contents"
Cohesion: 0.23
Nodes (4): PolicyLoadError, default_policy_dir(), _log(), main()

### Community 49 - "e2e"
Cohesion: 0.17
Nodes (11): failsafe, final_action, max_rl_attempts, rl_lost_loiter_s, retries, command_attempts, command_retry_s, schema_version (+3 more)

### Community 50 - "spike"
Cohesion: 0.18
Nodes (5): angle_diff(), enu_to_ned(), ned_to_enu(), quaternion_to_euler(), wrap_pi()

### Community 51 - "speed_factor"
Cohesion: 0.17
Nodes (11): min-spaces-from-content, extends, ignore, max, rules, comments, document-start, line-length (+3 more)

### Community 52 - "landing_target"
Cohesion: 0.18
Nodes (11): condition, clock_bridge, command, depends_on, image, networks, profiles, restart (+3 more)

### Community 53 - "healthcheck"
Cohesion: 0.18
Nodes (11): resources, deploy, entrypoint, image, network_mode, profiles, restart, volumes (+3 more)

### Community 54 - "rl-land-spike.yml"
Cohesion: 0.29
Nodes (11): permissions, permissions, permissions, unit, actions, contents, packages, permissions (+3 more)

### Community 55 - "steps"
Cohesion: 0.20
Nodes (10): x-common-env, ARTIFACTS_DIR, FASTDDS_BUILTIN_TRANSPORTS, LOG_FORMAT, LOG_LEVEL, LOG_MODULES_OFF, RMW_IMPLEMENTATION, ROS_DOMAIN_ID (+2 more)

### Community 56 - "ci_rl_land_spike.sh"
Cohesion: 0.20
Nodes (10): IMAGE_TAG, SPIKE_SPEED_FACTOR, spike, actions, contents, packages, env, permissions (+2 more)

### Community 57 - "loiter"
Cohesion: 0.20
Nodes (10): speed_factor, on, pull_request, workflow_dispatch, paths, default, description, options (+2 more)

### Community 58 - "rl_interface"
Cohesion: 0.20
Nodes (10): landing_target, alt_amsl_m, approach_gate_distance_m, final_mode, glide_slope_deg, lat_deg, lon_deg, runway_heading_deg (+2 more)

### Community 59 - "timeouts"
Cohesion: 0.49
Nodes (5): RlClient, StatusView, test_client_handshake_and_inference_stream(), test_client_retakes_a_new_session_after_failsafe(), test_nonfinite_observation_sends_nothing()

### Community 60 - "e2e_grader"
Cohesion: 0.56
Nodes (9): healthcheck, interval, retries, start_period, test, timeout, healthcheck, healthcheck (+1 more)

### Community 61 - "fw_setpoint_msgs"
Cohesion: 0.22
Nodes (9): micro_xrce_agent, condition, depends_on, image, networks, profiles, restart, volumes (+1 more)

### Community 62 - "build"
Cohesion: 0.22
Nodes (8): concurrency, cancel-in-progress, group, env, IMAGE_REGISTRY, PYTHON_VERSION, jobs, name

### Community 63 - "px4_land"
Cohesion: 0.22
Nodes (9): DOCKER_BUILD_RECORD_UPLOAD, steps, continue-on-error, env, id, if, name, run (+1 more)

### Community 64 - "test_gz_worlds.py"
Cohesion: 0.58
Nodes (8): compose(), dump_clock_bridge(), finalize(), first_line(), gz_physics(), gz_rtf(), prepare_run(), ci_rl_land_spike.sh script

### Community 65 - "clock_bridge"
Cohesion: 0.22
Nodes (9): loiter, alt_agl_m, alt_tolerance_m, center_east_m, center_lat_deg, center_lon_deg, center_north_m, radius_m (+1 more)

### Community 66 - "qgc"
Cohesion: 0.22
Nodes (9): rl_interface, command_timeout_s, max_command_age_s, max_future_skew_s, min_command_rate_hz, observation_rate_hz, status_rate_hz, takeover_timeout_s (+1 more)

### Community 67 - "handover_gate"
Cohesion: 0.22
Nodes (9): timeouts, arm_s, disarm_s, landing_s, loiter_capture_s, offboard_switch_s, preflight_s, px4_link_s (+1 more)

### Community 68 - "simnet"
Cohesion: 0.22
Nodes (8): artifact, description, kind, name, schema_version, sha256, trained, version

### Community 69 - "px4_sitl/entrypoint.sh"
Cohesion: 0.25
Nodes (8): command, image, networks, profiles, restart, user, volumes, e2e_grader

### Community 70 - "gui_up.sh"
Cohesion: 0.25
Nodes (8): command, image, networks, profiles, restart, user, volumes, rl_service

### Community 71 - "test_e2e_sitl.py"
Cohesion: 0.25
Nodes (8): needs, runs-on, strategy, timeout-minutes, build, image, fail-fast, matrix

### Community 73 - "setuptools"
Cohesion: 0.25
Nodes (8): px4_land, enabled, loiter_hold_s, wp1_alt_agl_m, wp1_distance_m, wp2_alt_agl_m, wp2_distance_m, wp2_reach_m

### Community 74 - "preflight"
Cohesion: 0.39
Nodes (3): test_no_remote_uris(), test_world_name_matches_file_stem(), world_files()

### Community 75 - "compose.yaml"
Cohesion: 0.29
Nodes (7): command, image, network_mode, profiles, restart, user, clock_bridge

### Community 76 - "lint"
Cohesion: 0.29
Nodes (7): handover_gate, along_tolerance_m, course_tolerance_deg, cross_tolerance_m, height_tolerance_m, max_airspeed_mps, min_airspeed_mps

### Community 77 - "gz_gui.sh"
Cohesion: 0.33
Nodes (3): global_to_local_ned(), ned_to_runway(), RunwayCoordinates

### Community 80 - "._log_rl_summary"
Cohesion: 0.33
Nodes (6): command, image, networks, profiles, restart, micro_xrce_agent

### Community 81 - "healthcheck.sh"
Cohesion: 0.33
Nodes (5): networks, simnet, driver, internal, name

### Community 82 - "qgc/entrypoint.sh"
Cohesion: 0.60
Nodes (5): copy_logs(), log(), on_term(), PX4_PARAM_UXRCE_DDS_AG_IP, entrypoint.sh script

### Community 83 - "ros_apps/entrypoint.sh"
Cohesion: 0.33
Nodes (6): DOCKER_BUILD_RECORD_UPLOAD, GITHUB_ACTOR, GITHUB_TOKEN, KEEP_SHA, PACKAGE_OWNER, env

### Community 84 - "ci_build.sh"
Cohesion: 0.33
Nodes (5): HOST_GID, HOST_UID, LIBGL_ALWAYS_SOFTWARE, PX4_GZ_WORLD, gui_up.sh script

### Community 87 - "ci_rl_unit.sh"
Cohesion: 0.40
Nodes (5): preflight, max_eph_m, max_epv_m, require_mission_upload, require_param_readback

### Community 88 - "ci_unit.sh"
Cohesion: 0.50
Nodes (3): include, path, name

### Community 89 - "fake_rl/__init__.py"
Cohesion: 0.50
Nodes (4): rl-unit, permissions, runs-on, timeout-minutes

## Knowledge Gaps
- **9 isolated node(s):** `px4_fw_rl_landing_sim`, `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID`, `HOST_UID`, `LIBGL_ALWAYS_SOFTWARE` (+4 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 807 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **30 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `test_gym_step_maps_each_action_once()` connect `FakeRlBrain` to `fake_rl`, `run_closed_loop`, `e2e_runner.py`, `GymnasiumLandingEnv`?**
  _High betweenness centrality (0.017) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `MissionStateMachine` (e.g. with `MissionNode` and `MissionConfig`) actually correct?**
  _`MissionStateMachine` has 17 INFERRED edges - model-reasoned connections that need verification._
- **What connects `px4_fw_rl_landing_sim`, `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID` to the rest of the system?**
  _9 weakly-connected nodes found - possible missing edges._
- **Should `ghcr_retain.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06080246913580247 - nodes in this community are weakly interconnected._
- **Why does `run_closed_loop()` connect `mission_service/config.py` to `hooks`, `px4_params.py`, `TouchdownEnv`, `test_state_machine.py`, `MissionStateMachine`, `pathlib`?**
  _High betweenness centrality (0.016) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `VehicleSnapshot` (e.g. with `MissionNode` and `build_observation()`) actually correct?**
  _`VehicleSnapshot` has 17 INFERRED edges - model-reasoned connections that need verification._
- **Should `rl_land_spike.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05741626794258373 - nodes in this community are weakly interconnected._