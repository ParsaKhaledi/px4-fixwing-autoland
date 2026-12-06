# Graph Report - px4-fixwing-autoland  (2026-12-06)

## Corpus Check
- 181 files · ~185,138 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 42 file(s) not represented in the graph (top: (none) 9, .sdf 6, .params 5)

## Summary
- 2472 nodes · 5189 edges · 169 communities (141 shown, 28 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 405 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `13fa84ef`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- ghcr_retain.py
- rl_land_spike.py
- ._on_reset
- build_observation
- ._ground_setup
- render_ulog_demo.py
- LandingEnv
- px4_params.py
- TouchdownEnv
- test_rl_agent_core.py
- LogRecord
- math
- test_state_machine.py
- e2e_runner.py
- MissionStateMachine
- test_model_scale_autotune_runner.py
- MissionNode
- VehicleSnapshot
- test_sim_reset.py
- os
- args
- log
- e2e_runner.py
- with
- geo.py
- mission_service/node.py
- qgc
- typing
- os
- template.sh
- px4_params.py
- jobs
- test_sim_time.py
- state_machine.py
- e2e_mode
- ci.yml
- validate_scale
- typing
- services
- ._ground_setup
- service.py
- test_e2e_runner_unit.py
- rl_service/node.py
- grader_node.py
- sys
- pytest
- px4_sitl
- test_gz_worlds.py
- BaselineParams
- e2e
- run_closed_loop
- speed_factor
- landing_target
- healthcheck
- rl-land-spike.yml
- test_cleanup.py
- ci_rl_land_spike.sh
- loiter
- rl_interface
- MockPx4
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
- bake.py
- test_e2e_sitl.py
- sim_reset.py
- state_machine.py
- run_autotune_episode
- lint
- conftest.py
- PymavlinkAutotuneLink
- test_repo_hygiene.py
- test_rl_service.py
- healthcheck.sh
- qgc/entrypoint.sh
- px4_params.py
- ci_build.sh
- client.py
- subprocess
- ci_rl_unit.sh
- ci_unit.sh
- test_rl_gate.py
- support/__init__.py
- scale_sdf_text
- e2e/__init__.py
- .step
- rl_land_spike.py
- unit/__init__.py
- px4_fw_rl_landing_sim
- e2e/__init__.py
- tests/__init__.py
- demo
- e2e
- x-common-env
- AutotuneError
- px4_fw_rl_landing_sim
- time
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- mission_service/config.py
- e2e-scaled
- interface
- interface
- interface
- hitl-loop.template.sh
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- interface
- fw_autotune
- block-dangerous-git.sh
- autotune_runner.py
- fake_rl
- compare_autotune_gains
- qgc
- InferenceStats
- rl_service
- fw_setpoint_msgs
- Policy
- re
- micro_xrce_agent
- run_autotune.sh

## God Nodes (most connected - your core abstractions)
1. `VehicleSnapshot` - 55 edges
2. `MissionStateMachine` - 51 edges
3. `run_closed_loop()` - 40 edges
4. `LandingEnv` - 37 edges
5. `event()` - 37 edges
6. `MissionNode` - 31 edges
7. `with` - 31 edges
8. `to_loiter()` - 30 edges
9. `environment` - 26 edges
10. `grade()` - 26 edges

## Surprising Connections (you probably didn't know these)
- `_run()` --calls--> `RlCommandIn`  [INFERRED]
  tests/unit/test_rl_land_closed_loop.py → src/mission_service/mission_service/model.py
- `_run()` --calls--> `RlRequestIn`  [INFERRED]
  tests/unit/test_rl_land_closed_loop.py → src/mission_service/mission_service/model.py
- `_run()` --calls--> `build_observation()`  [INFERRED]
  tests/unit/test_rl_land_closed_loop.py → src/mission_service/mission_service/observation.py
- `_run()` --calls--> `MissionStateMachine`  [INFERRED]
  tests/unit/test_rl_land_closed_loop.py → src/mission_service/mission_service/state_machine.py
- `_run()` --calls--> `RlClient`  [INFERRED]
  tests/unit/test_rl_land_closed_loop.py → src/rl_service/rl_service/client.py

## Import Cycles
- None detected.

## Communities (169 total, 28 thin omitted)

### Community 0 - "ghcr_retain.py"
Cohesion: 0.05
Nodes (42): Grader, main(), _closest_waypoint(), fit_circle(), grade(), loiter_checks(), _grade_rl_pipeline(), grade_short_pair() (+34 more)

### Community 1 - "rl_land_spike.py"
Cohesion: 0.06
Nodes (31): absorb_referencing_versions(), child_digests(), GhcrClient, GhcrError, is_index(), main(), media_type(), next_page() (+23 more)

### Community 2 - "._on_reset"
Cohesion: 0.09
Nodes (6): home_jump_m(), within_horizontal_m(), call_sim_reset(), logged_metres_from_pad(), metres_from_pad(), pad_latlon()

### Community 3 - "build_observation"
Cohesion: 0.14
Nodes (9): MissionConfig, touchdown_latlon(), MissionState, build_observation(), Observation, snap_at(), test_invalid_position_gives_nan(), test_observation_runway_frame() (+1 more)

### Community 4 - "._ground_setup"
Cohesion: 0.06
Nodes (73): environment, environment, ALL_PROXY, ARTIFACTS_DIR, AUTOTUNE_ALT_M, AUTOTUNE_MAVLINK_URL, AUTOTUNE_MERGE_INTO, AUTOTUNE_OUT (+65 more)

### Community 5 - "render_ulog_demo.py"
Cohesion: 0.12
Nodes (10): main(), state_at(), update(), _dataset(), _decorate_track(), load(), metrics(), render() (+2 more)

### Community 6 - "LandingEnv"
Cohesion: 0.14
Nodes (5): LandingEnv, create_gate_data(), test_successful_gate(), test_successful_transition(), test_reference_path_uses_the_two_endpoints()

### Community 7 - "px4_params.py"
Cohesion: 0.10
Nodes (53): RlRequestIn, SetOffboardStream, forgive_peer_stall(), forgive_unscheduled_silence(), cfg_warmup(), commands(), _ground_cmd(), ground_snap() (+45 more)

### Community 8 - "TouchdownEnv"
Cohesion: 0.09
Nodes (9): accepts_pitch_limits(), bounds_deg(), bounds_rad(), clamp_fraction(), clamp_pitch_command(), default_rate_rad_s(), pitch_penalty_terms(), TouchdownEnv (+1 more)

### Community 9 - "test_rl_agent_core.py"
Cohesion: 0.09
Nodes (19): _Backend, _gate_sample(), _ground(), _GroundBackend, _quiet(), _sample(), _terms(), test_bounce_blocks_success() (+11 more)

### Community 10 - "LogRecord"
Cohesion: 0.09
Nodes (16): _ContextFilter, get_logger(), _GlobalLevelFilter, JsonFormatter, KvFormatter, make_run_id(), _ModuleToggleFilter, setup_logging() (+8 more)

### Community 11 - "math"
Cohesion: 0.13
Nodes (13): RLConfig, create_test_data(), test_action_mapping(), test_altitude_correction(), test_config(), test_invalid_action(), test_invalid_eas(), test_normal_termination() (+5 more)

### Community 12 - "test_state_machine.py"
Cohesion: 0.12
Nodes (20): CommandOut, FakeRlBrain, guidance(), ObsView, RequestOut, StatusView, wrap_pi(), FakeRlNode (+12 more)

### Community 13 - "e2e_runner.py"
Cohesion: 0.06
Nodes (7): LandingPPOAgent, PPOConfig, GymnasiumLandingEnv, LandingBackend, FakeBackend, main(), test_gymnasium_adapter_contract()

### Community 14 - "MissionStateMachine"
Cohesion: 0.15
Nodes (3): local_ned_to_global(), Px4Command, MissionStateMachine

### Community 15 - "test_model_scale_autotune_runner.py"
Cohesion: 0.13
Nodes (10): AutotuneProgress, DualSpeedBakeReport, FakeAutotuneLink, interpret_command_ack(), run_dual_speed_bake(), test_dual_speed_bake_keeps_one_x_on_divergence(), test_dual_speed_bake_prefers_four_x_when_close(), test_interpret_ack_maps_progress_and_terminal_results() (+2 more)

### Community 17 - "VehicleSnapshot"
Cohesion: 0.17
Nodes (13): VehicleSnapshot, apply_airspeed(), apply_attitude(), apply_global_position(), apply_home(), apply_land_detected(), apply_local_position(), apply_mission_result() (+5 more)

### Community 18 - "test_sim_reset.py"
Cohesion: 0.15
Nodes (14): _Clock, _install_gz(), _mod(), test_current_spawn_name_reads_the_file(), test_empty_model_is_rejected(), test_empty_model_list_is_not_treated_as_gone(), test_explicit_model_name_is_not_rewritten(), test_next_spawn_name_bumps_the_instance_suffix() (+6 more)

### Community 19 - "os"
Cohesion: 0.13
Nodes (4): current_ids(), run(), test_failure_rl_dropout_safe_fallback(), test_nominal_smoke()

### Community 20 - "args"
Cohesion: 0.08
Nodes (24): with, build-args, cache-from, cache-to, compression-level, context, driver, file (+16 more)

### Community 21 - "log"
Cohesion: 0.14
Nodes (5): log(), event(), MavlinkError, MavlinkLink, main()

### Community 22 - "e2e_runner.py"
Cohesion: 0.13
Nodes (8): Attempt, compose(), ensure_env(), exited_services(), log_clock_bridge_health(), prepare_run_dir(), render_env(), test_compose_adds_rl_profile_only_for_rl_land()

### Community 23 - "with"
Cohesion: 0.10
Nodes (21): with, build-args, cache-from, compression-level, context, driver, file, if-no-files-found (+13 more)

### Community 24 - "geo.py"
Cohesion: 0.20
Nodes (13): approved_hashes(), load_policy(), PolicyLoadError, sha256_file(), UnapprovedPolicyError, _copy(), _ppo_dir(), test_approved_ppo_still_refused_until_adapter_exists() (+5 more)

### Community 25 - "mission_service/node.py"
Cohesion: 0.06
Nodes (22): LandingTargetCfg, ShortCfg, angle_diff(), enu_to_ned(), ned_to_enu(), ned_to_runway(), quaternion_to_euler(), runway_point_to_ned() (+14 more)

### Community 26 - "qgc"
Cohesion: 0.15
Nodes (13): command, depends_on, image, network_mode, profiles, restart, user, px4_sitl (+5 more)

### Community 27 - "typing"
Cohesion: 0.14
Nodes (6): BaselinePolicy, wrap_pi(), CommandOut, RequestOut, PolicyAction, PolicyObservation

### Community 28 - "os"
Cohesion: 0.13
Nodes (22): APP_GID, APP_UID, GZ_BAYLANDS, MODEL_SCALE, PX4_MSGS_TAG, PX4_TAG, QGC_VERSION, ROS_TAG (+14 more)

### Community 29 - "template.sh"
Cohesion: 0.22
Nodes (18): ask(), ask_secret(), banner(), _clear(), _existing(), finish(), note(), open_url() (+10 more)

### Community 30 - "px4_params.py"
Cohesion: 0.22
Nodes (9): load_params_file(), parse_params_text(), test_compare_readback(), test_params_loiter_radius_matches_mission_yaml(), test_parse_errors(), test_parse_with_comments_and_readback_only(), test_rl_land_params_equal_default_except_disarm(), test_shipped_params_are_gps_only() (+1 more)

### Community 31 - "jobs"
Cohesion: 0.12
Nodes (17): jobs, lint, rl-unit, scale-bake, unit, permissions, runs-on, timeout-minutes (+9 more)

### Community 32 - "test_sim_time.py"
Cohesion: 0.17
Nodes (8): replayed_sim_tick(), compose(), test_catch_up_burst_from_the_13b3df0_e2e_rl_run_is_a_replay(), test_first_tick_and_a_backward_clock_are_not_replays(), test_shipped_params_turn_uxrce_time_sync_off(), test_steady_tick_at_1x_and_4x_is_not_a_replay(), test_truthy_values_turn_sim_time_on(), test_unset_or_false_keeps_the_wall_clock()

### Community 33 - "state_machine.py"
Cohesion: 0.11
Nodes (18): alt_max_m, alt_min_m, eas_max_mps, eas_min_mps, geofence_radius_m, height_rate_max_mps, height_rate_min_mps, lateral_accel_max_mps2 (+10 more)

### Community 34 - "e2e_mode"
Cohesion: 0.37
Nodes (16): steps, steps, steps, steps, DOCKER_BUILD_RECORD_UPLOAD, steps, steps, steps (+8 more)

### Community 35 - "ci.yml"
Cohesion: 0.05
Nodes (32): concurrency, cancel-in-progress, group, default, description, options, type, default (+24 more)

### Community 36 - "validate_scale"
Cohesion: 0.14
Nodes (15): factors_for(), ScaleError, ScaleFactors, validate_scale(), _annotate_mesh_scales(), _fmt(), _local(), _scale_element() (+7 more)

### Community 37 - "typing"
Cohesion: 0.12
Nodes (3): GymnasiumTouchdownEnv, TouchdownBackend, TouchdownConfig

### Community 38 - "services"
Cohesion: 0.12
Nodes (16): entrypoint, image, network_mode, profiles, restart, volumes, networks, simnet (+8 more)

### Community 39 - "._ground_setup"
Cohesion: 0.07
Nodes (17): decode_param_value(), _FakeConn, _FakeMav, _Home, _ListConn, _ListMav, _MavMsg, _Param (+9 more)

### Community 40 - "service.py"
Cohesion: 0.18
Nodes (11): merge_autotune_gains(), main(), parse_service_argv(), run_service(), ServiceConfig, write_gains_json(), test_merge_autotune_gains_appends_or_replaces(), test_cli_overrides_env_scale() (+3 more)

### Community 41 - "test_e2e_runner_unit.py"
Cohesion: 0.25
Nodes (13): main(), run_attempt(), FakeCompose, ps(), test_actions_run_dir_is_world_writable(), test_clean_pass(), test_explicit_host_uid_is_not_replaced(), test_generated_env_and_compose_use_current_uid() (+5 more)

### Community 42 - "rl_service/node.py"
Cohesion: 0.18
Nodes (6): LoadedPolicy, default_policy_dir(), _log(), main(), RlServiceNode, _write()

### Community 43 - "grader_node.py"
Cohesion: 0.14
Nodes (13): additional_dependencies, args, entry, exclude, files, id, language, name (+5 more)

### Community 44 - "sys"
Cohesion: 0.24
Nodes (4): build(), find_browser(), build(), find_browser()

### Community 45 - "pytest"
Cohesion: 0.22
Nodes (9): test_angle_diff_wraps_shortest_way(), test_home_jump_rejects_a_landing_site_fix(), test_one_degree_latitude_is_about_111_km(), test_projection_roundtrip_is_centimetre_accurate(), test_quaternion_gimbal_clamp_does_not_raise(), test_quaternion_to_euler_yaw_only(), test_runway_frame_landing_east(), test_runway_point_roundtrip() (+1 more)

### Community 46 - "px4_sitl"
Cohesion: 0.20
Nodes (15): env, continue-on-error, env, needs, runs-on, timeout-minutes, env, E2E_MAX_RETRIES (+7 more)

### Community 47 - "test_gz_worlds.py"
Cohesion: 0.31
Nodes (8): _box_size(), _model(), _pose_xyz(), test_demo_has_two_runways_on_the_plan_axes(), test_no_remote_uris(), test_pad_sits_on_the_short_touchdown(), test_world_name_matches_file_stem(), world_files()

### Community 49 - "e2e"
Cohesion: 0.12
Nodes (16): failsafe, final_action, max_rl_attempts, rl_lost_loiter_s, profile, retries, command_attempts, command_retry_s (+8 more)

### Community 50 - "run_closed_loop"
Cohesion: 0.13
Nodes (16): _counter(), run_closed_loop(), RunResult, touchdown_error_m(), cfg(), path(), test_attempts_exhausted_goes_straight_to_rtl(), test_no_rl_at_all() (+8 more)

### Community 51 - "speed_factor"
Cohesion: 0.17
Nodes (11): min-spaces-from-content, extends, ignore, max, rules, comments, document-start, line-length (+3 more)

### Community 52 - "landing_target"
Cohesion: 0.18
Nodes (11): condition, clock_bridge, command, depends_on, image, networks, profiles, restart (+3 more)

### Community 53 - "healthcheck"
Cohesion: 0.17
Nodes (12): resources, depends_on, deploy, entrypoint, image, network_mode, profiles, restart (+4 more)

### Community 54 - "rl-land-spike.yml"
Cohesion: 0.47
Nodes (9): permissions, permissions, permissions, permissions, actions, contents, packages, permissions (+1 more)

### Community 55 - "test_cleanup.py"
Cohesion: 0.18
Nodes (4): prune(), main(), test_prune_dry_run_deletes_nothing(), test_prune_keeps_newest()

### Community 56 - "ci_rl_land_spike.sh"
Cohesion: 0.20
Nodes (10): IMAGE_TAG, SPIKE_SPEED_FACTOR, spike, actions, contents, packages, env, permissions (+2 more)

### Community 57 - "loiter"
Cohesion: 0.20
Nodes (10): speed_factor, on, pull_request, workflow_dispatch, paths, default, description, options (+2 more)

### Community 58 - "rl_interface"
Cohesion: 0.20
Nodes (10): landing_target, alt_amsl_m, approach_gate_distance_m, final_mode, glide_slope_deg, lat_deg, lon_deg, runway_heading_deg (+2 more)

### Community 59 - "MockPx4"
Cohesion: 0.22
Nodes (4): MockPx4, RlLandMock, _run(), test_rl_land_closed_loop_holds_offboard_to_stop_and_disarms()

### Community 60 - "e2e_grader"
Cohesion: 0.56
Nodes (9): healthcheck, interval, retries, start_period, test, timeout, healthcheck, healthcheck (+1 more)

### Community 61 - "fw_setpoint_msgs"
Cohesion: 0.20
Nodes (10): micro_xrce_agent, condition, build, depends_on, image, networks, profiles, restart (+2 more)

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
Cohesion: 0.15
Nodes (13): mission_service, command, depends_on, image, networks, profiles, restart, user (+5 more)

### Community 70 - "bake.py"
Cohesion: 0.25
Nodes (7): main(), _model_config(), bake_pre_tune_params(), test_bake_at_one_uses_stock_envelope_literals(), test_bake_at_two_writes_sqrt_s_airspeed_and_tecs(), test_bake_keeps_loiter_and_gps_only_overrides(), _values()

### Community 71 - "test_e2e_sitl.py"
Cohesion: 0.25
Nodes (8): needs, runs-on, strategy, timeout-minutes, build, image, fail-fast, matrix

### Community 73 - "sim_reset.py"
Cohesion: 0.12
Nodes (18): current_spawn_name(), gazebo_model_name(), _handle(), _hold(), _log(), main(), _client(), _model_names() (+10 more)

### Community 74 - "state_machine.py"
Cohesion: 0.11
Nodes (14): RlInterfaceCfg, ForwardSetpoint, FwSetpoint, RequestGroundSetup, RlCommandIn, RlRequestType, StatusInfo, canonical_phase() (+6 more)

### Community 76 - "lint"
Cohesion: 0.29
Nodes (7): handover_gate, along_tolerance_m, course_tolerance_deg, cross_tolerance_m, height_tolerance_m, max_airspeed_mps, min_airspeed_mps

### Community 79 - "test_repo_hygiene.py"
Cohesion: 0.12
Nodes (5): missing_readmes(), compose(), test_copied_agent_skills_are_not_project_folders(), test_every_folder_has_a_readme(), test_qground_runtime_dir_is_not_a_project_folder()

### Community 80 - "test_rl_service.py"
Cohesion: 0.27
Nodes (7): obs(), policy(), test_established_leg_descends_on_glide_path(), test_final_inside_gate_and_go_around_when_not_established(), test_flare_is_latched_boxed_and_idles_throttle(), test_leg_from_loiter_heads_for_intercept_at_cruise(), test_rollout_on_mission_rollout_state()

### Community 81 - "healthcheck.sh"
Cohesion: 0.33
Nodes (5): networks, simnet, driver, internal, name

### Community 82 - "qgc/entrypoint.sh"
Cohesion: 0.36
Nodes (9): copy_logs(), log(), on_term(), patch_gzsim(), PATH, PX4_GZ_STANDALONE, PX4_PARAM_UXRCE_DDS_AG_IP, entrypoint.sh script (+1 more)

### Community 83 - "px4_params.py"
Cohesion: 0.17
Nodes (6): compare_readback(), consistency_problems(), ParamsFileError, ParamSpec, ReadbackResult, test_consistency_problems()

### Community 84 - "ci_build.sh"
Cohesion: 0.33
Nodes (5): HOST_GID, HOST_UID, LIBGL_ALWAYS_SOFTWARE, PX4_GZ_WORLD, gui_up.sh script

### Community 85 - "client.py"
Cohesion: 0.49
Nodes (5): RlClient, StatusView, test_client_handshake_and_inference_stream(), test_client_retakes_a_new_session_after_failsafe(), test_nonfinite_observation_sends_nothing()

### Community 86 - "subprocess"
Cohesion: 0.16
Nodes (9): down(), list_images(), remove_images(), _run(), test_takeoff_to_loiter_with_param_readback(), test_docker_down_dry_run(), test_second_origin_and_physics_calls_are_skipped(), test_spawn_name_override_is_one_assignment() (+1 more)

### Community 87 - "ci_rl_unit.sh"
Cohesion: 0.40
Nodes (5): preflight, max_eph_m, max_epv_m, require_mission_upload, require_param_readback

### Community 88 - "ci_unit.sh"
Cohesion: 0.50
Nodes (3): include, path, name

### Community 89 - "test_rl_gate.py"
Cohesion: 0.23
Nodes (17): cmd(), gate(), run(), test_altitude_floor_and_rl_full_bypass(), test_clamping(), test_eas_nan_means_px4_default(), test_height_rate_takes_precedence_and_is_clamped(), test_lateral_accel_only_is_enough() (+9 more)

### Community 91 - "scale_sdf_text"
Cohesion: 0.33
Nodes (6): scale_sdf_text(), test_motor_constant_scales_with_thrust_law_max_rot_unchanged(), test_scale_one_is_identity_for_numeric_fields(), test_scale_two_scales_mass_inertia_area_and_lengths(), test_stock_model_sdf_scales_without_error(), _text()

### Community 94 - "rl_land_spike.py"
Cohesion: 0.05
Nodes (41): _emit(), _finite(), main(), _median(), merge_ulog_report(), not_executed_report(), _offboard_hold(), parse_args() (+33 more)

### Community 99 - "demo"
Cohesion: 0.29
Nodes (7): demo, loiter_hold_s, wp1_alt_agl_m, wp1_distance_m, wp2_alt_agl_m, wp2_distance_m, wp2_reach_m

### Community 100 - "e2e"
Cohesion: 0.50
Nodes (4): needs, runs-on, timeout-minutes, e2e

### Community 101 - "x-common-env"
Cohesion: 0.20
Nodes (10): x-common-env, ARTIFACTS_DIR, FASTDDS_BUILTIN_TRANSPORTS, LOG_FORMAT, LOG_LEVEL, LOG_MODULES_OFF, RMW_IMPLEMENTATION, ROS_DOMAIN_ID (+2 more)

### Community 111 - "time"
Cohesion: 0.24
Nodes (3): HealthBeacon, is_healthy(), test_health_beacon()

### Community 112 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 113 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 114 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 115 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 116 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 117 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 118 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 119 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 120 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 121 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 122 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 123 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 124 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 125 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 126 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 127 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 128 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 129 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 130 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 131 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 132 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 133 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 134 - "interface"
Cohesion: 0.33
Nodes (5): interface, display_name, short_description, policy, allow_implicit_invocation

### Community 135 - "mission_service/config.py"
Cohesion: 0.07
Nodes (36): apply_env_overrides(), _apply_profile_alias(), _build(), _check(), _coerce(), config_from_dict(), ConfigError, DemoCfg (+28 more)

### Community 136 - "e2e-scaled"
Cohesion: 0.40
Nodes (5): continue-on-error, needs, runs-on, timeout-minutes, e2e-scaled

### Community 137 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 138 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 139 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 140 - "hitl-loop.template.sh"
Cohesion: 0.83
Nodes (3): capture(), hitl-loop.template.sh script, step()

### Community 141 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 142 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 143 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 144 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 145 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 146 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 147 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 148 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 149 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 150 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 151 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 152 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 153 - "interface"
Cohesion: 0.50
Nodes (3): interface, display_name, short_description

### Community 154 - "fw_autotune"
Cohesion: 0.22
Nodes (9): command, image, networks, profiles, restart, user, volumes, working_dir (+1 more)

### Community 157 - "autotune_runner.py"
Cohesion: 0.23
Nodes (5): AutotuneBakePlan, build_bake_plan(), main(), run_live_autotune(), test_bake_plan_lists_one_then_four_then_compare()

### Community 158 - "fake_rl"
Cohesion: 0.25
Nodes (8): build, command, image, networks, profiles, user, volumes, fake_rl

### Community 159 - "compare_autotune_gains"
Cohesion: 0.31
Nodes (5): compare_autotune_gains(), GainCompareResult, test_identical_gains_prefer_four_x(), test_large_delta_keeps_one_x_and_lists_diverged(), test_small_relative_delta_still_prefers_four_x()

### Community 160 - "qgc"
Cohesion: 0.25
Nodes (8): build, entrypoint, image, network_mode, profiles, restart, volumes, qgc

### Community 162 - "rl_service"
Cohesion: 0.25
Nodes (8): command, image, networks, profiles, restart, user, volumes, rl_service

### Community 165 - "re"
Cohesion: 0.29
Nodes (4): check(), test_coverage_table_complete(), test_dockerfiles_multistage_and_non_root(), test_env_example_covers_compose_variables()

### Community 166 - "micro_xrce_agent"
Cohesion: 0.29
Nodes (7): build, command, image, networks, profiles, restart, micro_xrce_agent

### Community 167 - "run_autotune.sh"
Cohesion: 0.60
Nodes (5): cleanup(), compose(), MODEL_SCALE, run_episode(), run_autotune.sh script

## Knowledge Gaps
- **13 isolated node(s):** `MODEL_SCALE`, `PX4_PARAM_UXRCE_DDS_AG_IP`, `PATH`, `PX4_GZ_STANDALONE`, `GZ_SIM_RESOURCE_PATH` (+8 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 1070 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **28 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `jobs` connect `jobs` to `ci.yml`, `e2e`, `test_e2e_sitl.py`, `e2e-scaled`, `px4_sitl`?**
  _High betweenness centrality (0.048) - this node is a cross-community bridge._
- **Are the 13 inferred relationships involving `VehicleSnapshot` (e.g. with `apply_airspeed()` and `apply_attitude()`) actually correct?**
  _`VehicleSnapshot` has 13 INFERRED edges - model-reasoned connections that need verification._
- **What connects `MODEL_SCALE`, `PX4_PARAM_UXRCE_DDS_AG_IP`, `PATH` to the rest of the system?**
  _13 weakly-connected nodes found - possible missing edges._
- **Should `ghcr_retain.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05353535353535353 - nodes in this community are weakly interconnected._
- **Why does `MissionStateMachine` connect `MissionStateMachine` to `._on_reset`, `build_observation`, `px4_params.py`, `._log_rl_summary`, `state_machine.py`, `MissionNode`, `VehicleSnapshot`, `run_closed_loop`, `MockPx4`, `.step`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `MissionStateMachine` (e.g. with `run_closed_loop()` and `RunResult`) actually correct?**
  _`MissionStateMachine` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Should `rl_land_spike.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05945945945945946 - nodes in this community are weakly interconnected._