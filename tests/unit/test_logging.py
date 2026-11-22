"""Structured logging: JSON/kv format, run id, toggles, per-module levels, artifacts."""

import json
import logging

import pytest

from mission_service.logging_setup import event, get_logger, make_run_id, setup_logging

pytestmark = pytest.mark.unit


def lines(capsys):
    return [line for line in capsys.readouterr().out.splitlines() if line.strip()]


def test_json_lines_carry_context(capsys, tmp_path):
    run_id, log_file = setup_logging("mission_service", {"RUN_ID": "r1", "ARTIFACTS_DIR": str(tmp_path)})
    event(get_logger("state_machine"), "state_transition", from_state="A", to_state="B")
    rec = json.loads(lines(capsys)[-1])
    assert rec["run_id"] == "r1" and rec["service"] == "mission_service"
    assert rec["module"] == "state_machine" and rec["to_state"] == "B" and rec["level"] == "INFO"
    assert run_id == "r1" and log_file == tmp_path / "r1" / "mission_service.log"
    assert log_file is not None
    assert "state_transition" in log_file.read_text()


def test_kv_format(capsys):
    setup_logging("svc", {"RUN_ID": "r2", "LOG_FORMAT": "kv"})
    event(get_logger("rl_gate"), "rl_command", accepted=False, reason="STALE")
    out = lines(capsys)[-1]
    assert 'reason="STALE"' in out and "run_id=r2" in out and "module=rl_gate" in out


def test_module_toggle_and_level(capsys):
    setup_logging("svc", {"RUN_ID": "r3", "LOG_MODULES_OFF": "rl_gate", "LOG_LEVEL": "WARNING"})
    event(get_logger("rl_gate"), "silenced", level=logging.ERROR)
    event(get_logger("state_machine"), "too_low")
    event(get_logger("state_machine"), "shown", level=logging.WARNING)
    out = "\n".join(lines(capsys))
    assert "silenced" not in out and "too_low" not in out and "shown" in out


def test_per_module_debug(capsys):
    setup_logging("svc", {"RUN_ID": "r4", "LOG_LEVEL": "INFO", "LOG_LEVEL_STATE_MACHINE": "DEBUG"})
    event(get_logger("state_machine"), "sm_debug", level=logging.DEBUG)
    event(get_logger("rl_gate"), "gate_debug", level=logging.DEBUG)
    out = "\n".join(lines(capsys))
    assert "sm_debug" in out and "gate_debug" not in out


def test_setup_is_idempotent(capsys):
    setup_logging("svc", {"RUN_ID": "r5"})
    setup_logging("svc", {"RUN_ID": "r5"})
    event(get_logger("x"), "once")
    assert sum("once" in line for line in lines(capsys)) == 1


def test_bad_level_falls_back_and_generated_run_id(capsys):
    run_id, _ = setup_logging("svc", {"LOG_LEVEL": "LOUD"})
    assert len(run_id) > 10
    assert make_run_id() != make_run_id()


def test_unwritable_artifact_dir_warns_and_continues(capsys, tmp_path):
    # The CI failure: the run directory exists, but this uid cannot create the log.
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    blocked.chmod(0o555)
    try:
        run_id, log_file = setup_logging("mission_service", {"RUN_ID": "blocked", "ARTIFACTS_DIR": str(tmp_path)})
        assert run_id == "blocked" and log_file is None
        event(get_logger("state_machine"), "still_logged")
        captured = capsys.readouterr()
        assert "fwrl warning" in captured.err and "Permission denied" in captured.err
        assert "still_logged" in captured.out
    finally:
        blocked.chmod(0o755)
