"""The px4_sitl ``gz`` wrapper applies world origin and speed once.

px4-rc.gzsim calls both services on every PX4 start. A training reset starts
PX4 again against a Gazebo that is already running. The second call is what
lined up with the GPS horizontal-drift preflight failure.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

_ENTRY = Path(__file__).resolve().parents[2] / "docker" / "px4_sitl" / "entrypoint.sh"


def _wrapper(tmp_path: Path) -> Path:
    text = _ENTRY.read_text(encoding="utf-8")
    body = text.split("cat > /tmp/fwrl_bin/gz << EOF\n", 1)[1].split("\nEOF\n", 1)[0]
    fake = tmp_path / "gz-real"
    fake.write_text('#!/bin/sh\necho "$@" >> "$CALLS"\nexit 0\n', encoding="utf-8")
    fake.chmod(0o755)
    body = body.replace("${GZ_REAL}", str(fake)).replace("\\$", "$")
    path = tmp_path / "gz"
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)
    return path


def test_second_origin_and_physics_calls_are_skipped(tmp_path: Path) -> None:
    wrap = _wrapper(tmp_path)
    calls = tmp_path / "calls"
    env = {**os.environ, "CALLS": str(calls), "FWRL_GZ_STATE_DIR": str(tmp_path)}
    services = [
        "/world/pad/set_spherical_coordinates",
        "/world/pad/set_physics",
        "/world/pad/set_spherical_coordinates",
        "/world/pad/set_physics",
        "/world/pad/scene/info",
    ]
    for service in services:
        subprocess.check_call([str(wrap), "service", "-s", service], env=env)
    text = calls.read_text(encoding="utf-8")
    assert text.count("set_spherical_coordinates") == 1
    assert text.count("set_physics") == 1
    assert "scene/info" in text
