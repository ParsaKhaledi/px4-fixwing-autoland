"""Repository rules: READMEs, coverage table, Docker/compose standards, CI headless."""

import re

import pytest
import yaml

from scripts.check_coverage_table import check as check_coverage
from scripts.check_readmes import missing_readmes

pytestmark = pytest.mark.unit


def test_every_folder_has_a_readme():
    assert missing_readmes() == []


def test_qground_runtime_dir_is_not_a_project_folder(tmp_path):
    (tmp_path / "README.md").write_text("root\n")
    (tmp_path / ".qground" / "cache").mkdir(parents=True)
    assert missing_readmes(tmp_path) == []


def test_copied_agent_skills_are_not_project_folders(tmp_path):
    (tmp_path / "README.md").write_text("root\n")
    (tmp_path / ".agents" / "skills" / "wizard").mkdir(parents=True)
    assert missing_readmes(tmp_path) == []


def test_coverage_table_complete():
    assert check_coverage() == []


@pytest.fixture
def compose(root):
    return yaml.safe_load((root / "docker/compose.yaml").read_text())


def test_compose_profiles_and_health(compose, root):
    svcs = compose["services"]
    for core in ("micro_xrce_agent", "px4_sitl", "mission_service"):
        assert set(svcs[core]["profiles"]) == {"cpu", "gpu", "gui"}, core
        assert "healthcheck" in svcs[core], core
    assert svcs["px4_sitl"]["depends_on"]["micro_xrce_agent"]["condition"] == "service_healthy"
    assert svcs["mission_service"]["depends_on"]["px4_sitl"]["condition"] == "service_healthy"
    # Default local up is cpu+e2e (short dual flight, no fake_rl). CI still uses
    # cpu+test; fake_rl stays test-only so short compose up does not start it.
    assert svcs["fake_rl"]["profiles"] == ["test"]
    assert set(svcs["e2e_grader"]["profiles"]) == {"test", "e2e"}
    grader_env = svcs["e2e_grader"]["environment"]
    # MODEL_SCALE≠1 sets stock×S gates via e2e_runner; compose must forward them.
    assert "E2E_TOUCHDOWN_TOTAL_M" in grader_env
    assert "E2E_TOUCHDOWN_ALONG_M" in grader_env
    assert "E2E_TOUCHDOWN_CROSS_M" in grader_env
    assert "E2E_WAYPOINT_POS_M" in grader_env
    assert svcs["px4_sitl"]["environment"]["MODEL_SCALE"] == "${MODEL_SCALE:-1.0}"
    assert svcs["mission_service"]["environment"]["MODEL_SCALE"] == "${MODEL_SCALE:-1.0}"
    entry = (root / "docker/px4_sitl/entrypoint.sh").read_text()
    assert "baked/${tag}.params" in entry
    bake = (root / "scripts/run_autotune.sh").read_text()
    assert "geometric floor" not in bake
    assert "live 1x gains" in bake
    assert "trying live 4x" in bake
    assert "live-4x-one_x_failed" in bake
    assert "dump_autotune_logs" in bake
    s3_prov = (root / "includes/px4_params/baked/s3.gains.provenance.json").read_text()
    assert '"rate_gains_status": "live_dual_speed"' in s3_prov
    s5_params = (root / "includes/px4_params/baked/s5.params").read_text()
    s5_prov = (root / "includes/px4_params/baked/s5.gains.provenance.json").read_text()
    if '"rate_gains_status": "live' not in s5_prov:
        assert "FW_RR_P" not in s5_params
        assert "pre_tune_awaiting_live_autotune" in s5_prov
    assert svcs["fw_autotune"]["profiles"] == ["autotune"]
    assert "mission_service" not in svcs["fw_autotune"].get("depends_on", {})
    # service_started (not healthy): local uXRCE may never clear docker health;
    # run_autotune waits for Ready+:14580 itself. Shared netns for localhost MAVLink.
    assert svcs["fw_autotune"]["depends_on"]["px4_sitl"]["condition"] == "service_started"
    assert svcs["fw_autotune"]["network_mode"] == "service:px4_sitl"
    assert "scripts.model_scale.service" in " ".join(svcs["fw_autotune"]["command"])
    assert svcs["gz_gui"]["profiles"] == ["gui"] and set(svcs["qgc"]["profiles"]) == {"gui", "gpu"}
    for name, svc in svcs.items():
        assert svc.get("network_mode", "") != "host", name


def test_env_example_defaults_to_short_e2e_at_4x(root):
    """Plain `docker compose up` (profiles from .env) flies the gating short e2e."""
    env = (root / ".env.example").read_text()
    assert re.search(r"^COMPOSE_PROFILES=cpu,e2e\s*$", env, re.M)
    assert re.search(r"^E2E_MODE=short\s*$", env, re.M)
    assert re.search(r"^PX4_SIM_SPEED_FACTOR=4\s*$", env, re.M)
    assert re.search(r"^MISSION_CFG__PROFILE=short\s*$", env, re.M)


