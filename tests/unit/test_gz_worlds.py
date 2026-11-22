"""World files under includes/gz stay local and match their file names.

A remote <uri> would make Gazebo fetch at runtime. PX4 names the running
world from the file stem (px4-rc.gzsim), so <world name> must equal that stem.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
WORLDS = ROOT / "includes" / "gz"


def world_files() -> list[Path]:
    """Every SDF world this repo ships."""
    found = sorted(WORLDS.glob("*.sdf"))
    assert found, f"no worlds in {WORLDS}"
    return found


def test_world_name_matches_file_stem() -> None:
    for path in world_files():
        root = ET.parse(path).getroot()
        worlds = [el for el in root.iter("world") if el.get("name")]
        assert len(worlds) == 1, path
        assert worlds[0].get("name") == path.stem, path


def test_no_remote_uris() -> None:
    for path in world_files():
        root = ET.parse(path).getroot()
        for uri in root.iter("uri"):
            text = (uri.text or "").strip()
            assert not text.lower().startswith("http"), f"{path} has remote uri {text}"
