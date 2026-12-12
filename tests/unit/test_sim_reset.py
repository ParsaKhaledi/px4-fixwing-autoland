"""Gazebo model name used by the training reset. No simulator."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

_PATH = Path(__file__).resolve().parents[2] / "docker" / "px4_sitl" / "sim_reset.py"


def _mod():
    spec = importlib.util.spec_from_file_location("sim_reset_under_test", _PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_spawn_name_matches_px4_v118_gzsim():
    """px4-rc.gzsim: MODEL_NAME=${PX4_SIM_MODEL#*gz_}_${instance}."""
    mod = _mod()
    assert mod.gazebo_model_name("gz_rc_cessna") == "rc_cessna_0"
    assert mod.gazebo_model_name("gz_rc_cessna", "2") == "rc_cessna_2"
    assert mod.gazebo_model_name("rc_cessna") == "rc_cessna_0"


def test_authorize_reset_line_requires_token_when_configured():
    """Unauthenticated RESET must not run when SIM_RESET_TOKEN is set."""
    mod = _mod()
    assert mod.authorize_reset_line("RESET", "") is True
    assert mod.authorize_reset_line("RESET", "secret") is False
    assert mod.authorize_reset_line("RESET secret", "secret") is True
    assert mod.authorize_reset_line("RESET other", "secret") is False
    assert mod.authorize_reset_line("SHUTDOWN", "secret") is False


def test_explicit_model_name_is_not_rewritten():
    mod = _mod()
    assert mod.gazebo_model_name("gz_rc_cessna", explicit="kept_name") == "kept_name"


def test_empty_model_is_rejected():
    mod = _mod()
    with pytest.raises(RuntimeError):
        mod.gazebo_model_name("gz_")


def test_spawn_name_ignores_attach_name(monkeypatch):
    """The create path is ``rc_cessna_<instance>``, even if an attach name is set."""
    mod = _mod()
    monkeypatch.setenv("PX4_SIM_MODEL", "gz_rc_cessna")
    monkeypatch.setenv("PX4_INSTANCE", "0")
    monkeypatch.setenv("PX4_GZ_MODEL_NAME", "left_at_touchdown")
    assert mod._spawn_name() == "rc_cessna_0"


def test_next_spawn_name_bumps_the_instance_suffix():
    mod = _mod()
    assert mod.next_spawn_name("rc_cessna_0") == "rc_cessna_1"
    assert mod.next_spawn_name("rc_cessna_9") == "rc_cessna_10"
    assert mod.next_spawn_name("plain") == "plain_1"


def test_current_spawn_name_reads_the_file(monkeypatch, tmp_path: Path):
    mod = _mod()
    spawn = tmp_path / "spawn"
    monkeypatch.setenv("FWRL_SPAWN_NAME_FILE", str(spawn))
    monkeypatch.setenv("PX4_SIM_MODEL", "gz_rc_cessna")
    assert mod.current_spawn_name() == "rc_cessna_0"
    spawn.write_text("rc_cessna_1\n", encoding="utf-8")
    assert mod.current_spawn_name() == "rc_cessna_1"


class _Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def monotonic(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.t += dt


def _install_gz(monkeypatch, mod, replies: list[str], spawn_file: Path | None = None):
    """Script ``gz model --list`` and the remove service. ``replies`` is list stdout, in order."""
    if spawn_file is not None:
        monkeypatch.setenv("FWRL_SPAWN_NAME_FILE", str(spawn_file))
    clock = _Clock()
    monkeypatch.setattr(mod.time, "monotonic", clock.monotonic)
    monkeypatch.setattr(mod.time, "sleep", clock.sleep)
    calls = {"remove": 0, "list": 0}

    def fake_run(cmd, **_kwargs):
        class Proc:
            returncode = 0
            stdout = ""
            stderr = ""

        argv = list(cmd)
        proc = Proc()
        if argv == ["gz", "model", "--list"]:
            calls["list"] += 1
            idx = min(calls["list"] - 1, len(replies) - 1)
            proc.stdout = replies[idx]
            return proc
        if "service" in argv and any(part.endswith("/remove") for part in argv):
            calls["remove"] += 1
            proc.stdout = "data: true\n"
            return proc
        raise AssertionError(argv)

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    return calls


_LIST_WITH = "Available models:\n    - ground_plane\n    - rc_cessna_0\n"
_LIST_WITHOUT = "Available models:\n    - ground_plane\n    - landing_pad\n"


def test_remove_fails_when_model_stays_listed(monkeypatch, tmp_path: Path):
    mod = _mod()
    spawn = tmp_path / "spawn"
    calls = _install_gz(monkeypatch, mod, [_LIST_WITH], spawn)
    with pytest.raises(RuntimeError, match="rc_cessna_0 still present"):
        mod._remove_spawned("pad")
    assert calls["remove"] == 3
    assert calls["list"] >= 3
    assert not spawn.exists()


def test_remove_ok_once_the_list_drops_the_model(monkeypatch, tmp_path: Path):
    mod = _mod()
    spawn = tmp_path / "spawn"
    calls = _install_gz(monkeypatch, mod, [_LIST_WITH, _LIST_WITHOUT], spawn)
    mod._remove_spawned("pad")
    assert calls["remove"] == 1
    assert calls["list"] == 2
    assert spawn.read_text(encoding="utf-8").strip() == "rc_cessna_1"


def test_second_reset_deletes_the_bumped_name(monkeypatch, tmp_path: Path):
    mod = _mod()
    spawn = tmp_path / "spawn"
    spawn.write_text("rc_cessna_1\n", encoding="utf-8")
    listed = "Available models:\n    - ground_plane\n    - rc_cessna_1\n"
    gone = "Available models:\n    - ground_plane\n    - landing_pad\n"
    calls = _install_gz(monkeypatch, mod, [listed, gone], spawn)
    mod._remove_spawned("pad")
    assert calls["remove"] == 1
    assert spawn.read_text(encoding="utf-8").strip() == "rc_cessna_2"


def test_empty_model_list_is_not_treated_as_gone(monkeypatch, tmp_path: Path):
    mod = _mod()
    spawn = tmp_path / "spawn"
    _install_gz(monkeypatch, mod, [""], spawn)
    with pytest.raises(RuntimeError, match="still present"):
        mod._remove_spawned("pad")
    assert not spawn.exists()


def test_verbose_discovery_noise_does_not_hide_or_invent_the_model(monkeypatch, tmp_path: Path):
    """GZ_VERBOSE writes topic lines that mention the cessna before the list."""
    mod = _mod()
    noise = (
        "Topic: [@/fwrl@/model/rc_cessna_0/command/motor_speed]\n"
        "Requesting state for world [pad]...\n"
        "Available models:\n"
        "    - ground_plane\n"
        "    - rc_cessna_0\n"
    )
    spawn = tmp_path / "spawn"
    _install_gz(monkeypatch, mod, [noise], spawn)
    with pytest.raises(RuntimeError, match="still present"):
        mod._remove_spawned("pad")
    assert not spawn.exists()
    gone = noise.replace("    - rc_cessna_0\n", "")
    _install_gz(monkeypatch, mod, [gone], spawn)
    mod._remove_spawned("pad")
    assert spawn.read_text(encoding="utf-8").strip() == "rc_cessna_1"
