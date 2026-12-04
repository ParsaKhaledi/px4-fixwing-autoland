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


def test_explicit_model_name_is_not_rewritten():
    mod = _mod()
    assert mod.gazebo_model_name("gz_rc_cessna", explicit="kept_name") == "kept_name"


def test_empty_model_is_rejected():
    mod = _mod()
    with pytest.raises(RuntimeError):
        mod.gazebo_model_name("gz_")
