"""Autotune compose-service CLI / env contract (no SITL)."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.model_scale.service import (
    DEFAULT_MAVLINK_URL,
    ServiceConfig,
    parse_service_argv,
    write_gains_json,
)

pytestmark = pytest.mark.unit


def test_parse_defaults_use_compose_mavlink_url_and_scale_one(monkeypatch):
    monkeypatch.delenv("MODEL_SCALE", raising=False)
    monkeypatch.delenv("AUTOTUNE_MAVLINK_URL", raising=False)
    monkeypatch.delenv("AUTOTUNE_ALT_M", raising=False)
    cfg = parse_service_argv([])
    assert isinstance(cfg, ServiceConfig)
    assert cfg.scale == 1.0
    assert cfg.url == DEFAULT_MAVLINK_URL
    assert cfg.climb_alt_m == 30.0
    assert cfg.merge_into is None
    assert cfg.out_path.name.endswith(".json")


def test_parse_honours_cli_and_env(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("MODEL_SCALE", "2.5")
    monkeypatch.setenv("AUTOTUNE_MAVLINK_URL", "udpout:px4_sitl:14580")
    monkeypatch.setenv("AUTOTUNE_ALT_M", "40")
    out = tmp_path / "gains.json"
    merge = tmp_path / "s2.params"
    merge.write_text("NAV_LOITER_RAD 120\n", encoding="utf-8")
    cfg = parse_service_argv(
        ["--out", str(out), "--merge-into", str(merge), "--timeout", "120"],
    )
    assert cfg.scale == 2.5
    assert cfg.url == "udpout:px4_sitl:14580"
    assert cfg.climb_alt_m == 40.0
    assert cfg.timeout_s == 120.0
    assert cfg.out_path == out
    assert cfg.merge_into == merge


def test_cli_overrides_env_scale(monkeypatch):
    monkeypatch.setenv("MODEL_SCALE", "3")
    cfg = parse_service_argv(["--scale", "1.5"])
    assert cfg.scale == 1.5


def test_write_gains_json_round_trip(tmp_path: Path):
    path = tmp_path / "g.json"
    write_gains_json(path, {"FW_RR_P": 0.2, "FW_PR_P": 0.3})
    text = path.read_text(encoding="utf-8")
    assert '"FW_PR_P": 0.3' in text
    assert '"FW_RR_P": 0.2' in text
