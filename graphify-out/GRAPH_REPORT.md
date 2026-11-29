# Graph Report - px4-fixwing-autoland  (2026-11-29)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 1647 nodes · 3530 edges · 96 communities (71 shown, 25 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 305 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `4d4ecaf8`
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
- rl-unit
- preflight
- compose.yaml
- lint
- gz_gui.sh
- ci_e2e.sh
- run.sh
- healthcheck.sh
- qgc/entrypoint.sh
- ros_apps/entrypoint.sh
- ci_build.sh
- ci_image_build.sh
- ci_lint.sh
- ci_rl_unit.sh
- ci_unit.sh
- px4_fw_rl_landing_sim

## God Nodes (most connected - your core abstractions)
1. `MissionStateMachine` - 56 edges
2. `VehicleSnapshot` - 56 edges
3. `LandingEnv` - 37 edges
4. `run_closed_loop()` - 37 edges
5. `event()` - 34 edges
6. `with` - 29 edges
7. `MissionNode` - 28 edges
8. `environment` - 26 edges
9. `Px4Command` - 24 edges
10. `to_loiter()` - 23 edges

## Surprising Connections (you probably didn't know these)
- `test_touchdown_gym_maps_once_and_takes_config()` --uses--> `GymnasiumTouchdownEnv`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/touchdown_env.py
- `_quiet()` --uses--> `TouchdownConfig`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/touchdown_env.py
- `test_each_touchdown_reward_term()` --uses--> `TouchdownEnv`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/touchdown_env.py
- `test_pitch_rate_limit_matches_the_gate_and_the_acceptance_check()` --uses--> `TouchdownEnv`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/touchdown_env.py
- `test_touchdown_action_endpoints()` --uses--> `TouchdownEnv`  [INFERRED]
  tests/unit/test_rl_agent_core.py → src/rl_agent/rl_agent/touchdown_env.py

## Import Cycles
- None detected.

## Communities (96 total, 25 thin omitted)

### Community 0 - "ghcr_retain.py"
Cohesion: 0.06
Nodes (31): absorb_referencing_versions(), child_digests(), GhcrClient, GhcrError, is_index(), main(), media_type(), next_page() (+23 more)

### Community 1 - "rl_land_spike.py"
Cohesion: 0.06
Nodes (39): _emit(), _finite(), main(), _median(), merge_ulog_report(), not_executed_report(), _offboard_hold(), parse_args() (+31 more)

### Community 2 - "run_closed_loop"
Cohesion: 0.06
Nodes (24): main(), state_at(), update(), _dataset(), _decorate_track(), load(), metrics(), render() (+16 more)

### Community 3 - "environment"
Cohesion: 0.06
Nodes (61): environment, environment, ALL_PROXY, ARTIFACTS_DIR, DISPLAY, E2E_LOITER_ALT_TOL_M, E2E_LOITER_RADIUS_TOL_M, E2E_MAX_OBS_DELAY_S (+53 more)

### Community 4 - "._ground_setup"
Cohesion: 0.06
Nodes (18): LandingTargetCfg, local_ned_to_global(), runway_point_to_ned(), build_landing_pattern(), build_px4_land_mission(), _wp(), MissionItem, decode_param_value() (+10 more)

### Community 5 - "mission_service/config.py"
Cohesion: 0.06
Nodes (33): apply_env_overrides(), _build(), _check(), _coerce(), config_from_dict(), ConfigError, FailsafeCfg, HandoverGateCfg (+25 more)

### Community 6 - "GymnasiumLandingEnv"
Cohesion: 0.06
Nodes (9): LandingPPOAgent, PPOConfig, GymnasiumLandingEnv, LandingBackend, FakeBackend, main(), test_gymnasium_adapter_contract(), test_gym_step_maps_each_action_once() (+1 more)

