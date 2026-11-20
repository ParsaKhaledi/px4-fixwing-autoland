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

    def __call__(self, *args, env, timeout=None, capture=False):
        self.calls.append(args)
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
