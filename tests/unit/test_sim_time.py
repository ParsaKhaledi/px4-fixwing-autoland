"""Sim-time wiring: one env switch, /clock bridge, PX4 sync off, gravity patch."""

import pytest
import yaml

from mission_service.px4_params import load_params_file
from mission_service.sim_time import ENV_VAR, sim_time_overrides, use_sim_time_enabled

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
    # PX4 v1.17 ROS 2 guide: /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock.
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


def test_px4_image_applies_the_gravity_patch(root):
    patch = (root / "docker/px4_sitl/patches/0001-gzsim-preserve-physics-on-speed-factor.patch").read_text()
    # The set_physics request carries gravity and the step size, not only the factor.
    request = "real_time_factor: ${PX4_SIM_SPEED_FACTOR}, max_step_size: ${MAX_STEP_SIZE}, gravity:"
    assert any(line.startswith("+") and request in line for line in patch.splitlines())
    dockerfile = (root / "docker/px4_sitl/Dockerfile").read_text()
    assert "git apply --verbose /tmp/px4_patches/*.patch" in dockerfile
    # Applied before the compile, so ROMFS reaches build/.../etc.
    assert dockerfile.index("px4_patches") < dockerfile.index("make px4_sitl_default")