### Community 7 - "px4_params.py"
Cohesion: 0.06
Nodes (21): __init__(), compare_readback(), consistency_problems(), load_params_file(), ParamsFileError, ParamSpec, parse_params_text(), ReadbackResult (+13 more)

### Community 8 - "LandingEnv"
Cohesion: 0.12
Nodes (14): LandingEnv, create_gate_data(), create_test_data(), test_action_mapping(), test_altitude_correction(), test_invalid_action(), test_invalid_eas(), test_normal_termination() (+6 more)

### Community 9 - "FakeRlBrain"
Cohesion: 0.12
Nodes (20): CommandOut, FakeRlBrain, guidance(), ObsView, RequestOut, StatusView, wrap_pi(), FakeRlNode (+12 more)

### Community 10 - "TouchdownEnv"
Cohesion: 0.09
Nodes (6): GymnasiumTouchdownEnv, TouchdownBackend, TouchdownConfig, TouchdownEnv, test_bounce_blocks_success(), test_touchdown_observation_is_the_listed_features()

### Community 11 - "logging_setup.py"
Cohesion: 0.09
Nodes (16): _ContextFilter, get_logger(), _GlobalLevelFilter, JsonFormatter, KvFormatter, make_run_id(), _ModuleToggleFilter, setup_logging() (+8 more)

### Community 12 - "test_state_machine.py"
Cohesion: 0.15
Nodes (34): RlRequestIn, RlRequestType, cfg_warmup(), commands(), ground_snap(), _on_centreline(), _px4_land(), rl_cmd() (+26 more)

### Community 13 - "e2e_runner.py"
Cohesion: 0.11
Nodes (20): Attempt, compose(), current_ids(), ensure_env(), exited_services(), log_clock_bridge_health(), main(), prepare_run_dir() (+12 more)

### Community 15 - "grade"
Cohesion: 0.14
Nodes (21): _closest_waypoint(), fit_circle(), grade(), loiter_checks(), GradeResult, NavSample, ObsSample, _speed_held_at() (+13 more)

### Community 16 - "pathlib"
Cohesion: 0.10
Nodes (11): build(), find_browser(), build(), find_browser(), down(), list_images(), remove_images(), _run() (+3 more)

### Community 17 - "test_rl_agent_core.py"
Cohesion: 0.10
Nodes (16): _Backend, _gate_sample(), _ground(), _GroundBackend, _quiet(), _sample(), _terms(), test_each_touchdown_reward_term() (+8 more)

### Community 18 - "event"
Cohesion: 0.11
Nodes (6): log(), event(), RlCommandIn, main(), MissionNode, vehicle_command_msg()

### Community 19 - "rl_gate.py"
Cohesion: 0.10
Nodes (15): RlInterfaceCfg, FwSetpoint, accepts_pitch_limits(), bounds_deg(), bounds_rad(), canonical_phase(), clamp_fraction(), clamp_pitch_command() (+7 more)

### Community 20 - "args"
Cohesion: 0.10
Nodes (28): APP_GID, APP_UID, GZ_BAYLANDS, PX4_MSGS_TAG, PX4_TAG, QGC_VERSION, ROS_TAG, XRCE_AGENT_TAG (+20 more)

### Community 21 - "mission_service/node.py"
Cohesion: 0.12
Nodes (9): MissionConfig, MissionState, RequestGroundSetup, build_observation(), Observation, snap_at(), test_invalid_position_gives_nan(), test_observation_runway_frame() (+1 more)

### Community 22 - "test_repo_hygiene.py"
Cohesion: 0.10
Nodes (8): check(), missing_readmes(), compose(), test_coverage_table_complete(), test_dockerfiles_multistage_and_non_root(), test_env_example_covers_compose_variables(), test_every_folder_has_a_readme(), test_qground_runtime_dir_is_not_a_project_folder()

### Community 23 - "with"
Cohesion: 0.08
Nodes (24): with, build-args, cache-from, cache-to, compression-level, context, driver, file (+16 more)

