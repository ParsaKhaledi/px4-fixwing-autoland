"""Static T/W sanity check for Shape B SDF bake."""

from __future__ import annotations

import math
import re

import pytest

from scripts.model_scale.sdf import scale_sdf_text
from scripts.model_scale.tw_check import TwCheckError, assert_tw_ok, check_tw_preserved

pytestmark = pytest.mark.unit

MINI = """\
<?xml version="1.0"?>
<sdf version='1.9'>
  <model name='rc_cessna'>
    <link name='base_link'>
      <inertial><mass>1.5</mass></inertial>
    </link>
    <plugin name='motor'><motorConstant>1.2e-05</motorConstant></plugin>
  </model>
</sdf>
"""


def test_tw_ok_when_mass_and_motor_both_scale_s3():
    scaled = scale_sdf_text(MINI, 2.0)
    result = check_tw_preserved(MINI, scaled, 2.0)
    assert result.ok
    assert result.mass_ratio == pytest.approx(8.0)
    assert result.motor_ratio == pytest.approx(8.0)
    assert result.tw_ratio == pytest.approx(1.0)


def test_tw_fails_when_motor_left_stock():
    # Keep mass ×S³ but force motorConstant back to stock.
    scaled = re.sub(
        r"<motorConstant>[^<]+</motorConstant>",
        "<motorConstant>1.2e-05</motorConstant>",
        scale_sdf_text(MINI, 2.0),
        count=1,
    )
    result = check_tw_preserved(MINI, scaled, 2.0)
    assert not result.ok
    with pytest.raises(TwCheckError, match="T/W"):
        assert_tw_ok(MINI, scaled, 2.0)


def test_tw_at_s_max():
    scaled = scale_sdf_text(MINI, 10.0)
    result = assert_tw_ok(MINI, scaled, 10.0)
    assert result.mass_ratio == pytest.approx(math.pow(10.0, 3))
