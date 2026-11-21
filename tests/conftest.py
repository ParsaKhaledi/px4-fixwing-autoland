"""Shared pytest fixtures. Paths come from pyproject's ``pythonpath`` setting."""

from __future__ import annotations

from pathlib import Path

import pytest

from mission_service.config import MissionConfig, load_config

ROOT = Path(__file__).resolve().parents[1]
MISSION_YAML = ROOT / "src" / "mission_service" / "config" / "mission.yaml"


@pytest.fixture
def cfg() -> MissionConfig:
    """The shipped mission.yaml, without env overrides."""
    return load_config(MISSION_YAML, env={})


@pytest.fixture
def root() -> Path:
    return ROOT