### Community 24 - "geo.py"
Cohesion: 0.11
Nodes (8): angle_diff(), enu_to_ned(), global_to_local_ned(), ned_to_enu(), ned_to_runway(), quaternion_to_euler(), RunwayCoordinates, wrap_pi()

### Community 25 - "VehicleSnapshot"
Cohesion: 0.24
Nodes (13): VehicleSnapshot, apply_airspeed(), apply_attitude(), apply_global_position(), apply_home(), apply_land_detected(), apply_local_position(), apply_mission_result() (+5 more)

### Community 26 - "with"
Cohesion: 0.10
Nodes (21): with, build-args, cache-from, compression-level, context, driver, file, if-no-files-found (+13 more)

### Community 27 - "test_rl_gate.py"
Cohesion: 0.21
Nodes (15): GateState, cmd(), gate(), run(), test_altitude_floor_and_rl_full_bypass(), test_clamping(), test_eas_nan_means_px4_default(), test_height_rate_takes_precedence_and_is_clamped() (+7 more)

### Community 28 - "os"
Cohesion: 0.14
Nodes (6): prune(), HealthBeacon, is_healthy(), test_prune_dry_run_deletes_nothing(), test_prune_keeps_newest(), test_health_beacon()

### Community 30 - "math"
Cohesion: 0.22
Nodes (11): test_angle_diff_wraps_shortest_way(), test_one_degree_latitude_is_about_111_km(), test_projection_roundtrip_is_centimetre_accurate(), test_quaternion_gimbal_clamp_does_not_raise(), test_quaternion_to_euler_yaw_only(), test_runway_frame_landing_east(), test_runway_point_roundtrip(), test_wrap_pi() (+3 more)

### Community 31 - "steps"
Cohesion: 0.22
Nodes (17): steps, steps, DOCKER_BUILD_RECORD_UPLOAD, GITHUB_ACTOR, GITHUB_TOKEN, KEEP_SHA, PACKAGE_OWNER, steps (+9 more)

### Community 32 - "limits"
Cohesion: 0.12
Nodes (17): alt_max_m, alt_min_m, eas_max_mps, eas_min_mps, geofence_radius_m, height_rate_max_mps, height_rate_min_mps, lateral_accel_max_mps2 (+9 more)

### Community 33 - "state_machine.py"
Cohesion: 0.16
Nodes (4): ForwardSetpoint, SetOffboardStream, StatusInfo, _Takeover

### Community 34 - "e2e_mode"
Cohesion: 0.12
Nodes (16): default, description, options, type, default, description, required, type (+8 more)

### Community 35 - "jobs"
Cohesion: 0.14
Nodes (13): concurrency, cancel-in-progress, group, env, IMAGE_REGISTRY, PYTHON_VERSION, jobs, retain (+5 more)

### Community 36 - "gz_gui"
Cohesion: 0.15
Nodes (13): depends_on, px4_sitl, depends_on, entrypoint, depends_on, image, network_mode, profiles (+5 more)

### Community 37 - "hooks"
Cohesion: 0.15
Nodes (12): additional_dependencies, args, entry, files, id, language, name, pass_filenames (+4 more)

### Community 38 - "mission.yaml"
Cohesion: 0.17
Nodes (11): failsafe, final_action, max_rl_attempts, rl_lost_loiter_s, retries, command_attempts, command_retry_s, schema_version (+3 more)

### Community 39 - "rules"
Cohesion: 0.17
Nodes (11): min-spaces-from-content, extends, ignore, max, rules, comments, document-start, line-length (+3 more)

### Community 40 - "mission_service"
Cohesion: 0.18
Nodes (11): condition, clock_bridge, command, depends_on, image, networks, profiles, restart (+3 more)

### Community 41 - "fake_rl"
Cohesion: 0.18
Nodes (11): mission_service, depends_on, command, depends_on, image, networks, profiles, user (+3 more)