def test_compose_single_named_network(compose):
    assert list(compose["networks"]) == ["simnet"]
    assert compose["networks"]["simnet"]["name"] == "fwrl_simnet"


def test_no_latest_tags_anywhere(root):
    for f in [*root.glob("docker/**/Dockerfile"), root / "docker/compose.yaml", root / ".env.example"]:
        assert ":latest" not in f.read_text(), f


def test_dockerfiles_multistage_and_non_root(root):
    for f in root.glob("docker/**/Dockerfile"):
        text = f.read_text()
        assert len(re.findall(r"^FROM ", text, re.M)) >= 2, f"{f} is not multi-stage"
        users = re.findall(r"^USER (.+)$", text, re.M)
        assert users and users[-1].strip() not in ("root", "0"), f"{f} runs as root"


def test_pinned_versions(root):
    env = (root / ".env.example").read_text()
    assert "PX4_TAG=v1.18.0" in env and "PX4_MSGS_TAG=v1.18.0" in env and "ROS_TAG=jazzy-ros-base-noble" in env
    px4 = (root / "docker/px4_sitl/Dockerfile").read_text()
    # Harmonic via the sim packages. The gz-harmonic metapackage is every -dev package.
    assert "gz-sim8-cli" in px4 and "libgz-transport13-dev" in px4
    for dockerfile in root.glob("docker/**/Dockerfile"):
        code = "\n".join(
            line for line in dockerfile.read_text().splitlines() if not line.strip().startswith("#")
        ).lower()
        assert "gz-harmonic" not in code, dockerfile
        assert "opencv" not in code, dockerfile
        assert "cv_bridge" not in code and "cv-bridge" not in code, dockerfile
        assert "ros-jazzy-desktop" not in code and "ros-jazzy-perception" not in code, dockerfile


def test_env_example_covers_compose_variables(root):
    used = set(re.findall(r"\$\{([A-Z0-9_]+)", (root / "docker/compose.yaml").read_text()))
    documented = set(re.findall(r"^([A-Z0-9_]+)=", (root / ".env.example").read_text(), re.M))
    assert used - documented == set()


def test_ci_is_headless_cpu_only(root):
    wf = (root / ".github/workflows/ci.yml").read_text()
    assert "--profile gui" not in wf and "--profile gpu" not in wf
    assert "ci_e2e.sh" in wf and "timeout-minutes" in wf
    assert "workflow_dispatch" in wf
    assert "RUN_SITL_E2E" not in wf
    runner = (root / "scripts/e2e_runner.py").read_text()
    assert '"--profile", "cpu", "--profile", "test"' in runner and "gui" not in runner
    # Local .env defaults COMPOSE_PROFILES=cpu,e2e; CI must not inherit that union.
    assert 'run_env.pop("COMPOSE_PROFILES", None)' in runner


def test_ci_publishes_commit_images_from_main(root):
    wf = (root / ".github/workflows/ci.yml").read_text()
    assert "ghcr.io/parsakhaledi" in wf
    assert "packages: write" in wf
    assert "refs/heads/main" in wf
    assert "scripts/ghcr_retain.py" in wf
    assert "type=gha" in wf
    for image in ("px4_sitl", "micro_xrce_agent", "ros_apps", "qgc"):
        assert image in wf


def test_ros_apps_run_as_the_host_user(compose):
    expected = "${HOST_UID:-1000}:${HOST_GID:-1000}"
    for name in ("mission_service", "fake_rl", "e2e_grader", "fw_autotune"):
        assert compose["services"][name]["user"] == expected
        # A numeric uid has no passwd entry. rclpy needs a writable HOME.
        assert compose["services"][name]["environment"]["HOME"] == "/tmp"
    # /px4 is owned by the image uid. Remapping that process breaks SITL.
    assert "user" not in compose["services"]["px4_sitl"]


def test_compose_image_registry_override(compose):
    for name, svc in compose["services"].items():
        image = svc["image"]
        assert image.startswith("${IMAGE_REGISTRY:-fwrl}/"), name
        assert image.endswith(":${IMAGE_TAG:-0.1.0}"), name


def test_every_python_module_has_a_docstring(root):
    for f in [*root.glob("src/**/*.py"), *root.glob("scripts/**/*.py"), *root.glob("tests/**/*.py")]:
        text = f.read_text().lstrip()
        if f.name == "__init__.py" and not text:
            continue
        if f.name in ("setup.py",) or (f.parts[-2] in ("unit",) and f.name == "__init__.py"):
            continue
        assert text.startswith(('"""', '#!/usr/bin/env python3\n"""')), f"{f} lacks a module docstring"
