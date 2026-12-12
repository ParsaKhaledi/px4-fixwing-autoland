"""Offline checks of the e2e runner's crash detection (docker calls mocked)."""

import json
import subprocess

import pytest

from scripts import e2e_runner

pytestmark = pytest.mark.unit


class FakeCompose:
    """Replays canned `docker compose` results."""

    def __init__(self, ps_output: str, up_rc: int = 0, up_timeout: bool = False):
        self.ps_output = ps_output
        self.up_rc = up_rc
        self.up_timeout = up_timeout
        self.calls: list[tuple[str, ...]] = []
        self.envs: list[dict[str, str]] = []

    def __call__(self, *args, env, timeout=None, capture=False):
        self.calls.append(args)
        self.envs.append(env)
        if args[0] == "up" and self.up_timeout:
            raise subprocess.TimeoutExpired("docker", timeout)
        out = self.ps_output if args[0] == "ps" else ""
        return subprocess.CompletedProcess(args, self.up_rc if args[0] == "up" else 0, stdout=out, stderr="")


def ps(**codes):
    return "\n".join(json.dumps({"Service": s, "State": "exited", "ExitCode": c}) for s, c in codes.items())


def test_clean_pass(monkeypatch, tmp_path):
    monkeypatch.setattr(e2e_runner, "ROOT", tmp_path)
    monkeypatch.setattr(e2e_runner, "compose", FakeCompose(ps(e2e_grader=0, px4_sitl=137)))
    a = e2e_runner.run_attempt("nominal", "nominal", 10, {})
    assert a.grader_rc == 0 and a.crashed == [] and not a.timed_out
    assert (tmp_path / "artifacts" / a.run_id / "exit_codes.json").exists()


def test_px4_crash_is_detected(monkeypatch, tmp_path):
    monkeypatch.setattr(e2e_runner, "ROOT", tmp_path)
    monkeypatch.setattr(e2e_runner, "compose", FakeCompose(ps(e2e_grader=1, px4_sitl=139), up_rc=1))
    a = e2e_runner.run_attempt("nominal", "nominal", 10, {})
    assert a.crashed == ["px4_sitl"]


def test_rl_land_treats_rl_service_crash_as_infra(monkeypatch, tmp_path):
    """e2e-rl must retry when rl_service exits uncleanly, not wait on the grader."""
    monkeypatch.setattr(e2e_runner, "ROOT", tmp_path)
    monkeypatch.setattr(
        e2e_runner,
        "compose",
        FakeCompose(ps(e2e_grader=1, rl_service=2, px4_sitl=137), up_rc=1),
    )
    a = e2e_runner.run_attempt("rl_land", "rl_service", 10, {"E2E_MODE": "rl_land"})
    assert "rl_service" in a.crashed
    assert "rl_service" not in e2e_runner.core_services("short")
    assert "rl_service" in e2e_runner.core_services("rl_land")


def test_timeout_and_world_reset(monkeypatch, tmp_path):
    fake = FakeCompose("", up_timeout=True)
    monkeypatch.setattr(e2e_runner, "ROOT", tmp_path)
    monkeypatch.setattr(e2e_runner, "compose", fake)
    a = e2e_runner.run_attempt("failure", "dropout", 1, {})
    assert a.timed_out
    assert fake.calls[0][:2] == ("down", "-v")  # fresh world before every attempt


def test_main_retries_are_bounded(monkeypatch, tmp_path):
    (tmp_path / ".env.example").write_text("X=1\n")
    monkeypatch.setattr(e2e_runner, "ROOT", tmp_path)
    monkeypatch.setattr(e2e_runner, "compose", FakeCompose(ps(px4_sitl=134), up_rc=1))
    monkeypatch.setattr(e2e_runner.time, "sleep", lambda s: None)
    assert e2e_runner.main(["--mode", "nominal", "--retries", "1", "--timeout", "1"]) == 2


def test_main_returns_grader_result(monkeypatch, tmp_path):
    (tmp_path / ".env.example").write_text("X=1\n")
    monkeypatch.setattr(e2e_runner, "ROOT", tmp_path)
    monkeypatch.setattr(e2e_runner, "compose", FakeCompose(ps(e2e_grader=1), up_rc=1))
    assert e2e_runner.main(["--mode", "nominal", "--retries", "0"]) == 1