### Community 42 - "gz_gui_gpu"
Cohesion: 0.18
Nodes (11): resources, deploy, entrypoint, image, network_mode, profiles, restart, volumes (+3 more)

### Community 45 - "services"
Cohesion: 0.20
Nodes (9): networks, simnet, services, driver, name, x-gui-env, DISPLAY, QT_X11_NO_MITSHM (+1 more)

### Community 46 - "px4_sitl"
Cohesion: 0.20
Nodes (10): micro_xrce_agent, condition, build, depends_on, image, networks, profiles, restart (+2 more)

### Community 47 - "x-common-env"
Cohesion: 0.20
Nodes (10): x-common-env, ARTIFACTS_DIR, FASTDDS_BUILTIN_TRANSPORTS, LOG_FORMAT, LOG_LEVEL, LOG_MODULES_OFF, RMW_IMPLEMENTATION, ROS_DOMAIN_ID (+2 more)

### Community 48 - "contents"
Cohesion: 0.29
Nodes (10): permissions, permissions, unit, actions, contents, packages, permissions, permissions (+2 more)

### Community 49 - "e2e"
Cohesion: 0.20
Nodes (10): env, needs, runs-on, timeout-minutes, E2E_MAX_RETRIES, E2E_MODE, E2E_SCENARIO, E2E_TIMEOUT_S (+2 more)

### Community 50 - "spike"
Cohesion: 0.20
Nodes (10): IMAGE_TAG, SPIKE_SPEED_FACTOR, spike, actions, contents, packages, env, permissions (+2 more)

### Community 51 - "speed_factor"
Cohesion: 0.20
Nodes (10): speed_factor, on, pull_request, workflow_dispatch, paths, default, description, options (+2 more)

### Community 52 - "landing_target"
Cohesion: 0.20
Nodes (10): landing_target, alt_amsl_m, approach_gate_distance_m, final_mode, glide_slope_deg, lat_deg, lon_deg, runway_heading_deg (+2 more)

### Community 53 - "healthcheck"
Cohesion: 0.56
Nodes (9): healthcheck, interval, retries, start_period, test, timeout, healthcheck, healthcheck (+1 more)

### Community 54 - "rl-land-spike.yml"
Cohesion: 0.22
Nodes (8): concurrency, cancel-in-progress, group, env, IMAGE_REGISTRY, PYTHON_VERSION, jobs, name

### Community 55 - "steps"
Cohesion: 0.22
Nodes (9): DOCKER_BUILD_RECORD_UPLOAD, steps, continue-on-error, env, id, if, name, run (+1 more)

### Community 56 - "ci_rl_land_spike.sh"
Cohesion: 0.58
Nodes (8): compose(), dump_clock_bridge(), finalize(), first_line(), gz_physics(), gz_rtf(), prepare_run(), ci_rl_land_spike.sh script

### Community 57 - "loiter"
Cohesion: 0.22
Nodes (9): loiter, alt_agl_m, alt_tolerance_m, center_east_m, center_lat_deg, center_lon_deg, center_north_m, radius_m (+1 more)

### Community 58 - "rl_interface"
Cohesion: 0.22
Nodes (9): rl_interface, command_timeout_s, max_command_age_s, max_future_skew_s, min_command_rate_hz, observation_rate_hz, status_rate_hz, takeover_timeout_s (+1 more)

### Community 59 - "timeouts"
Cohesion: 0.22
Nodes (9): timeouts, arm_s, disarm_s, landing_s, loiter_capture_s, offboard_switch_s, preflight_s, px4_link_s (+1 more)

### Community 60 - "e2e_grader"
Cohesion: 0.25
Nodes (8): command, image, networks, profiles, restart, user, volumes, e2e_grader

### Community 62 - "build"
Cohesion: 0.25
Nodes (8): needs, runs-on, strategy, timeout-minutes, build, image, fail-fast, matrix

