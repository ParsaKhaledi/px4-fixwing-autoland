"""SDF scaler: geometric similarity transforms on a minimal rc_cessna-like snippet."""

from __future__ import annotations

import math
from xml.etree import ElementTree as ET

import pytest

from scripts.model_scale.sdf import scale_sdf_text

pytestmark = pytest.mark.unit

MINI_SDF = """\
<?xml version="1.0"?>
<sdf version='1.9'>
  <model name='rc_cessna'>
    <pose>0 0 0.246 0 0 0</pose>
    <link name='base_link'>
      <inertial>
        <pose>0 0 0 0 0 0</pose>
        <mass>1.5</mass>
        <inertia>
          <ixx>0.197563</ixx>
          <ixy>0</ixy>
          <ixz>0</ixz>
          <iyy>0.1458929</iyy>
          <iyz>0</iyz>
          <izz>0.1477</izz>
        </inertia>
      </inertial>
      <collision name='wings_collision'>
        <pose>-0.01 0 0.07 0 0 0</pose>
        <geometry>
          <box>
            <size>0.1 1.0 0.01</size>
          </box>
        </geometry>
        <surface>
          <contact>
            <ode>
              <max_vel>10</max_vel>
              <min_depth>0.01</min_depth>
            </ode>
          </contact>
        </surface>
      </collision>
      <visual name='base_link_visual'>
        <geometry>
          <mesh>
            <scale>0.1 0.1 0.1</scale>
            <uri>model://rc_cessna/meshes/body.dae</uri>
          </mesh>
        </geometry>
      </visual>
    </link>
    <plugin filename="gz-sim-lift-drag-system" name="gz::sim::systems::LiftDrag">
      <cp>-0.05 0.45 0.05</cp>
      <area>0.6</area>
      <air_density>1.2041</air_density>
      <cla>4.752798721</cla>
    </plugin>
    <plugin filename="gz-sim-multicopter-motor-model-system"
      name="gz::sim::systems::MulticopterMotorModel">
      <motorConstant>1.2e-05</motorConstant>
      <maxRotVelocity>1000</maxRotVelocity>
    </plugin>
  </model>
</sdf>
"""


def _text(root: ET.Element, path: str) -> str:
    node = root.find(path)
    assert node is not None and node.text is not None
    return node.text.strip()


def test_scale_two_scales_mass_inertia_area_and_lengths():
    out = scale_sdf_text(MINI_SDF, 2.0)
    root = ET.fromstring(out)
    assert float(_text(root, ".//mass")) == pytest.approx(1.5 * 8.0)
    assert float(_text(root, ".//ixx")) == pytest.approx(0.197563 * 32.0)
    assert float(_text(root, ".//area")) == pytest.approx(0.6 * 4.0)
    assert float(_text(root, ".//cla")) == pytest.approx(4.752798721)
    assert float(_text(root, ".//air_density")) == pytest.approx(1.2041)
    size = _text(root, ".//size").split()
    assert [float(x) for x in size] == pytest.approx([0.2, 2.0, 0.02])
    pose = _text(root, ".//collision/pose").split()
    assert [float(x) for x in pose[:3]] == pytest.approx([-0.02, 0.0, 0.14])
    mesh = _text(root, ".//mesh/scale").split()
    assert [float(x) for x in mesh] == pytest.approx([0.2, 0.2, 0.2])
    cp = _text(root, ".//cp").split()
    assert [float(x) for x in cp] == pytest.approx([-0.1, 0.9, 0.1])
    assert float(_text(root, ".//max_vel")) == pytest.approx(10.0 * math.sqrt(2.0))
    assert float(_text(root, ".//min_depth")) == pytest.approx(0.02)


def test_motor_constant_scales_with_thrust_law_max_rot_unchanged():
    out = scale_sdf_text(MINI_SDF, 2.0)
    root = ET.fromstring(out)
    # Thrust ∝ motorConstant * ω²; keep ω max, so motorConstant × S³.
    assert float(_text(root, ".//motorConstant")) == pytest.approx(1.2e-05 * 8.0)
    assert float(_text(root, ".//maxRotVelocity")) == pytest.approx(1000.0)


def test_scale_one_is_identity_for_numeric_fields():
    out = scale_sdf_text(MINI_SDF, 1.0)
    root = ET.fromstring(out)
    assert float(_text(root, ".//mass")) == pytest.approx(1.5)
    assert float(_text(root, ".//area")) == pytest.approx(0.6)
    assert float(_text(root, ".//motorConstant")) == pytest.approx(1.2e-05)


def test_stock_model_sdf_scales_without_error(root):
    text = (root / "includes/gz/models/rc_cessna/model.sdf").read_text(encoding="utf-8")
    out = scale_sdf_text(text, 2.0)
    root_el = ET.fromstring(out)
    assert float(_text(root_el, ".//mass")) == pytest.approx(12.0)
    assert float(_text(root_el, ".//area")) == pytest.approx(2.4)
    assert float(_text(root_el, ".//max_vel")) == pytest.approx(10.0 * math.sqrt(2.0))
    assert float(_text(root_el, ".//min_depth")) == pytest.approx(0.02)
    axes = [el.text.strip() for el in root_el.iter() if el.tag.endswith("xyz") and el.text]
    assert axes
    assert all(text in {"0 1 0", "0 0 1"} for text in axes)