def test_generated_env_and_compose_use_current_uid(monkeypatch, tmp_path):
    # 1001 is the GitHub-hosted runner. The example file still says 1000.
    (tmp_path / ".env.example").write_text("HOST_UID=1000\nHOST_GID=1000\nKEEP=1\n")
    monkeypatch.delenv("HOST_UID", raising=False)
    monkeypatch.delenv("HOST_GID", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(e2e_runner, "current_ids", lambda: ("1001", "1001"))
    fake = FakeCompose(ps(e2e_grader=0))
    monkeypatch.setattr(e2e_runner, "ROOT", tmp_path)
    monkeypatch.setattr(e2e_runner, "compose", fake)
    assert e2e_runner.main(["--mode", "nominal", "--retries", "0", "--timeout", "1"]) == 0
    text = (tmp_path / ".env").read_text()
    assert text == "HOST_UID=1001\nHOST_GID=1001\nKEEP=1\n"
    up_env = next(env for args, env in zip(fake.calls, fake.envs, strict=True) if args[0] == "up")
    assert up_env["HOST_UID"] == "1001"
    assert up_env["HOST_GID"] == "1001"
    # Off Actions the run directory keeps the process umask. A sibling
    # created here has that mode; 0777 is the CI safety net only.
    sibling = tmp_path / "sibling"
    sibling.mkdir()
    child = next((tmp_path / "artifacts").iterdir())
    assert (child.stat().st_mode & 0o777) == (sibling.stat().st_mode & 0o777)


def test_explicit_host_uid_is_not_replaced(monkeypatch, tmp_path):
    (tmp_path / ".env.example").write_text("HOST_UID=1000\nHOST_GID=1000\n")
    monkeypatch.setenv("HOST_UID", "7")
    monkeypatch.setenv("HOST_GID", "8")
    monkeypatch.setattr(e2e_runner, "current_ids", lambda: ("1001", "1001"))
    fake = FakeCompose(ps(e2e_grader=0))
    monkeypatch.setattr(e2e_runner, "ROOT", tmp_path)
    monkeypatch.setattr(e2e_runner, "compose", fake)
    assert e2e_runner.main(["--mode", "nominal", "--retries", "0", "--timeout", "1"]) == 0
    assert (tmp_path / ".env").read_text().startswith("HOST_UID=7\nHOST_GID=8\n")
    up_env = next(env for args, env in zip(fake.calls, fake.envs, strict=True) if args[0] == "up")
    assert up_env["HOST_UID"] == "7" and up_env["HOST_GID"] == "8"


def test_actions_run_dir_is_owner_writable_only(monkeypatch, tmp_path):
    """CI artifact dirs must not be world-writable; HOST_UID matches the image."""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(e2e_runner, "ROOT", tmp_path)
    monkeypatch.setattr(e2e_runner, "compose", FakeCompose(ps(e2e_grader=0)))
    attempt = e2e_runner.run_attempt("nominal", "nominal", 10, {})
    mode = (tmp_path / "artifacts" / attempt.run_id).stat().st_mode & 0o777
    assert mode == 0o755


def test_rl_land_runs_rl_service_not_fake_rl(monkeypatch, tmp_path):
    (tmp_path / ".env.example").write_text("X=1\n")
    for key in ("MISSION_FINAL_MODE", "PX4_PARAMS_NAME"):
        monkeypatch.delenv(key, raising=False)
    fake = FakeCompose(ps(e2e_grader=0))
    monkeypatch.setattr(e2e_runner, "ROOT", tmp_path)
    monkeypatch.setattr(e2e_runner, "compose", fake)
    assert e2e_runner.main(["--mode", "rl_land", "--retries", "0", "--timeout", "1"]) == 0
    up_args, up_env = next((a, e) for a, e in zip(fake.calls, fake.envs, strict=True) if a[0] == "up")
    assert "fake_rl=0" in up_args
    assert up_env["MISSION_FINAL_MODE"] == "rl_land"
    assert up_env["PX4_PARAMS_NAME"] == "gps_only_fw_rl_land.params"
    assert up_env["E2E_MODE"] == "rl_land"
    assert up_env["E2E_EXPECTED_POLICY_LABEL"] == e2e_runner.expected_baseline_policy_label()


def test_compose_adds_rl_profile_only_for_rl_land(monkeypatch):
    calls: list[list[str]] = []

    def spy(cmd, **kw):  # docker is never run
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(e2e_runner.subprocess, "run", spy)
    e2e_runner.compose("ps", env={"E2E_MODE": "rl_land"})
    e2e_runner.compose("ps", env={"E2E_MODE": "nominal"})
    assert calls[0][:8] == ["docker", "compose", "--profile", "cpu", "--profile", "test", "--profile", "rl"]
    assert "rl" not in calls[1]