### Community 63 - "px4_land"
Cohesion: 0.25
Nodes (8): px4_land, enabled, loiter_hold_s, wp1_alt_agl_m, wp1_distance_m, wp2_alt_agl_m, wp2_distance_m, wp2_reach_m

### Community 64 - "test_gz_worlds.py"
Cohesion: 0.39
Nodes (3): test_no_remote_uris(), test_world_name_matches_file_stem(), world_files()

### Community 65 - "clock_bridge"
Cohesion: 0.29
Nodes (7): command, image, network_mode, profiles, restart, user, clock_bridge

### Community 66 - "qgc"
Cohesion: 0.29
Nodes (7): entrypoint, image, network_mode, profiles, restart, volumes, qgc

### Community 67 - "handover_gate"
Cohesion: 0.29
Nodes (7): handover_gate, along_tolerance_m, course_tolerance_deg, cross_tolerance_m, height_tolerance_m, max_airspeed_mps, min_airspeed_mps

### Community 68 - "simnet"
Cohesion: 0.33
Nodes (5): networks, simnet, driver, internal, name

### Community 69 - "px4_sitl/entrypoint.sh"
Cohesion: 0.60
Nodes (5): copy_logs(), log(), on_term(), PX4_PARAM_UXRCE_DDS_AG_IP, entrypoint.sh script

### Community 70 - "gui_up.sh"
Cohesion: 0.33
Nodes (5): HOST_GID, HOST_UID, LIBGL_ALWAYS_SOFTWARE, PX4_GZ_WORLD, gui_up.sh script

### Community 71 - "test_e2e_sitl.py"
Cohesion: 0.47
Nodes (3): run(), test_failure_rl_dropout_safe_fallback(), test_nominal_smoke()

### Community 72 - "rl-unit"
Cohesion: 0.40
Nodes (5): rl-unit, permissions, runs-on, steps, timeout-minutes

### Community 74 - "preflight"
Cohesion: 0.40
Nodes (5): preflight, max_eph_m, max_epv_m, require_mission_upload, require_param_readback

### Community 75 - "compose.yaml"
Cohesion: 0.50
Nodes (3): include, path, name

### Community 76 - "lint"
Cohesion: 0.50
Nodes (4): lint, permissions, runs-on, timeout-minutes

## Knowledge Gaps
- **9 isolated node(s):** `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID`, `HOST_UID`, `LIBGL_ALWAYS_SOFTWARE`, `PX4_GZ_WORLD` (+4 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 747 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **25 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `VehicleSnapshot` connect `VehicleSnapshot` to `state_machine.py`, `run_closed_loop`, `test_state_machine.py`, `MissionStateMachine`, `event`, `mission_service/node.py`, `geo.py`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Are the 15 inferred relationships involving `MissionStateMachine` (e.g. with `MissionConfig` and `ForwardSetpoint`) actually correct?**
  _`MissionStateMachine` has 15 INFERRED edges - model-reasoned connections that need verification._
- **What connects `PX4_PARAM_UXRCE_DDS_AG_IP`, `HOST_GID`, `HOST_UID` to the rest of the system?**
  _9 weakly-connected nodes found - possible missing edges._
- **Should `ghcr_retain.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05741626794258373 - nodes in this community are weakly interconnected._
- **Why does `MissionStateMachine` connect `MissionStateMachine` to `state_machine.py`, `run_closed_loop`, `test_state_machine.py`, `._log_rl_summary`, `event`, `mission_service/node.py`, `geo.py`, `VehicleSnapshot`, `test_rl_gate.py`?**
  _High betweenness centrality (0.016) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `VehicleSnapshot` (e.g. with `MissionNode` and `build_observation()`) actually correct?**
  _`VehicleSnapshot` has 17 INFERRED edges - model-reasoned connections that need verification._
- **Should `rl_land_spike.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05754475703324808 - nodes in this community are weakly interconnected._