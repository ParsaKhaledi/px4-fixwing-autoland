"""Sim-time wiring: one env switch, /clock bridge, PX4 sync off; gravity fix is upstream in v1.18."""

import pytest
import yaml

from mission_service.px4_params import load_params_file
from mission_service.sim_time import ENV_VAR, replayed_sim_tick, sim_time_overrides, use_sim_time_enabled

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("value", ["1", "true", "TRUE", " yes ", "on"])
def test_truthy_values_turn_sim_time_on(value):
    assert use_sim_time_enabled({ENV_VAR: value})


@pytest.mark.parametrize("env", [{}, {ENV_VAR: ""}, {ENV_VAR: "false"}, {ENV_VAR: "0"}])
def test_unset_or_false_keeps_the_wall_clock(env):
    # Wall clock by default, so a node run by hand does not wait on /clock.
    assert not use_sim_time_enabled(env)
    assert sim_time_overrides(env) == []


@pytest.fixture
def compose(root):
    return yaml.safe_load((root / "docker/compose.yaml").read_text())


def test_compose_bridges_gazebo_clock_and_turns_sim_time_on(compose):
    svcs = compose["services"]
    bridge = svcs["clock_bridge"]
    # PX4 v1.18 ROS 2 guide: /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock.
    assert "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock" in bridge["command"]
    # gz-transport discovery on localhost with Gazebo, like gz_gui.
    assert bridge["network_mode"] == "service:px4_sitl"
    assert set(bridge["profiles"]) == {"cpu", "gpu", "gui"}
    assert svcs["mission_service"]["depends_on"]["clock_bridge"]["condition"] == "service_healthy"
    # Different users get different default gz partitions: pin one name.
    for name in ("px4_sitl", "clock_bridge", "gz_gui", "gz_gui_gpu"):
        assert svcs[name]["environment"]["GZ_PARTITION"] == "${GZ_PARTITION:-fwrl}", name
    # Every ROS node reads the same switch, so their clocks agree.
    for name in ("mission_service", "fake_rl", "e2e_grader", "clock_bridge"):
        assert svcs[name]["environment"][ENV_VAR] == "${USE_SIM_TIME:-true}", name


@pytest.mark.parametrize("name", ["gps_only_fw.params", "gps_only_fw_strict.params"])
def test_shipped_params_turn_uxrce_time_sync_off(root, name):
    specs = {s.name: s.value for s in load_params_file(root / "includes/px4_params" / name)}
    assert specs["UXRCE_DDS_SYNCT"] == 0.0


def test_px4_v118_includes_upstream_gravity_fix(root):
    # PX4#27488 is in v1.18.0, so the v1.17 backport patch is not applied.
    patch = root / "docker/px4_sitl/patches/0001-gzsim-preserve-physics-on-speed-factor.patch"
    assert not patch.exists()
    dockerfile = (root / "docker/px4_sitl/Dockerfile").read_text()
    assert "git apply --verbose /tmp/px4_patches/*.patch" not in dockerfile
    assert "27488" in dockerfile and "v1.18.0" in dockerfile


PERIOD = 0.05


def test_steady_tick_at_1x_and_4x_is_not_a_replay():
    assert not replayed_sim_tick(10.0, 10.05, 0.0, 0.050, PERIOD)
    # 4x: one sim period takes about 12.5 ms of wall time.
    assert not replayed_sim_tick(10.0, 10.05, 0.0, 0.0125, PERIOD)
    # A 60 ms wall hiccup that still only stepped one period is jitter, not a drain.
    assert not replayed_sim_tick(10.0, 10.05, 0.0, 0.060, PERIOD)


def test_catch_up_burst_from_the_13b3df0_e2e_rl_run_is_a_replay():
    # seq 5 stamp 123.752, then 454 ms of wall, seq 6 stamp 123.800 while the
    # mission clock was already at 125.6. The next fires step 50 ms with no
    # wall time. The fire that jumps to 125.652 is the live clock.
    assert replayed_sim_tick(123.752, 123.800, 0.0, 0.454, PERIOD)
    assert replayed_sim_tick(123.800, 123.852, 0.454, 0.455, PERIOD)
    assert replayed_sim_tick(124.200, 124.252, 0.500, 0.501, PERIOD)
    assert not replayed_sim_tick(124.252, 125.652, 0.501, 0.502, PERIOD)


def test_first_tick_and_a_backward_clock_are_not_replays():
    assert not replayed_sim_tick(float("nan"), 1.0, float("nan"), 0.0, PERIOD)
    assert not replayed_sim_tick(10.0, 9.0, 0.0, 0.012, PERIOD)
