# Graph Report - px4-fixwing-autoland  (2026-12-04)

## Corpus Check
- 117 files · ~121,565 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 34 file(s) not represented in the graph (top: (none) 9, .msg 5, .xml 4)

## Summary
- 1930 nodes · 4302 edges · 113 communities (88 shown, 25 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 389 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `480f398d`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- ghcr_retain.py
- rl_land_spike.py
- mission_service/config.py
- environment
- ._ground_setup
- render_ulog_demo.py
- GymnasiumLandingEnv
- px4_params.py
- LandingEnv
- FakeRlBrain
- geo.py
- logging_setup.py
- test_state_machine.py
- e2e_runner.py
- VehicleSnapshot
- math
- MissionNode
- test_config.py
- px4_params.py
- pathlib
- args
- mission_service/node.py
- test_repo_hygiene.py
- with
- geo.py
- mission_service/node.py
- with
- test_rl_gate.py
- os
- typing
- math
- jobs
- limits
- state_machine.py
- e2e_mode
- ci.yml
- gz_gui
- mission_service/node.py
- mission.yaml
- rules
- os
- state_machine.py
- gz_gui_gpu
- grader_node.py
- Grader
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
- setup_logging
- compose.yaml
- lint
- dataclasses
- ci_e2e.sh
- run.sh
- ._log_rl_summary
- healthcheck.sh
- qgc/entrypoint.sh
- env
- ci_build.sh
- ._on_reset
- ci_lint.sh
- ci_rl_unit.sh
- ci_unit.sh
- pytest
- support/__init__.py
- pathlib
- e2e/__init__.py
- Policy
- test_sim_time.py
- unit/__init__.py
- px4_fw_rl_landing_sim
- e2e/__init__.py
- tests/__init__.py
- demo
- e2e
- test_gz_worlds.py
- test_px4_params.py
- px4_fw_rl_landing_sim
- check_readmes.py
- consistency_problems

## God Nodes (most connected - your core abstractions)
1. `VehicleSnapshot` - 55 edges
2. `MissionStateMachine` - 53 edges
3. `run_closed_loop()` - 40 edges
4. `LandingEnv` - 37 edges
5. `event()` - 35 edges
6. `with` - 30 edges
7. `to_loiter()` - 28 edges
8. `environment` - 26 edges
9. `grade()` - 25 edges
10. `load_policy()` - 25 edges

## Surprising Connections (you probably didn't know these)
- `run_closed_loop()` --uses--> `MissionState`  [INFERRED]
  tests/support/harness.py → src/mission_service/mission_service/model.py
- `RunResult` --uses--> `MissionState`  [INFERRED]
  tests/support/harness.py → src/mission_service/mission_service/model.py
- `run_closed_loop()` --uses--> `FakeRlBrain`  [INFERRED]
  tests/support/harness.py → src/fake_rl/fake_rl/brain.py
- `RunResult` --uses--> `FakeRlBrain`  [INFERRED]
  tests/support/harness.py → src/fake_rl/fake_rl/brain.py
- `test_nothing_before_status()` --uses--> `FakeRlBrain`  [INFERRED]
  tests/unit/test_fake_rl_brain.py → src/fake_rl/fake_rl/brain.py

## Import Cycles
- None detected.

## Communities (113 total, 25 thin omitted)

### Community 0 - "ghcr_retain.py"
Cohesion: 0.06
Nodes (37): Grader, main(), _closest_waypoint(), fit_circle(), grade(), loiter_checks(), _grade_rl_pipeline(), grade_short_pair() (+29 more)

### Community 1 - "rl_land_spike.py"
Cohesion: 0.06
Nodes (31): absorb_referencing_versions(), child_digests(), GhcrClient, GhcrError, is_index(), main(), media_type(), next_page() (+23 more)

### Community 2 - "mission_service/config.py"
Cohesion: 0.10
Nodes (18): _apply_profile_alias(), _build(), _check(), _coerce(), DemoCfg, _env_lookup(), FailsafeCfg, HandoverGateCfg (+10 more)

### Community 3 - "environment"
Cohesion: 0.05
Nodes (41): _emit(), _finite(), main(), _median(), merge_ulog_report(), not_executed_report(), _offboard_hold(), parse_args() (+33 more)

### Community 4 - "._ground_setup"
Cohesion: 0.06
Nodes (65): environment, environment, ALL_PROXY, ARTIFACTS_DIR, DISPLAY, E2E_LOITER_ALT_TOL_M, E2E_LOITER_RADIUS_TOL_M, E2E_MAX_OBS_DELAY_S (+57 more)

### Community 5 - "render_ulog_demo.py"
Cohesion: 0.12
Nodes (10): main(), state_at(), update(), _dataset(), _decorate_track(), load(), metrics(), render() (+2 more)

### Community 6 - "GymnasiumLandingEnv"
Cohesion: 0.11
Nodes (14): LandingEnv, create_gate_data(), create_test_data(), test_action_mapping(), test_altitude_correction(), test_invalid_action(), test_invalid_eas(), test_normal_termination() (+6 more)

### Community 7 - "px4_params.py"
Cohesion: 0.12
Nodes (46): RlRequestIn, SetOffboardStream, cfg_warmup(), commands(), _ground_cmd(), ground_snap(), _near_touchdown(), _on_centreline() (+38 more)

### Community 8 - "LandingEnv"
Cohesion: 0.09
Nodes (6): bounds_rad(), pitch_penalty_terms(), GymnasiumTouchdownEnv, TouchdownBackend, TouchdownConfig, TouchdownEnv

### Community 9 - "FakeRlBrain"
Cohesion: 0.09
Nodes (22): _Backend, _gate_sample(), _ground(), _GroundBackend, _quiet(), _sample(), _terms(), test_bounce_blocks_success() (+14 more)

### Community 10 - "geo.py"
Cohesion: 0.14
Nodes (7): angle_diff(), enu_to_ned(), ned_to_enu(), ned_to_runway(), quaternion_to_euler(), RunwayCoordinates, wrap_pi()

### Community 11 - "logging_setup.py"
Cohesion: 0.10
Nodes (6): _ContextFilter, _GlobalLevelFilter, JsonFormatter, KvFormatter, make_run_id(), _ModuleToggleFilter

### Community 12 - "test_state_machine.py"
Cohesion: 0.13
Nodes (20): CommandOut, FakeRlBrain, guidance(), ObsView, RequestOut, StatusView, wrap_pi(), FakeRlNode (+12 more)

### Community 13 - "e2e_runner.py"
Cohesion: 0.11
Nodes (4): GymnasiumLandingEnv, LandingBackend, main(), test_gymnasium_adapter_contract()

### Community 14 - "VehicleSnapshot"
Cohesion: 0.06
Nodes (21): global_to_local_ned(), local_ned_to_global(), Px4Command, VehicleSnapshot, apply_airspeed(), apply_attitude(), apply_global_position(), apply_home() (+13 more)

### Community 15 - "math"
Cohesion: 0.24
Nodes (17): cmd(), gate(), run(), test_altitude_floor_and_rl_full_bypass(), test_clamping(), test_eas_nan_means_px4_default(), test_height_rate_takes_precedence_and_is_clamped(), test_lateral_accel_only_is_enough() (+9 more)

### Community 17 - "test_config.py"
Cohesion: 0.14
Nodes (17): apply_env_overrides(), config_from_dict(), ConfigError, load_config(), test_absolute_loiter_center_accepted(), test_all_errors_reported_at_once(), test_demo_and_rl_profiles_parse(), test_enabled_alias_selects_demo_when_profile_unset() (+9 more)

### Community 18 - "px4_params.py"
Cohesion: 0.19
Nodes (7): compare_readback(), ParamsFileError, ParamSpec, parse_params_text(), ReadbackResult, test_compare_readback(), test_parse_with_comments_and_readback_only()

### Community 19 - "pathlib"
Cohesion: 0.24
Nodes (3): HealthBeacon, is_healthy(), test_health_beacon()

### Community 20 - "args"
Cohesion: 0.08
Nodes (24): with, build-args, cache-from, cache-to, compression-level, context, driver, file (+16 more)

### Community 21 - "mission_service/node.py"
Cohesion: 0.14
Nodes (4): check(), test_coverage_table_complete(), test_dockerfiles_multistage_and_non_root(), test_env_example_covers_compose_variables()

### Community 22 - "test_repo_hygiene.py"
Cohesion: 0.11
Nodes (9): Attempt, compose(), current_ids(), ensure_env(), exited_services(), log_clock_bridge_health(), prepare_run_dir(), render_env() (+1 more)

### Community 23 - "with"
Cohesion: 0.10
Nodes (21): with, build-args, cache-from, compression-level, context, driver, file, if-no-files-found (+13 more)

### Community 24 - "geo.py"
Cohesion: 0.20
Nodes (13): approved_hashes(), load_policy(), PolicyLoadError, sha256_file(), UnapprovedPolicyError, _copy(), _ppo_dir(), test_approved_ppo_still_refused_until_adapter_exists() (+5 more)

### Community 25 - "mission_service/node.py"
Cohesion: 0.09
Nodes (15): LandingTargetCfg, ShortCfg, runway_point_to_ned(), build_landing_pattern(), build_px4_land_mission(), _wp(), build_short_mission(), _at() (+7 more)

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
Cohesion: 0.17
Nodes (5): CommandOut, RequestOut, default_policy_dir(), main(), PolicyAction

### Community 31 - "jobs"
Cohesion: 0.17
Nodes (12): jobs, lint, rl-unit, unit, permissions, runs-on, timeout-minutes, permissions (+4 more)

### Community 32 - "limits"
Cohesion: 0.24
Nodes (4): build(), find_browser(), build(), find_browser()

### Community 33 - "state_machine.py"
Cohesion: 0.11
Nodes (18): alt_max_m, alt_min_m, eas_max_mps, eas_min_mps, geofence_radius_m, height_rate_max_mps, height_rate_min_mps, lateral_accel_max_mps2 (+10 more)

### Community 34 - "e2e_mode"
Cohesion: 0.42
Nodes (12): steps, steps, steps, steps, steps, continue-on-error, id, if (+4 more)

### Community 35 - "ci.yml"
Cohesion: 0.06
Nodes (29): concurrency, cancel-in-progress, group, default, description, options, type, default (+21 more)

### Community 36 - "gz_gui"
Cohesion: 0.17
Nodes (4): log(), MavlinkError, MavlinkLink, test_read_home_times_out_when_px4_does_not_answer()

### Community 37 - "mission_service/node.py"
Cohesion: 0.17
Nodes (9): MissionConfig, touchdown_latlon(), MissionState, build_observation(), Observation, snap_at(), test_invalid_position_gives_nan(), test_observation_runway_frame() (+1 more)

### Community 38 - "mission.yaml"
Cohesion: 0.13
Nodes (14): networks, simnet, services, driver, name, x-gui-env, DISPLAY, QT_X11_NO_MITSHM (+6 more)

### Community 39 - "rules"
Cohesion: 0.16
Nodes (6): decode_param_value(), _FakeConn, _FakeMav, _Home, test_decode_param_value_bytewise_int_and_float(), test_read_home_decodes_deg_e7_and_mm()

### Community 40 - "os"
Cohesion: 0.13
Nodes (4): run(), test_failure_rl_dropout_safe_fallback(), test_nominal_smoke(), test_takeoff_to_loiter_with_param_readback()

### Community 41 - "state_machine.py"
Cohesion: 0.10
Nodes (15): RlInterfaceCfg, FwSetpoint, RlCommandIn, accepts_pitch_limits(), bounds_deg(), canonical_phase(), clamp_fraction(), clamp_pitch_command() (+7 more)

### Community 42 - "gz_gui_gpu"
Cohesion: 0.16
Nodes (10): RlClient, StatusView, LoadedPolicy, _log(), RlServiceNode, PolicyObservation, _run(), test_client_handshake_and_inference_stream() (+2 more)

### Community 43 - "grader_node.py"
Cohesion: 0.15
Nodes (12): additional_dependencies, args, entry, files, id, language, name, pass_filenames (+4 more)

### Community 44 - "Grader"
Cohesion: 0.14
Nodes (9): prune(), down(), list_images(), remove_images(), _run(), main(), test_docker_down_dry_run(), test_prune_dry_run_deletes_nothing() (+1 more)

### Community 45 - "services"
Cohesion: 0.17
Nodes (12): mission_service, depends_on, command, depends_on, image, networks, profiles, user (+4 more)

### Community 46 - "px4_sitl"
Cohesion: 0.21
Nodes (12): env, continue-on-error, env, needs, runs-on, timeout-minutes, E2E_MAX_RETRIES, E2E_MODE (+4 more)

### Community 48 - "agent.py"
Cohesion: 0.16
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
Cohesion: 0.21
Nodes (12): _handle(), _hold(), _log(), main(), _client(), _model_names(), _px4_pids(), _release() (+4 more)

### Community 74 - "setup_logging"
Cohesion: 0.23
Nodes (11): event(), get_logger(), setup_logging(), lines(), test_bad_level_falls_back_and_generated_run_id(), test_json_lines_carry_context(), test_kv_format(), test_module_toggle_and_level() (+3 more)

### Community 75 - "compose.yaml"
Cohesion: 0.29
Nodes (7): command, image, network_mode, profiles, restart, user, clock_bridge

### Community 76 - "lint"
Cohesion: 0.29
Nodes (7): handover_gate, along_tolerance_m, course_tolerance_deg, cross_tolerance_m, height_tolerance_m, max_airspeed_mps, min_airspeed_mps

### Community 77 - "dataclasses"
Cohesion: 0.14
Nodes (4): ForwardSetpoint, RequestGroundSetup, RlRequestType, StatusInfo

### Community 80 - "._log_rl_summary"
Cohesion: 0.33
Nodes (6): command, image, networks, profiles, restart, micro_xrce_agent

### Community 81 - "healthcheck.sh"
Cohesion: 0.33
Nodes (5): networks, simnet, driver, internal, name

### Community 82 - "qgc/entrypoint.sh"
Cohesion: 0.48
Nodes (6): copy_logs(), log(), on_term(), PX4_GZ_STANDALONE, PX4_PARAM_UXRCE_DDS_AG_IP, entrypoint.sh script

### Community 83 - "env"
Cohesion: 0.17
Nodes (12): DOCKER_BUILD_RECORD_UPLOAD, GITHUB_ACTOR, GITHUB_TOKEN, KEEP_SHA, PACKAGE_OWNER, retain, if, needs (+4 more)

### Community 84 - "ci_build.sh"
Cohesion: 0.33
Nodes (5): HOST_GID, HOST_UID, LIBGL_ALWAYS_SOFTWARE, PX4_GZ_WORLD, gui_up.sh script

### Community 87 - "ci_rl_unit.sh"
Cohesion: 0.40
Nodes (5): preflight, max_eph_m, max_epv_m, require_mission_upload, require_param_readback

### Community 88 - "ci_unit.sh"
Cohesion: 0.50
Nodes (3): include, path, name

### Community 89 - "pytest"
Cohesion: 0.21
Nodes (9): test_angle_diff_wraps_shortest_way(), test_one_degree_latitude_is_about_111_km(), test_projection_roundtrip_is_centimetre_accurate(), test_quaternion_gimbal_clamp_does_not_raise(), test_quaternion_to_euler_yaw_only(), test_runway_frame_landing_east(), test_runway_point_roundtrip(), test_wrap_pi() (+1 more)

### Community 94 - "test_sim_time.py"
Cohesion: 0.16
Nodes (6): raw(), compose(), compose(), test_shipped_params_turn_uxrce_time_sync_off(), test_truthy_values_turn_sim_time_on(), test_unset_or_false_keeps_the_wall_clock()

### Community 99 - "demo"
Cohesion: 0.29
Nodes (7): demo, loiter_hold_s, wp1_alt_agl_m, wp1_distance_m, wp2_alt_agl_m, wp2_distance_m, wp2_reach_m

### Community 100 - "e2e"
Cohesion: 0.50
Nodes (4): needs, runs-on, timeout-minutes, e2e

### Community 101 - "test_gz_worlds.py"
Cohesion: 0.31
Nodes (8): _box_size(), _model(), _pose_xyz(), test_demo_has_two_runways_on_the_plan_axes(), test_no_remote_uris(), test_pad_sits_on_the_short_touchdown(), test_world_name_matches_file_stem(), world_files()

### Community 102 - "test_px4_params.py"
Cohesion: 0.29
Nodes (6): load_params_file(), test_params_loiter_radius_matches_mission_yaml(), test_parse_errors(), test_rl_land_params_equal_default_except_disarm(), test_shipped_params_are_gps_only(), test_strict_variant_drops_baro_mag_airspeed()

### Community 111 - "check_readmes.py"
Cohesion: 0.33
Nodes (3): missing_readmes(), test_every_folder_has_a_readme(), test_qground_runtime_dir_is_not_a_project_folder()

## Knowledge Gaps
- **10 isolated node(s):** `PX4_PARAM_UXRCE_DDS_AG_IP`, `PX4_GZ_STANDALONE`, `GZ_SIM_RESOURCE_PATH`, `PX4_SIM_SPEED_FACTOR`, `HOST_UID` (+5 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 835 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **25 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `jobs` connect `jobs` to `ci.yml`, `e2e`, `test_e2e_sitl.py`, `px4_sitl`, `env`?**
  _High betweenness centrality (0.071) - this node is a cross-community bridge._
- **Are the 13 inferred relationships involving `VehicleSnapshot` (e.g. with `apply_airspeed()` and `apply_attitude()`) actually correct?**
  _`VehicleSnapshot` has 13 INFERRED edges - model-reasoned connections that need verification._
- **What connects `PX4_PARAM_UXRCE_DDS_AG_IP`, `PX4_GZ_STANDALONE`, `GZ_SIM_RESOURCE_PATH` to the rest of the system?**
  _10 weakly-connected nodes found - possible missing edges._
- **Should `ghcr_retain.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05942571785268414 - nodes in this community are weakly interconnected._
- **Why does `LandingEnv` connect `GymnasiumLandingEnv` to `agent.py`, `FakeRlBrain`, `e2e_runner.py`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **Are the 6 inferred relationships involving `MissionStateMachine` (e.g. with `MissionNode` and `MissionConfig`) actually correct?**
  _`MissionStateMachine` has 6 INFERRED edges - model-reasoned connections that need verification._
- **Should `rl_land_spike.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05945945945945946 - nodes in this community are weakly interconnected._