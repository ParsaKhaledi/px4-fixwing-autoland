# Graph Report - px4-fixwing-autoland  (2026-12-04)

## Corpus Check
- 163 files · ~176,471 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 34 file(s) not represented in the graph (top: (none) 9, .msg 5, .xml 4)

## Summary
- 2265 nodes · 4723 edges · 165 communities (140 shown, 25 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 392 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `9cc3b1d7`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- ghcr_retain.py
- rl_land_spike.py
- mission_service/config.py
- numpy
- ._ground_setup
- render_ulog_demo.py
- GymnasiumLandingEnv
- px4_params.py
- LandingEnv
- test_touchdown_gym_maps_once_and_takes_config
- LogRecord
- event
- test_state_machine.py
- e2e_runner.py
- MissionStateMachine
- math
- MissionNode
- test_config.py
- test_sim_reset.py
- GymnasiumTouchdownEnv
- args
- log
- e2e_runner.py
- with
- geo.py
- mission_service/node.py
- qgc
- PolicyObservation
- os
- template.sh
- test_e2e_runner_unit.py
- jobs
- sim_time_overrides
- state_machine.py
- e2e_mode
- ci.yml
- test_rl_land_spike.py
- math
- mission.yaml
- ._ground_setup
- test_rl_agent_core.py
- rl_gate.py
- rl_service/node.py
- grader_node.py
- sys
- services
- px4_sitl
- x-common-env
- agent.py
- e2e
- run_closed_loop
- speed_factor
- landing_target
- healthcheck
- rl-land-spike.yml
- steps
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
- gui_up.sh
- test_e2e_sitl.py
- sim_reset.py
- pitch_limits.py
- compose.yaml
- lint
- subprocess
- FakeBackend
- test_repo_hygiene.py
- ._log_rl_summary
- healthcheck.sh
- qgc/entrypoint.sh
- env
- ci_build.sh
- client.py
- os
- ci_rl_unit.sh
- ci_unit.sh
- math
- support/__init__.py
- rl_land_spike.py
- e2e/__init__.py
- run_live
- main
- unit/__init__.py
- px4_fw_rl_landing_sim
- e2e/__init__.py
- tests/__init__.py
- demo
- e2e
- test_gz_worlds.py
- Any
- px4_fw_rl_landing_sim
- pathlib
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
- Any
- test_rl_service.py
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
- _FakeConn
- block-dangerous-git.sh
- conftest.py
- .map_action
- test_gz_wrapper.py
- BaselineParams
- InferenceStats
- test_e2e_sitl.py
- Policy
- render_markdown

## God Nodes (most connected - your core abstractions)
1. `VehicleSnapshot` - 55 edges
2. `MissionStateMachine` - 52 edges
3. `run_closed_loop()` - 40 edges
4. `LandingEnv` - 37 edges
5. `event()` - 37 edges
6. `MissionNode` - 31 edges
7. `with` - 30 edges
8. `to_loiter()` - 29 edges
9. `grade()` - 26 edges
10. `environment` - 26 edges

## Surprising Connections (you probably didn't know these)
- `run_closed_loop()` --uses--> `MissionStateMachine`  [INFERRED]
  tests/support/harness.py → src/mission_service/mission_service/state_machine.py
- `RunResult` --uses--> `MissionStateMachine`  [INFERRED]
  tests/support/harness.py → src/mission_service/mission_service/state_machine.py
- `sm_factory()` --uses--> `MissionStateMachine`  [INFERRED]
  tests/unit/test_state_machine.py → src/mission_service/mission_service/state_machine.py
- `ground_snap()` --calls--> `VehicleSnapshot`  [INFERRED]
  tests/unit/test_state_machine.py → src/mission_service/mission_service/model.py
- `test_idle_to_arm_requests_ground_setup_and_sends_takeoff_then_arm()` --calls--> `short_point()`  [INFERRED]
  tests/unit/test_state_machine.py → src/mission_service/mission_service/landing_pattern.py

## Import Cycles
- None detected.

## Communities (165 total, 25 thin omitted)

### Community 0 - "ghcr_retain.py"
Cohesion: 0.06
Nodes (37): Grader, main(), _closest_waypoint(), fit_circle(), grade(), loiter_checks(), _grade_rl_pipeline(), grade_short_pair() (+29 more)

### Community 1 - "rl_land_spike.py"
Cohesion: 0.06
Nodes (31): absorb_referencing_versions(), child_digests(), GhcrClient, GhcrError, is_index(), main(), media_type(), next_page() (+23 more)

### Community 2 - "mission_service/config.py"
Cohesion: 0.14
Nodes (12): _check(), DemoCfg, FailsafeCfg, HandoverGateCfg, LoiterCfg, _num(), PreflightCfg, RetriesCfg (+4 more)

### Community 3 - "numpy"
Cohesion: 0.23
Nodes (12): create_gate_data(), create_test_data(), test_action_mapping(), test_altitude_correction(), test_invalid_action(), test_invalid_eas(), test_normal_termination(), test_observation() (+4 more)

### Community 4 - "._ground_setup"
Cohesion: 0.06
Nodes (65): environment, environment, ALL_PROXY, ARTIFACTS_DIR, DISPLAY, E2E_LOITER_ALT_TOL_M, E2E_LOITER_RADIUS_TOL_M, E2E_MAX_OBS_DELAY_S (+57 more)

### Community 5 - "render_ulog_demo.py"
Cohesion: 0.12
Nodes (10): main(), state_at(), update(), _dataset(), _decorate_track(), load(), metrics(), render() (+2 more)

### Community 6 - "GymnasiumLandingEnv"
Cohesion: 0.15
Nodes (3): LandingEnv, test_partial_path_is_rejected(), test_reference_path_uses_the_two_endpoints()

### Community 7 - "px4_params.py"
Cohesion: 0.08
Nodes (53): ForwardSetpoint, RequestGroundSetup, RlCommandIn, RlRequestIn, RlRequestType, SetOffboardStream, StatusInfo, call_sim_reset() (+45 more)

### Community 9 - "test_touchdown_gym_maps_once_and_takes_config"
Cohesion: 0.15
Nodes (8): _ground(), _GroundBackend, _quiet(), test_bounce_blocks_success(), _counted(), test_touchdown_gym_maps_once_and_takes_config(), test_touchdown_observation_is_the_listed_features(), once()

### Community 10 - "LogRecord"
Cohesion: 0.10
Nodes (6): _ContextFilter, _GlobalLevelFilter, JsonFormatter, KvFormatter, make_run_id(), _ModuleToggleFilter

### Community 11 - "event"
Cohesion: 0.23
Nodes (11): event(), get_logger(), setup_logging(), lines(), test_bad_level_falls_back_and_generated_run_id(), test_json_lines_carry_context(), test_kv_format(), test_module_toggle_and_level() (+3 more)

### Community 12 - "test_state_machine.py"
Cohesion: 0.13
Nodes (20): CommandOut, FakeRlBrain, guidance(), ObsView, RequestOut, StatusView, wrap_pi(), FakeRlNode (+12 more)

### Community 13 - "e2e_runner.py"
Cohesion: 0.16
Nodes (3): GymnasiumLandingEnv, LandingBackend, test_gym_step_maps_each_action_once()

### Community 14 - "MissionStateMachine"
Cohesion: 0.06
Nodes (21): global_to_local_ned(), Px4Command, VehicleSnapshot, apply_airspeed(), apply_attitude(), apply_global_position(), apply_home(), apply_land_detected() (+13 more)

### Community 15 - "math"
Cohesion: 0.23
Nodes (17): cmd(), gate(), run(), test_altitude_floor_and_rl_full_bypass(), test_clamping(), test_eas_nan_means_px4_default(), test_height_rate_takes_precedence_and_is_clamped(), test_lateral_accel_only_is_enough() (+9 more)

### Community 16 - "MissionNode"
Cohesion: 0.08
Nodes (6): home_jump_m(), within_horizontal_m(), logged_metres_from_pad(), metres_from_pad(), MissionNode, pad_latlon()

### Community 17 - "test_config.py"
Cohesion: 0.16
Nodes (11): config_from_dict(), _section(), raw(), test_absolute_loiter_center_accepted(), test_all_errors_reported_at_once(), test_demo_and_rl_profiles_parse(), test_enabled_alias_selects_demo_when_profile_unset(), test_env_override_types() (+3 more)

### Community 18 - "test_sim_reset.py"
Cohesion: 0.15
Nodes (14): _Clock, _install_gz(), _mod(), test_current_spawn_name_reads_the_file(), test_empty_model_is_rejected(), test_empty_model_list_is_not_treated_as_gone(), test_explicit_model_name_is_not_rewritten(), test_next_spawn_name_bumps_the_instance_suffix() (+6 more)

### Community 20 - "args"
Cohesion: 0.08
Nodes (24): with, build-args, cache-from, cache-to, compression-level, context, driver, file (+16 more)

### Community 21 - "log"
Cohesion: 0.15
Nodes (5): log(), MavlinkError, MavlinkLink, main(), test_read_home_times_out_when_px4_does_not_answer()

### Community 22 - "e2e_runner.py"
Cohesion: 0.16
Nodes (9): Attempt, compose(), ensure_env(), exited_services(), log_clock_bridge_health(), prepare_run_dir(), render_env(), run_attempt() (+1 more)

### Community 23 - "with"
Cohesion: 0.10
Nodes (21): with, build-args, cache-from, compression-level, context, driver, file, if-no-files-found (+13 more)

### Community 24 - "geo.py"
Cohesion: 0.20
Nodes (13): approved_hashes(), load_policy(), PolicyLoadError, sha256_file(), UnapprovedPolicyError, _copy(), _ppo_dir(), test_approved_ppo_still_refused_until_adapter_exists() (+5 more)

### Community 25 - "mission_service/node.py"
Cohesion: 0.10
Nodes (15): LandingTargetCfg, MissionConfig, ShortCfg, local_ned_to_global(), runway_point_to_ned(), build_landing_pattern(), build_px4_land_mission(), _wp() (+7 more)

### Community 26 - "qgc"
Cohesion: 0.10
Nodes (20): depends_on, px4_sitl, depends_on, entrypoint, depends_on, image, network_mode, profiles (+12 more)

### Community 27 - "PolicyObservation"
Cohesion: 0.16
Nodes (4): BaselinePolicy, wrap_pi(), PolicyAction, PolicyObservation

### Community 28 - "os"
Cohesion: 0.19
Nodes (19): APP_GID, APP_UID, GZ_BAYLANDS, PX4_MSGS_TAG, PX4_TAG, QGC_VERSION, ROS_TAG, XRCE_AGENT_TAG (+11 more)

### Community 29 - "template.sh"
Cohesion: 0.22
Nodes (18): ask(), ask_secret(), banner(), _clear(), _existing(), finish(), note(), open_url() (+10 more)

### Community 30 - "test_e2e_runner_unit.py"
Cohesion: 0.25
Nodes (12): main(), FakeCompose, ps(), test_actions_run_dir_is_world_writable(), test_clean_pass(), test_explicit_host_uid_is_not_replaced(), test_generated_env_and_compose_use_current_uid(), test_main_retries_are_bounded() (+4 more)

### Community 31 - "jobs"
Cohesion: 0.17
Nodes (12): jobs, lint, rl-unit, unit, permissions, runs-on, timeout-minutes, permissions (+4 more)

### Community 32 - "sim_time_overrides"
Cohesion: 0.17
Nodes (7): __init__(), sim_time_overrides(), use_sim_time_enabled(), compose(), test_shipped_params_turn_uxrce_time_sync_off(), test_truthy_values_turn_sim_time_on(), test_unset_or_false_keeps_the_wall_clock()

### Community 33 - "state_machine.py"
Cohesion: 0.11
Nodes (18): alt_max_m, alt_min_m, eas_max_mps, eas_min_mps, geofence_radius_m, height_rate_max_mps, height_rate_min_mps, lateral_accel_max_mps2 (+10 more)

### Community 34 - "e2e_mode"
Cohesion: 0.42
Nodes (12): steps, steps, steps, steps, steps, continue-on-error, id, if (+4 more)

### Community 35 - "ci.yml"
Cohesion: 0.06
Nodes (29): concurrency, cancel-in-progress, group, default, description, options, type, default (+21 more)

### Community 36 - "test_rl_land_spike.py"
Cohesion: 0.20
Nodes (9): pitch_dt_s(), publish_period_s(), speed_factor_schedule(), ulog_contains_groundtruth(), test_publish_period_stays_inside_the_offboard_timeout(), test_sim_time_period_ignores_the_speed_factor(), test_speed_factor_schedule_flies_4x_only_unless_one_is_requested(), test_ulog_name_search() (+1 more)

### Community 37 - "math"
Cohesion: 0.09
Nodes (14): angle_diff(), enu_to_ned(), ned_to_enu(), ned_to_runway(), quaternion_to_euler(), RunwayCoordinates, wrap_pi(), MissionState (+6 more)

### Community 38 - "mission.yaml"
Cohesion: 0.13
Nodes (14): networks, simnet, services, driver, name, x-gui-env, DISPLAY, QT_X11_NO_MITSHM (+6 more)

### Community 39 - "._ground_setup"
Cohesion: 0.09
Nodes (12): decode_param_value(), _ListConn, _ListMav, _MavMsg, _Param, test_decode_param_value_bytewise_int_and_float(), test_read_params_uses_one_list_request(), test_upload_fails_when_px4_keeps_the_landing_item() (+4 more)

### Community 40 - "test_rl_agent_core.py"
Cohesion: 0.22
Nodes (7): _Backend, _gate_sample(), _sample(), test_explicit_path_can_command_below_the_old_altitude_floor(), test_gym_wrapper_uses_the_given_config(), test_origin_line_is_unchanged_without_path_fields(), test_path_end_terminal_reaches_the_path_and_still_fails_past_touchdown()

### Community 41 - "rl_gate.py"
Cohesion: 0.18
Nodes (9): RlInterfaceCfg, FwSetpoint, canonical_phase(), check_command(), reject(), _clamp(), _finite(), GateResult (+1 more)

### Community 42 - "rl_service/node.py"
Cohesion: 0.17
Nodes (5): LoadedPolicy, default_policy_dir(), _log(), main(), RlServiceNode

### Community 43 - "grader_node.py"
Cohesion: 0.14
Nodes (13): additional_dependencies, args, entry, exclude, files, id, language, name (+5 more)

### Community 44 - "sys"
Cohesion: 0.16
Nodes (5): build(), find_browser(), build(), find_browser(), test_takeoff_to_loiter_with_param_readback()

### Community 45 - "services"
Cohesion: 0.17
Nodes (12): mission_service, depends_on, command, depends_on, image, networks, profiles, user (+4 more)

### Community 46 - "px4_sitl"
Cohesion: 0.21
Nodes (12): env, continue-on-error, env, needs, runs-on, timeout-minutes, E2E_MAX_RETRIES, E2E_MODE (+4 more)

### Community 48 - "agent.py"
Cohesion: 0.11
Nodes (3): PPOConfig, RLConfig, test_config()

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
Cohesion: 0.18
Nodes (11): resources, deploy, entrypoint, image, network_mode, profiles, restart, volumes (+3 more)

### Community 54 - "rl-land-spike.yml"
Cohesion: 0.46
Nodes (8): permissions, permissions, permissions, actions, contents, packages, permissions, permissions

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

### Community 59 - "MockPx4"
Cohesion: 0.23
Nodes (3): MockPx4, RlLandMock, test_rl_land_closed_loop_holds_offboard_to_stop_and_disarms()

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

### Community 73 - "sim_reset.py"
Cohesion: 0.12
Nodes (18): current_spawn_name(), gazebo_model_name(), _handle(), _hold(), _log(), main(), _client(), _model_names() (+10 more)

### Community 74 - "pitch_limits.py"
Cohesion: 0.14
Nodes (8): accepts_pitch_limits(), bounds_deg(), bounds_rad(), clamp_fraction(), clamp_pitch_command(), default_rate_rad_s(), pitch_penalty_terms(), test_pitch_rate_limit_matches_the_gate_and_the_acceptance_check()

### Community 75 - "compose.yaml"
Cohesion: 0.29
Nodes (7): command, image, network_mode, profiles, restart, user, clock_bridge

### Community 76 - "lint"
Cohesion: 0.29
Nodes (7): handover_gate, along_tolerance_m, course_tolerance_deg, cross_tolerance_m, height_tolerance_m, max_airspeed_mps, min_airspeed_mps

### Community 77 - "subprocess"
Cohesion: 0.26
Nodes (6): down(), list_images(), remove_images(), _run(), main(), test_docker_down_dry_run()

### Community 78 - "FakeBackend"
Cohesion: 0.19
Nodes (3): FakeBackend, main(), test_gymnasium_adapter_contract()

### Community 79 - "test_repo_hygiene.py"
Cohesion: 0.05
Nodes (24): check(), missing_readmes(), compare_readback(), consistency_problems(), load_params_file(), ParamsFileError, ParamSpec, parse_params_text() (+16 more)

### Community 80 - "._log_rl_summary"
Cohesion: 0.33
Nodes (6): command, image, networks, profiles, restart, micro_xrce_agent

### Community 81 - "healthcheck.sh"
Cohesion: 0.33
Nodes (5): networks, simnet, driver, internal, name

### Community 82 - "qgc/entrypoint.sh"
Cohesion: 0.36
Nodes (9): copy_logs(), log(), on_term(), patch_gzsim(), PATH, PX4_GZ_STANDALONE, PX4_PARAM_UXRCE_DDS_AG_IP, entrypoint.sh script (+1 more)

### Community 83 - "env"
Cohesion: 0.17
Nodes (12): DOCKER_BUILD_RECORD_UPLOAD, GITHUB_ACTOR, GITHUB_TOKEN, KEEP_SHA, PACKAGE_OWNER, retain, if, needs (+4 more)

### Community 84 - "ci_build.sh"
Cohesion: 0.33
Nodes (5): HOST_GID, HOST_UID, LIBGL_ALWAYS_SOFTWARE, PX4_GZ_WORLD, gui_up.sh script

### Community 85 - "client.py"
Cohesion: 0.35
Nodes (7): CommandOut, RequestOut, RlClient, StatusView, test_client_handshake_and_inference_stream(), test_client_retakes_a_new_session_after_failsafe(), test_nonfinite_observation_sends_nothing()

### Community 86 - "os"
Cohesion: 0.13
Nodes (4): prune(), current_ids(), test_prune_dry_run_deletes_nothing(), test_prune_keeps_newest()

### Community 87 - "ci_rl_unit.sh"
Cohesion: 0.40
Nodes (5): preflight, max_eph_m, max_epv_m, require_mission_upload, require_param_readback

### Community 88 - "ci_unit.sh"
Cohesion: 0.50
Nodes (3): include, path, name

### Community 89 - "math"
Cohesion: 0.11
Nodes (20): forgive_unscheduled_silence(), test_angle_diff_wraps_shortest_way(), test_home_jump_rejects_a_landing_site_fix(), test_one_degree_latitude_is_about_111_km(), test_projection_roundtrip_is_centimetre_accurate(), test_quaternion_gimbal_clamp_does_not_raise(), test_quaternion_to_euler_yaw_only(), test_runway_frame_landing_east() (+12 more)

### Community 91 - "rl_land_spike.py"
Cohesion: 0.12
Nodes (14): _finite(), _median(), _offboard_hold(), reduce_samples(), report_from_samples(), ros_imports_ok(), sim_clock_summary(), _speed() (+6 more)

### Community 93 - "run_live"
Cohesion: 0.18
Nodes (6): pitch_rad_from_quaternion(), run_live(), _attitude(), _stamp(), _tick(), test_pitch_of_identity_and_pure_pitch()

### Community 94 - "main"
Cohesion: 0.24
Nodes (7): _emit(), main(), merge_ulog_report(), parse_args(), scan_ulog(), test_main_exits_2_when_ros_is_missing(), test_main_scans_a_ulog_without_claiming_a_flight()

### Community 99 - "demo"
Cohesion: 0.29
Nodes (7): demo, loiter_hold_s, wp1_alt_agl_m, wp1_distance_m, wp2_alt_agl_m, wp2_distance_m, wp2_reach_m

### Community 100 - "e2e"
Cohesion: 0.50
Nodes (4): needs, runs-on, timeout-minutes, e2e

### Community 101 - "test_gz_worlds.py"
Cohesion: 0.31
Nodes (8): _box_size(), _model(), _pose_xyz(), test_demo_has_two_runways_on_the_plan_axes(), test_no_remote_uris(), test_pad_sits_on_the_short_touchdown(), test_world_name_matches_file_stem(), world_files()

### Community 102 - "Any"
Cohesion: 0.22
Nodes (8): apply_env_overrides(), ConfigError, load_config(), test_env_override_bad_bool(), test_env_override_null(), test_env_override_unknown_key_fails(), test_missing_file_and_bad_yaml(), test_profile_and_alias_must_agree()

### Community 111 - "pathlib"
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

### Community 135 - "Any"
Cohesion: 0.24
Nodes (5): _apply_profile_alias(), _build(), _coerce(), _env_lookup(), _raise()

### Community 136 - "test_rl_service.py"
Cohesion: 0.31
Nodes (5): obs(), policy(), test_final_inside_gate_and_go_around_when_not_established(), test_flare_is_latched_boxed_and_idles_throttle(), test_rollout_on_mission_rollout_state()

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

### Community 154 - "_FakeConn"
Cohesion: 0.28
Nodes (4): _FakeConn, _FakeMav, _Home, test_read_home_decodes_deg_e7_and_mm()

### Community 159 - "test_gz_wrapper.py"
Cohesion: 0.36
Nodes (3): test_second_origin_and_physics_calls_are_skipped(), test_spawn_name_override_is_one_assignment(), _wrapper()

### Community 162 - "test_e2e_sitl.py"
Cohesion: 0.47
Nodes (3): run(), test_failure_rl_dropout_safe_fallback(), test_nominal_smoke()

### Community 164 - "render_markdown"
Cohesion: 0.40
Nodes (3): not_executed_report(), render_markdown(), test_not_executed_report_has_no_measurements()

## Knowledge Gaps
- **11 isolated node(s):** `px4_fw_rl_landing_sim`, `PX4_SIM_SPEED_FACTOR`, `PATH`, `PX4_GZ_STANDALONE`, `PX4_PARAM_UXRCE_DDS_AG_IP` (+6 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 993 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **25 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `jobs` connect `jobs` to `ci.yml`, `e2e`, `test_e2e_sitl.py`, `px4_sitl`, `env`?**
  _High betweenness centrality (0.035) - this node is a cross-community bridge._
- **Are the 13 inferred relationships involving `VehicleSnapshot` (e.g. with `apply_airspeed()` and `apply_attitude()`) actually correct?**
  _`VehicleSnapshot` has 13 INFERRED edges - model-reasoned connections that need verification._
- **What connects `px4_fw_rl_landing_sim`, `PX4_SIM_SPEED_FACTOR`, `PATH` to the rest of the system?**
  _11 weakly-connected nodes found - possible missing edges._
- **Should `ghcr_retain.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05942571785268414 - nodes in this community are weakly interconnected._
- **Why does `MissionStateMachine` connect `MissionStateMachine` to `MissionNode`, `run_closed_loop`, `px4_params.py`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `MissionStateMachine` (e.g. with `MissionNode` and `run_closed_loop()`) actually correct?**
  _`MissionStateMachine` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `rl_land_spike.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05707450444292549 - nodes in this community are weakly interconnected._