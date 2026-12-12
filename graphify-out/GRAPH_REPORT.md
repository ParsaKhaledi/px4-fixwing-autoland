# Graph Report - px4-fixwing-autoland  (2026-12-12)

## Corpus Check
- 189 files · ~190,822 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 48 file(s) not represented in the graph (top: (none) 9, .sdf 8, .params 7)

## Summary
- 2570 nodes · 5432 edges · 177 communities (150 shown, 27 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 414 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `3203fb76`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- grader_node.py
- rl_land_spike.py
- bake.py
- geo.py
- ._ground_setup
- VehicleSnapshot
- LandingEnv
- px4_params.py
- TouchdownEnv
- test_rl_agent_core.py
- LogRecord
- agent.py
- test_state_machine.py
- e2e_runner.py
- MissionStateMachine
- test_model_scale_autotune_runner.py
- MissionNode
- typing
- test_sim_reset.py
- model.py
- args
- log
- compose
- with
- geo.py
- mission_service/node.py
- environment
- typing
- os
- template.sh
- event
- jobs
- BaselineParams
- state_machine.py
- e2e_mode
- ci.yml
- scale_sdf_text
- LandingPPOAgent
- services
- ._ground_setup
- service.py
- apply_model_scale_flight_env
- rl_service/node.py
- grader_node.py
- sys
- math
- px4_sitl
- test_gz_worlds.py
- test_e2e_runner_unit.py
- e2e
- run_closed_loop
- speed_factor
- landing_target
- healthcheck
- rl-land-spike.yml
- subprocess
- ci_rl_land_spike.sh
- loiter
- rl_interface
- ._on_reset
- e2e_grader
- test_sim_time.py
- build
- px4_land
- test_gz_worlds.py
- clock_bridge
- qgc
- handover_gate
- simnet
- e2e_grader
- validate_scale
- test_e2e_sitl.py
- sim_reset.py
- state_machine.py
- run_autotune_episode
- lint
- pathlib
- PymavlinkAutotuneLink
- test_repo_hygiene.py
- lint
- healthcheck.sh
- qgc/entrypoint.sh
- px4_sitl
- ci_build.sh
- client.py
- test_cleanup.py
- ci_rl_unit.sh
- ci_unit.sh
- test_rl_gate.py
- support/__init__.py
- reduce_samples
- e2e/__init__.py
- x-common-env
- rl_land_spike.py
- unit/__init__.py
- px4_fw_rl_landing_sim
- e2e/__init__.py
- tests/__init__.py
- demo
- e2e
- environment
- mission_service/config.py
- px4_fw_rl_landing_sim
- environment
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
- test_rl_land_spike.py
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
- micro_xrce_agent
- tw_check.py
- .step
- run_live
- run_autotune.sh
- sdf.py
- encode_param_set_value
- test_rl_land_closed_loop.py
- flyability_seed_gains
- FakeAutotuneLink
- ._state_preflight_checks
- vehicle_command_msg
- mission_service/node.py

## God Nodes (most connected - your core abstractions)
1. `VehicleSnapshot` - 55 edges
2. `MissionStateMachine` - 51 edges
3. `run_closed_loop()` - 40 edges
4. `LandingEnv` - 37 edges
5. `event()` - 37 edges
6. `MissionNode` - 31 edges
7. `with` - 31 edges
8. `to_loiter()` - 30 edges
9. `grade()` - 27 edges
10. `environment` - 26 edges

## Surprising Connections (you probably didn't know these)
- `test_run_autotune_episode_raises_on_fail_ack()` --uses--> `AutotuneError`  [INFERRED]
  tests/unit/test_model_scale_autotune_runner.py → scripts/model_scale/autotune_runner.py
- `test_run_autotune_episode_rejects_done_without_seen_progress()` --uses--> `AutotuneError`  [INFERRED]
  tests/unit/test_model_scale_autotune_runner.py → scripts/model_scale/autotune_runner.py
- `test_gym_wrapper_uses_the_given_config()` --uses--> `RLConfig`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/config.py
- `test_path_end_terminal_reaches_the_path_and_still_fails_past_touchdown()` --uses--> `RLConfig`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/config.py
- `run_closed_loop()` --uses--> `FakeRlBrain`  [INFERRED]
  tests/support/harness.py → src/fake_rl/fake_rl/brain.py

## Import Cycles
- None detected.

## Communities (177 total, 27 thin omitted)

### Community 0 - "grader_node.py"
Cohesion: 0.06
Nodes (42): Grader, main(), _closest_waypoint(), fit_circle(), grade(), loiter_checks(), _grade_rl_pipeline(), grade_short_pair() (+34 more)

### Community 1 - "rl_land_spike.py"
Cohesion: 0.06
Nodes (31): absorb_referencing_versions(), child_digests(), GhcrClient, GhcrError, is_index(), main(), media_type(), next_page() (+23 more)

### Community 2 - "bake.py"
Cohesion: 0.36
Nodes (5): bake_pre_tune_params(), test_bake_at_one_uses_stock_envelope_literals(), test_bake_at_two_writes_sqrt_s_airspeed_and_tecs(), test_bake_keeps_loiter_and_gps_only_overrides(), _values()

### Community 3 - "geo.py"
Cohesion: 0.09
Nodes (10): angle_diff(), enu_to_ned(), global_to_local_ned(), home_jump_m(), ned_to_enu(), ned_to_runway(), quaternion_to_euler(), RunwayCoordinates (+2 more)

### Community 4 - "._ground_setup"
Cohesion: 0.16
Nodes (28): environment, ARTIFACTS_DIR, AUTOTUNE_ALT_M, AUTOTUNE_MAVLINK_URL, AUTOTUNE_MERGE_INTO, AUTOTUNE_OUT, AUTOTUNE_TIMEOUT_S, FAKE_RL_DROPOUT_AFTER_S (+20 more)

### Community 5 - "VehicleSnapshot"
Cohesion: 0.14
Nodes (16): FwSetpoint, VehicleSnapshot, apply_airspeed(), apply_attitude(), apply_global_position(), apply_home(), apply_land_detected(), apply_local_position() (+8 more)

### Community 6 - "LandingEnv"
Cohesion: 0.11
Nodes (18): LandingEnv, create_gate_data(), create_test_data(), test_action_mapping(), test_altitude_correction(), test_invalid_action(), test_invalid_eas(), test_normal_termination() (+10 more)

### Community 7 - "px4_params.py"
Cohesion: 0.11
Nodes (49): RlRequestIn, SetOffboardStream, cfg_warmup(), commands(), _ground_cmd(), ground_snap(), _near_touchdown(), _on_centreline() (+41 more)

### Community 8 - "TouchdownEnv"
Cohesion: 0.10
Nodes (5): GymnasiumTouchdownEnv, TouchdownBackend, TouchdownConfig, TouchdownEnv, test_touchdown_action_endpoints()

### Community 9 - "test_rl_agent_core.py"
Cohesion: 0.10
Nodes (15): _Backend, _gate_sample(), _ground(), _GroundBackend, _quiet(), _terms(), test_bounce_blocks_success(), test_each_touchdown_reward_term() (+7 more)

### Community 10 - "LogRecord"
Cohesion: 0.08
Nodes (8): _ContextFilter, _GlobalLevelFilter, JsonFormatter, KvFormatter, make_run_id(), _ModuleToggleFilter, decode_param_value(), test_decode_param_value_bytewise_int_and_float()

### Community 11 - "agent.py"
Cohesion: 0.16
Nodes (3): PPOConfig, RLConfig, test_config()

### Community 12 - "test_state_machine.py"
Cohesion: 0.16
Nodes (18): CommandOut, FakeRlBrain, guidance(), ObsView, RequestOut, StatusView, wrap_pi(), obs() (+10 more)

### Community 13 - "e2e_runner.py"
Cohesion: 0.08
Nodes (7): GymnasiumLandingEnv, LandingBackend, FakeBackend, main(), test_gymnasium_adapter_contract(), test_gym_step_maps_each_action_once(), _counted()

### Community 15 - "test_model_scale_autotune_runner.py"
Cohesion: 0.16
Nodes (10): encode_hold_reposition_params(), encode_px4_set_mode_params(), run_dual_speed_bake(), scaled_autotune_flight_targets(), _progress_to_done(), test_dual_speed_bake_keeps_one_x_on_divergence(), test_dual_speed_bake_prefers_four_x_when_close(), test_encode_hold_reposition_matches_mission_service() (+2 more)

### Community 17 - "typing"
Cohesion: 0.13
Nodes (5): CommandOut, RequestOut, Policy, PolicyAction, PolicyObservation

### Community 18 - "test_sim_reset.py"
Cohesion: 0.15
Nodes (14): _Clock, _install_gz(), _mod(), test_current_spawn_name_reads_the_file(), test_empty_model_is_rejected(), test_empty_model_list_is_not_treated_as_gone(), test_explicit_model_name_is_not_rewritten(), test_next_spawn_name_bumps_the_instance_suffix() (+6 more)

### Community 19 - "model.py"
Cohesion: 0.14
Nodes (8): MissionConfig, MissionState, build_observation(), Observation, snap_at(), test_invalid_position_gives_nan(), test_observation_runway_frame(), test_unknown_touchdown_alt_gives_nan()

### Community 20 - "args"
Cohesion: 0.08
Nodes (24): with, build-args, cache-from, cache-to, compression-level, context, driver, file (+16 more)

### Community 21 - "log"
Cohesion: 0.16
Nodes (3): log(), MavlinkError, MavlinkLink

### Community 22 - "compose"
Cohesion: 0.25
Nodes (4): compose(), exited_services(), log_clock_bridge_health(), test_compose_adds_rl_profile_only_for_rl_land()

### Community 23 - "with"
Cohesion: 0.10
Nodes (21): with, build-args, cache-from, compression-level, context, driver, file, if-no-files-found (+13 more)

### Community 24 - "geo.py"
Cohesion: 0.20
Nodes (13): approved_hashes(), load_policy(), PolicyLoadError, sha256_file(), UnapprovedPolicyError, _copy(), _ppo_dir(), test_approved_ppo_still_refused_until_adapter_exists() (+5 more)

### Community 25 - "mission_service/node.py"
Cohesion: 0.12
Nodes (14): LandingTargetCfg, ShortCfg, local_ned_to_global(), runway_point_to_ned(), build_landing_pattern(), build_px4_land_mission(), _wp(), build_short_mission() (+6 more)

### Community 26 - "environment"
Cohesion: 0.11
Nodes (21): GZ_VERBOSE, HEADLESS, HEALTH_FILE, LOG_LEVEL_RL_GATE, LOG_LEVEL_STATE_MACHINE, MISSION_CFG__LANDING_TARGET__FINAL_MODE, MISSION_CFG__PROFILE, MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MAX_MPS (+13 more)

### Community 27 - "typing"
Cohesion: 0.18
Nodes (9): BaselinePolicy, wrap_pi(), obs(), policy(), test_established_leg_descends_on_glide_path(), test_final_inside_gate_and_go_around_when_not_established(), test_flare_is_latched_boxed_and_idles_throttle(), test_leg_from_loiter_heads_for_intercept_at_cruise() (+1 more)

### Community 28 - "os"
Cohesion: 0.13
Nodes (22): APP_GID, APP_UID, GZ_BAYLANDS, MODEL_SCALE, PX4_MSGS_TAG, PX4_TAG, QGC_VERSION, ROS_TAG (+14 more)

### Community 29 - "template.sh"
Cohesion: 0.22
Nodes (18): ask(), ask_secret(), banner(), _clear(), _existing(), finish(), note(), open_url() (+10 more)

### Community 30 - "event"
Cohesion: 0.23
Nodes (11): event(), get_logger(), setup_logging(), lines(), test_bad_level_falls_back_and_generated_run_id(), test_json_lines_carry_context(), test_kv_format(), test_module_toggle_and_level() (+3 more)

### Community 31 - "jobs"
Cohesion: 0.15
Nodes (13): jobs, rl-unit, scale-bake, unit, permissions, runs-on, timeout-minutes, continue-on-error (+5 more)

### Community 33 - "state_machine.py"
Cohesion: 0.11
Nodes (18): alt_max_m, alt_min_m, eas_max_mps, eas_min_mps, geofence_radius_m, height_rate_max_mps, height_rate_min_mps, lateral_accel_max_mps2 (+10 more)

### Community 34 - "e2e_mode"
Cohesion: 0.40
Nodes (15): steps, steps, steps, steps, DOCKER_BUILD_RECORD_UPLOAD, steps, steps, continue-on-error (+7 more)

### Community 35 - "ci.yml"
Cohesion: 0.05
Nodes (32): concurrency, cancel-in-progress, group, default, description, options, type, default (+24 more)

### Community 36 - "scale_sdf_text"
Cohesion: 0.33
Nodes (6): scale_sdf_text(), test_motor_constant_scales_with_thrust_law_max_rot_unchanged(), test_scale_one_is_identity_for_numeric_fields(), test_scale_two_scales_mass_inertia_area_and_lengths(), test_stock_model_sdf_scales_without_error(), _text()

### Community 38 - "services"
Cohesion: 0.12
Nodes (16): command, image, network_mode, profiles, restart, user, networks, simnet (+8 more)

### Community 39 - "._ground_setup"
Cohesion: 0.08
Nodes (15): _FakeConn, _FakeMav, _Home, _ListConn, _ListMav, _MavMsg, _Param, test_read_home_decodes_deg_e7_and_mm() (+7 more)

### Community 40 - "service.py"
Cohesion: 0.14
Nodes (13): main(), run_live_autotune(), merge_autotune_gains(), main(), parse_service_argv(), run_service(), ServiceConfig, write_gains_json() (+5 more)

### Community 41 - "apply_model_scale_flight_env"
Cohesion: 0.10
Nodes (16): apply_model_scale_flight_env(), _as_f32(), Attempt, ensure_env(), _env_float_geq(), _env_float_leq(), _model_scale_from_env(), prepare_run_dir() (+8 more)

### Community 42 - "rl_service/node.py"
Cohesion: 0.23
Nodes (5): default_policy_dir(), _log(), main(), RlServiceNode, _write()

### Community 43 - "grader_node.py"
Cohesion: 0.14
Nodes (13): additional_dependencies, args, entry, exclude, files, id, language, name (+5 more)

### Community 44 - "sys"
Cohesion: 0.16
Nodes (7): build(), find_browser(), build(), find_browser(), run(), test_failure_rl_dropout_safe_fallback(), test_nominal_smoke()

### Community 45 - "math"
Cohesion: 0.14
Nodes (12): test_angle_diff_wraps_shortest_way(), test_home_jump_rejects_a_landing_site_fix(), test_one_degree_latitude_is_about_111_km(), test_projection_roundtrip_is_centimetre_accurate(), test_quaternion_gimbal_clamp_does_not_raise(), test_quaternion_to_euler_yaw_only(), test_runway_frame_landing_east(), test_runway_point_roundtrip() (+4 more)

### Community 46 - "px4_sitl"
Cohesion: 0.20
Nodes (15): env, continue-on-error, env, needs, runs-on, timeout-minutes, env, E2E_MAX_RETRIES (+7 more)

### Community 47 - "test_gz_worlds.py"
Cohesion: 0.31
Nodes (8): _box_size(), _model(), _pose_xyz(), test_demo_has_two_runways_on_the_plan_axes(), test_no_remote_uris(), test_pad_sits_on_the_short_touchdown(), test_world_name_matches_file_stem(), world_files()

### Community 48 - "test_e2e_runner_unit.py"
Cohesion: 0.25
Nodes (13): main(), run_attempt(), FakeCompose, ps(), test_actions_run_dir_is_world_writable(), test_clean_pass(), test_explicit_host_uid_is_not_replaced(), test_generated_env_and_compose_use_current_uid() (+5 more)

### Community 49 - "e2e"
Cohesion: 0.12
Nodes (16): failsafe, final_action, max_rl_attempts, rl_lost_loiter_s, profile, retries, command_attempts, command_retry_s (+8 more)

### Community 50 - "run_closed_loop"
Cohesion: 0.05
Nodes (28): main(), state_at(), update(), _dataset(), _decorate_track(), load(), metrics(), render() (+20 more)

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
Cohesion: 0.47
Nodes (9): permissions, permissions, permissions, permissions, actions, contents, packages, permissions (+1 more)

### Community 55 - "subprocess"
Cohesion: 0.16
Nodes (9): down(), list_images(), remove_images(), _run(), test_takeoff_to_loiter_with_param_readback(), test_docker_down_dry_run(), test_second_origin_and_physics_calls_are_skipped(), test_spawn_name_override_is_one_assignment() (+1 more)

### Community 56 - "ci_rl_land_spike.sh"
Cohesion: 0.20
Nodes (10): IMAGE_TAG, SPIKE_SPEED_FACTOR, spike, actions, contents, packages, env, permissions (+2 more)

### Community 57 - "loiter"
Cohesion: 0.20
Nodes (10): speed_factor, on, pull_request, workflow_dispatch, paths, default, description, options (+2 more)

### Community 58 - "rl_interface"
Cohesion: 0.20
Nodes (10): landing_target, alt_amsl_m, approach_gate_distance_m, final_mode, glide_slope_deg, lat_deg, lon_deg, runway_heading_deg (+2 more)

### Community 59 - "._on_reset"
Cohesion: 0.11
Nodes (4): call_sim_reset(), logged_metres_from_pad(), metres_from_pad(), pad_latlon()

### Community 60 - "e2e_grader"
Cohesion: 0.56
Nodes (9): healthcheck, interval, retries, start_period, test, timeout, healthcheck, healthcheck (+1 more)

### Community 61 - "test_sim_time.py"
Cohesion: 0.12
Nodes (11): __init__(), replayed_sim_tick(), sim_time_overrides(), use_sim_time_enabled(), compose(), test_catch_up_burst_from_the_13b3df0_e2e_rl_run_is_a_replay(), test_first_tick_and_a_backward_clock_are_not_replays(), test_shipped_params_turn_uxrce_time_sync_off() (+3 more)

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

### Community 69 - "e2e_grader"
Cohesion: 0.25
Nodes (8): command, image, networks, profiles, restart, user, volumes, e2e_grader

### Community 70 - "validate_scale"
Cohesion: 0.15
Nodes (13): main(), _model_config(), baked_params_relpath(), factors_for(), scale_tag(), ScaleError, validate_scale(), test_default_scale_is_one() (+5 more)

### Community 71 - "test_e2e_sitl.py"
Cohesion: 0.25
Nodes (8): needs, runs-on, strategy, timeout-minutes, build, image, fail-fast, matrix

### Community 73 - "sim_reset.py"
Cohesion: 0.12
Nodes (18): current_spawn_name(), gazebo_model_name(), _handle(), _hold(), _log(), main(), _client(), _model_names() (+10 more)

### Community 74 - "state_machine.py"
Cohesion: 0.08
Nodes (20): RlInterfaceCfg, RlCommandIn, accepts_pitch_limits(), bounds_deg(), bounds_rad(), canonical_phase(), clamp_fraction(), clamp_pitch_command() (+12 more)

### Community 76 - "lint"
Cohesion: 0.29
Nodes (7): handover_gate, along_tolerance_m, course_tolerance_deg, cross_tolerance_m, height_tolerance_m, max_airspeed_mps, min_airspeed_mps

### Community 77 - "pathlib"
Cohesion: 0.24
Nodes (3): HealthBeacon, is_healthy(), test_health_beacon()

### Community 78 - "PymavlinkAutotuneLink"
Cohesion: 0.12
Nodes (4): AutotuneError, decode_px4_custom_mode(), PymavlinkAutotuneLink, test_decode_px4_custom_mode_auto_loiter()

### Community 79 - "test_repo_hygiene.py"
Cohesion: 0.05
Nodes (25): check(), missing_readmes(), compare_readback(), consistency_problems(), load_params_file(), ParamsFileError, ParamSpec, parse_params_text() (+17 more)

### Community 80 - "lint"
Cohesion: 0.40
Nodes (5): lint, permissions, runs-on, steps, timeout-minutes

### Community 81 - "healthcheck.sh"
Cohesion: 0.33
Nodes (5): networks, simnet, driver, internal, name

### Community 82 - "qgc/entrypoint.sh"
Cohesion: 0.36
Nodes (9): copy_logs(), log(), on_term(), patch_gzsim(), PATH, PX4_GZ_STANDALONE, PX4_PARAM_UXRCE_DDS_AG_IP, entrypoint.sh script (+1 more)

### Community 83 - "px4_sitl"
Cohesion: 0.20
Nodes (10): micro_xrce_agent, condition, build, depends_on, image, networks, profiles, restart (+2 more)

### Community 84 - "ci_build.sh"
Cohesion: 0.33
Nodes (5): HOST_GID, HOST_UID, LIBGL_ALWAYS_SOFTWARE, PX4_GZ_WORLD, gui_up.sh script

### Community 85 - "client.py"
Cohesion: 0.33
Nodes (6): RlClient, StatusView, LoadedPolicy, test_client_handshake_and_inference_stream(), test_client_retakes_a_new_session_after_failsafe(), test_nonfinite_observation_sends_nothing()

### Community 86 - "test_cleanup.py"
Cohesion: 0.11
Nodes (5): prune(), main(), current_ids(), test_prune_dry_run_deletes_nothing(), test_prune_keeps_newest()

### Community 87 - "ci_rl_unit.sh"
Cohesion: 0.40
Nodes (5): preflight, max_eph_m, max_epv_m, require_mission_upload, require_param_readback

### Community 88 - "ci_unit.sh"
Cohesion: 0.50
Nodes (3): include, path, name

### Community 89 - "test_rl_gate.py"
Cohesion: 0.23
Nodes (17): cmd(), gate(), run(), test_altitude_floor_and_rl_full_bypass(), test_clamping(), test_eas_nan_means_px4_default(), test_height_rate_takes_precedence_and_is_clamped(), test_lateral_accel_only_is_enough() (+9 more)

### Community 91 - "reduce_samples"
Cohesion: 0.15
Nodes (12): _finite(), _median(), _offboard_hold(), reduce_samples(), report_from_samples(), sim_clock_summary(), _speed(), test_offboard_hold_requires_nav_state_through_touchdown() (+4 more)

### Community 93 - "x-common-env"
Cohesion: 0.20
Nodes (10): x-common-env, ARTIFACTS_DIR, FASTDDS_BUILTIN_TRANSPORTS, LOG_FORMAT, LOG_LEVEL, LOG_MODULES_OFF, RMW_IMPLEMENTATION, ROS_DOMAIN_ID (+2 more)

### Community 94 - "rl_land_spike.py"
Cohesion: 0.14
Nodes (12): _emit(), main(), merge_ulog_report(), not_executed_report(), parse_args(), render_markdown(), ros_imports_ok(), scan_ulog() (+4 more)

### Community 99 - "demo"
Cohesion: 0.29
Nodes (7): demo, loiter_hold_s, wp1_alt_agl_m, wp1_distance_m, wp2_alt_agl_m, wp2_distance_m, wp2_reach_m

### Community 100 - "e2e"
Cohesion: 0.50
Nodes (4): needs, runs-on, timeout-minutes, e2e

### Community 101 - "environment"
Cohesion: 0.22
Nodes (9): environment, E2E_LOITER_ALT_TOL_M, E2E_LOITER_RADIUS_TOL_M, E2E_MAX_OBS_DELAY_S, E2E_MODE, E2E_TIMEOUT_S, E2E_TOUCHDOWN_ALONG_M, E2E_TOUCHDOWN_CROSS_M (+1 more)

### Community 102 - "mission_service/config.py"
Cohesion: 0.06
Nodes (38): apply_env_overrides(), _apply_profile_alias(), _build(), _check(), _coerce(), config_from_dict(), ConfigError, DemoCfg (+30 more)

### Community 111 - "environment"
Cohesion: 0.10
Nodes (25): ALL_PROXY, DISPLAY, GZ_GUI_RENDER_ENGINE, GZ_PARTITION, HOME, http_proxy, https_proxy, LANG (+17 more)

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

### Community 135 - "test_rl_land_spike.py"
Cohesion: 0.18
Nodes (10): pitch_dt_s(), pitch_rad_from_quaternion(), publish_period_s(), _attitude(), speed_factor_schedule(), test_pitch_of_identity_and_pure_pitch(), test_publish_period_stays_inside_the_offboard_timeout(), test_sim_time_period_ignores_the_speed_factor() (+2 more)

### Community 136 - "e2e-scaled"
Cohesion: 0.33
Nodes (6): continue-on-error, if, needs, runs-on, timeout-minutes, e2e-scaled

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
Cohesion: 0.13
Nodes (15): depends_on, px4_sitl, command, depends_on, image, network_mode, profiles, restart (+7 more)

### Community 157 - "autotune_runner.py"
Cohesion: 0.31
Nodes (4): AutotuneBakePlan, build_bake_plan(), DualSpeedBakeReport, test_bake_plan_lists_one_then_four_then_compare()

### Community 158 - "fake_rl"
Cohesion: 0.17
Nodes (12): mission_service, depends_on, command, depends_on, image, networks, profiles, user (+4 more)

### Community 159 - "compare_autotune_gains"
Cohesion: 0.31
Nodes (5): compare_autotune_gains(), GainCompareResult, test_identical_gains_prefer_four_x(), test_large_delta_keeps_one_x_and_lists_diverged(), test_small_relative_delta_still_prefers_four_x()

### Community 160 - "qgc"
Cohesion: 0.25
Nodes (8): build, entrypoint, image, network_mode, profiles, restart, volumes, qgc

### Community 162 - "rl_service"
Cohesion: 0.25
Nodes (8): command, image, networks, profiles, restart, user, volumes, rl_service

### Community 163 - "micro_xrce_agent"
Cohesion: 0.29
Nodes (7): build, command, image, networks, profiles, restart, micro_xrce_agent

### Community 164 - "tw_check.py"
Cohesion: 0.22
Nodes (8): assert_tw_ok(), check_tw_preserved(), _first_text(), TwCheckError, TwCheckResult, test_tw_at_s_max(), test_tw_fails_when_motor_left_stock(), test_tw_ok_when_mass_and_motor_both_scale_s3()

### Community 165 - ".step"
Cohesion: 0.18
Nodes (3): ForwardSetpoint, RlRequestType, _Takeover

### Community 166 - "run_live"
Cohesion: 0.20
Nodes (5): run_live(), _stamp(), _tick(), ulog_contains_groundtruth(), test_ulog_name_search()

### Community 167 - "run_autotune.sh"
Cohesion: 0.60
Nodes (5): cleanup(), compose(), MODEL_SCALE, run_episode(), run_autotune.sh script

### Community 168 - "sdf.py"
Cohesion: 0.33
Nodes (7): ScaleFactors, _annotate_mesh_scales(), _fmt(), _local(), _scale_element(), _scale_vector(), _strip_annotations()

### Community 169 - "encode_param_set_value"
Cohesion: 0.22
Nodes (4): encode_param_set_value(), prepare_autotune_params(), test_encode_param_set_int_uses_bytewise_float(), test_prepare_autotune_params_eases_sysid_targets()

### Community 171 - "flyability_seed_gains"
Cohesion: 0.38
Nodes (3): flyability_seed_gains(), flyability_seed_multiplier(), test_flyability_seed_scales_rate_p_gains_for_large_s()

### Community 172 - "FakeAutotuneLink"
Cohesion: 0.10
Nodes (11): AutotuneProgress, FakeAutotuneLink, interpret_command_ack(), select_autotune_ack(), test_interpret_ack_accepted_without_full_progress_is_not_done(), test_interpret_ack_maps_progress_and_terminal_results(), test_run_autotune_episode_disarms_at_wait_for_disarm_95(), test_run_autotune_episode_raises_on_fail_ack() (+3 more)

### Community 176 - "mission_service/node.py"
Cohesion: 0.13
Nodes (3): FakeRlNode, main(), main()

## Knowledge Gaps
- **13 isolated node(s):** `px4_fw_rl_landing_sim`, `MODEL_SCALE`, `PX4_SIM_SPEED_FACTOR`, `MODEL_SCALE`, `PATH` (+8 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 1110 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **27 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `jobs` connect `jobs` to `ci.yml`, `e2e`, `test_e2e_sitl.py`, `e2e-scaled`, `px4_sitl`, `lint`?**
  _High betweenness centrality (0.062) - this node is a cross-community bridge._
- **Are the 13 inferred relationships involving `VehicleSnapshot` (e.g. with `apply_airspeed()` and `apply_attitude()`) actually correct?**
  _`VehicleSnapshot` has 13 INFERRED edges - model-reasoned connections that need verification._
- **What connects `px4_fw_rl_landing_sim`, `MODEL_SCALE`, `PX4_SIM_SPEED_FACTOR` to the rest of the system?**
  _13 weakly-connected nodes found - possible missing edges._
- **Should `grader_node.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05948295584534431 - nodes in this community are weakly interconnected._
- **Why does `with` connect `args` to `lint`, `e2e_mode`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `MissionStateMachine` (e.g. with `run_closed_loop()` and `RunResult`) actually correct?**
  _`MissionStateMachine` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Should `rl_land_spike.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05945945945945946 - nodes in this community are weakly interconnected._