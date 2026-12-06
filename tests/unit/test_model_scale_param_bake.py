"""Pre-tune param bake: √S airspeeds/TECS, ×S placements, loiter unchanged."""

from __future__ import annotations

import math

import pytest

from scripts.model_scale.param_bake import bake_pre_tune_params

pytestmark = pytest.mark.unit

BASE = """\
# base
EKF2_GPS_CTRL 7
NAV_LOITER_RAD 120
FW_LND_ANG 5
NAV_DLL_ACT 0
FW_AIRSPD_MIN ?
FW_AIRSPD_TRIM ?
FW_AIRSPD_MAX ?
"""

STOCK = {
    "FW_AIRSPD_MIN": 10.0,
    "FW_AIRSPD_TRIM": 15.0,
    "FW_AIRSPD_MAX": 20.0,
    "FW_T_CLMB_MAX": 5.0,
    "FW_T_SINK_MAX": 3.5,
    "FW_T_SINK_MIN": 3.0,
    "EKF2_ARSP_THR": 8.0,
    "FW_LND_FLALT": 0.5,
    "FW_LND_FL_TIME": 1.0,
    "CA_ROTOR0_PX": 0.3,
}


def test_bake_at_two_writes_sqrt_s_airspeed_and_tecs():
    text = bake_pre_tune_params(BASE, 2.0, stock=STOCK)
    vals = _values(text)
    root = math.sqrt(2.0)
    assert vals["FW_AIRSPD_MIN"] == pytest.approx(10.0 * root)
    assert vals["FW_AIRSPD_TRIM"] == pytest.approx(15.0 * root)
    assert vals["FW_AIRSPD_MAX"] == pytest.approx(20.0 * root)
    assert vals["FW_T_CLMB_MAX"] == pytest.approx(5.0 * root)
    assert vals["FW_T_SINK_MAX"] == pytest.approx(3.5 * root)
    assert vals["FW_T_SINK_MIN"] == pytest.approx(3.0 * root)
    assert vals["EKF2_ARSP_THR"] == pytest.approx(8.0 * root)
    assert vals["FW_LND_FLALT"] == pytest.approx(1.0)
    assert vals["FW_LND_FL_TIME"] == pytest.approx(1.0 * root)
    assert vals["CA_ROTOR0_PX"] == pytest.approx(0.6)


def test_bake_keeps_loiter_and_gps_only_overrides():
    text = bake_pre_tune_params(BASE, 2.0, stock=STOCK)
    vals = _values(text)
    assert vals["NAV_LOITER_RAD"] == 120.0
    assert vals["FW_LND_ANG"] == 5.0
    assert vals["NAV_DLL_ACT"] == 0.0
    assert vals["EKF2_GPS_CTRL"] == 7.0


def test_bake_at_one_uses_stock_envelope_literals():
    text = bake_pre_tune_params(BASE, 1.0, stock=STOCK)
    vals = _values(text)
    assert vals["FW_AIRSPD_TRIM"] == 15.0
    assert vals["FW_T_CLMB_MAX"] == 5.0
    assert vals["CA_ROTOR0_PX"] == 0.3
    assert "?" not in text


def _values(text: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name, value = line.split()
        out[name] = float(value)
    return out
