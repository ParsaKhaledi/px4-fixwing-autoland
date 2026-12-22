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
    "FW_LND_FL_SINK": 0.25,
    "CA_ROTOR0_PX": 0.3,
    "FW_WING_SPAN": 1.0,
    "FW_WING_HEIGHT": 0.5,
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
    assert vals["FW_LND_FL_SINK"] == pytest.approx(0.25 * root)
    assert vals["CA_ROTOR0_PX"] == pytest.approx(0.6)
    assert vals["FW_WING_SPAN"] == pytest.approx(2.0)
    assert vals["FW_WING_HEIGHT"] == pytest.approx(1.0)
    assert vals["FW_LND_THRTC_SC"] == pytest.approx(0.2)
    assert vals["FW_T_THR_LOW_HGT"] == pytest.approx(40.0)
    assert vals["FW_T_ALT_TC"] == pytest.approx(2.0)
    assert vals["FW_T_SINK_R_SP"] == pytest.approx(max(2.0, 15.0 * root * math.sin(math.radians(5.0))))
    assert vals["LNDFW_AIRSPD_MAX"] == pytest.approx(6.0 * root)
    assert vals["LNDFW_VEL_XY_MAX"] == pytest.approx(5.0 * root)
    assert vals["LNDFW_VEL_Z_MAX"] == pytest.approx(1.0 * root)


def test_bake_keeps_loiter_and_gps_only_overrides():
    text = bake_pre_tune_params(BASE, 2.0, stock=STOCK)
    vals = _values(text)
    assert vals["NAV_LOITER_RAD"] == 120.0
    assert vals["FW_LND_ANG"] == 5.0
    assert vals["NAV_DLL_ACT"] == 0.0
    assert vals["EKF2_GPS_CTRL"] == 7.0


def test_rebake_keeps_live_rate_gains(tmp_path, root):
    from scripts.model_scale.bake import main as bake_main

    params_dir = tmp_path / "baked"
    model_dir = tmp_path / "models"
    params_dir.mkdir()
    live = params_dir / "s3.params"
    live.write_text("FW_RR_P 0.474889129401\nFW_AIRSPD_TRIM 1\n", encoding="utf-8")
    (params_dir / "s3.gains.provenance.json").write_text('{"rate_gains_status": "live_dual_speed"}\n', encoding="utf-8")
    rc = bake_main(
        [
            "--scale",
            "3",
            "--sdf-in",
            str(root / "includes/gz/models/rc_cessna/model.sdf"),
            "--base-params",
            str(root / "includes/px4_params/gps_only_fw.params"),
            "--model-out",
            str(model_dir),
            "--params-out-dir",
            str(params_dir),
        ]
    )
    assert rc == 0
    vals = _values(live.read_text(encoding="utf-8"))
    assert vals["FW_RR_P"] == pytest.approx(0.474889129401)
    assert vals["FW_AIRSPD_TRIM"] == pytest.approx(15.0 * (3.0**0.5))


def test_bake_at_one_uses_stock_envelope_literals():
    text = bake_pre_tune_params(BASE, 1.0, stock=STOCK)
    vals = _values(text)
    assert vals["FW_AIRSPD_TRIM"] == 15.0
    assert vals["FW_T_CLMB_MAX"] == 5.0
    assert vals["CA_ROTOR0_PX"] == 0.3
    assert "FW_LND_THRTC_SC" not in vals
    assert "FW_T_THR_LOW_HGT" not in vals
    assert "FW_T_ALT_TC" not in vals
    assert "FW_T_SINK_R_SP" not in vals
    assert "LNDFW_AIRSPD_MAX" not in vals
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
