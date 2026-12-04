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


def _model(path: Path, name: str) -> ET.Element:
    root = ET.parse(path).getroot()
    for model in root.iter("model"):
        if model.get("name") == name:
            return model
    raise AssertionError(f"{path} has no model {name}")


def _pose_xyz(model: ET.Element) -> tuple[float, float, float]:
    text = (model.findtext("pose") or "").split()
    assert len(text) >= 3, model.get("name")
    return float(text[0]), float(text[1]), float(text[2])


def _box_size(model: ET.Element) -> tuple[float, float, float]:
    size = model.find(".//box/size")
    assert size is not None and size.text, model.get("name")
    parts = size.text.split()
    return float(parts[0]), float(parts[1]), float(parts[2])


def test_pad_sits_on_the_short_touchdown() -> None:
    from mission_service.config import load_config
    from mission_service.landing_pattern import short_touchdown_east_m

    cfg = load_config(ROOT / "src/mission_service/config/mission.yaml", env={})
    east = short_touchdown_east_m(cfg.short, cfg.landing_target.glide_slope_deg)
    pad = _model(WORLDS / "pad.sdf", "landing_pad")
    bound = _model(WORLDS / "pad.sdf", "landing_bound")
    px, py, _pz = _pose_xyz(pad)
    bx, by, bz = _pose_xyz(bound)
    assert px == pytest.approx(east, abs=2.0)
    assert py == pytest.approx(0.0, abs=1.0)
    assert bx == pytest.approx(px, abs=1.0) and by == pytest.approx(py, abs=1.0)
    pw, ph, _ = _box_size(pad)
    bw, bh, _ = _box_size(bound)
    assert pw < 400.0
    # 15 m outside the pad on every side.
    assert bw >= pw + 30.0 - 0.5
    assert bh >= ph + 30.0 - 0.5
    assert bz < _pz


def test_demo_has_two_runways_on_the_plan_axes() -> None:
    root = ET.parse(WORLDS / "demo.sdf").getroot()
    names: list[str] = []
    for model in root.iter("model"):
        name = model.get("name")
        if name and "runway" in name:
            names.append(name)
    assert names == ["takeoff_runway", "landing_runway"]
    takeoff = _model(WORLDS / "demo.sdf", "takeoff_runway")
    landing = _model(WORLDS / "demo.sdf", "landing_runway")
    tw, th, _ = _box_size(takeoff)
    lw, lh, _ = _box_size(landing)
    tx, _ty, tz = _pose_xyz(takeoff)
    lx, ly, lz = _pose_xyz(landing)
    # Takeoff strip runs north (Gazebo +Y). Landing strip runs east (+X).
    assert th > tw and tx == pytest.approx(0.0, abs=1.0)
    assert lw > lh and ly == pytest.approx(0.0, abs=1.0)
    # The crossing near the origin is raised so the decks do not z-fight.
    assert lz > tz
