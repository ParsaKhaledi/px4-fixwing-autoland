"""PX4 params file: parsing, read-back comparison, GPS-only content, consistency."""

import pytest

from mission_service.px4_params import (
    ParamsFileError,
    compare_readback,
    consistency_problems,
    load_params_file,
    parse_params_text,
    resolve_params_file,
)

pytestmark = pytest.mark.unit


def test_parse_with_comments_and_readback_only():
    specs = parse_params_text("# c\nEKF2_GPS_CTRL 7  # gnss\n\nFW_AIRSPD_MIN ?\n")
    assert [(s.name, s.value) for s in specs] == [("EKF2_GPS_CTRL", 7.0), ("FW_AIRSPD_MIN", None)]
    assert specs[1].readback_only


@pytest.mark.parametrize(
    "text,needle",
    [
        ("EKF2_GPS_CTRL", "expected 'NAME VALUE'"),
        ("ekf2_gps_ctrl 7", "invalid PX4 param name"),
        ("A_VERY_LONG_PARAM_NAME 1", "invalid PX4 param name"),
        ("EKF2_GPS_CTRL 7\nEKF2_GPS_CTRL 3", "duplicate"),
        ("EKF2_GPS_CTRL seven", "not a number"),
        ("EKF2_GPS_CTRL nan", "not finite"),
    ],
)
def test_parse_errors(text, needle):
    with pytest.raises(ParamsFileError, match=needle):
        parse_params_text(text)


@pytest.mark.parametrize("name", ["gps_only_fw.params", "gps_only_fw_strict.params"])
def test_shipped_params_are_gps_only(root, name):
    specs = {s.name: s.value for s in load_params_file(root / "includes/px4_params" / name)}
    assert specs["EKF2_GPS_CTRL"] == 7  # lat/lon + alt + 3D velocity
    assert specs["EKF2_HGT_REF"] == 1  # GPS height reference
    for aiding in ("EKF2_EV_CTRL", "EKF2_OF_CTRL", "EKF2_RNG_CTRL", "EKF2_AGP0_CTRL", "EKF2_DRAG_CTRL"):
        assert specs[aiding] == 0, aiding
    assert specs["COM_ARM_WO_GPS"] == 0
    assert specs["RTL_TYPE"] == 1 and specs["MIS_TKO_LAND_REQ"] == 2
    # No rangefinder: terrain-relative landing and its abort bits stay off.
    assert specs["FW_LND_USETER"] == 0 and specs["FW_LND_ABORT"] == 0
    assert specs["COM_RC_IN_MODE"] == 4 and specs["NAV_DLL_ACT"] == 0
    assert specs["MAN_OVERRIDE_SPD"] == -1
    assert "FW_AIRSPD_MIN" in specs and specs["FW_AIRSPD_MIN"] is None


def test_strict_variant_drops_baro_mag_airspeed(root):
    specs = {s.name: s.value for s in load_params_file(root / "includes/px4_params/gps_only_fw_strict.params")}
    assert specs["EKF2_BARO_CTRL"] == 0 and specs["EKF2_MAG_TYPE"] == 5 and specs["EKF2_ARSP_THR"] == 0


def test_params_loiter_radius_matches_mission_yaml(root, cfg):
    specs = {s.name: s.value for s in load_params_file(root / "includes/px4_params/gps_only_fw.params")}
    assert specs["NAV_LOITER_RAD"] == cfg.loiter.radius_m
    assert specs["FW_LND_ANG"] == cfg.landing_target.glide_slope_deg


def test_compare_readback():
    specs = parse_params_text("A_1 7\nB_2 0.5\nC_3 ?\nD_4 1")
    res = compare_readback(specs, {"A_1": 7.0, "B_2": 0.50001, "C_3": 12.0, "D_4": None})
    assert not res.ok
    assert res.mismatches == {"D_4": (1.0, None)}
    res2 = compare_readback(specs, {"A_1": 3.0, "B_2": 0.5, "C_3": 1.0, "D_4": 1.0})
    assert res2.mismatches == {"A_1": (7.0, 3.0)}
    assert compare_readback(specs, {"A_1": 7, "B_2": 0.5, "C_3": 0, "D_4": 1}).ok


def test_consistency_problems():
    vals = {"NAV_LOITER_RAD": 80.0, "FW_AIRSPD_MIN": 10.0, "FW_AIRSPD_MAX": 20.0}
    probs = consistency_problems(vals, loiter_radius_m=120.0, eas_min=9.0, eas_max=22.0)
    assert len(probs) == 3
    assert (
        consistency_problems({"NAV_LOITER_RAD": 120.0, "FW_AIRSPD_MIN": 10.0, "FW_AIRSPD_MAX": 20.0}, 120.0, 12.0, 20.0)
        == []
    )


def test_rl_land_params_equal_default_except_disarm(root):
    # The rl_land file is a copy of the default with one change. Keep them in sync.
    from mission_service.px4_params import load_params_file

    base = {s.name: s.value for s in load_params_file(root / "includes" / "px4_params" / "gps_only_fw.params")}
    rl = {s.name: s.value for s in load_params_file(root / "includes" / "px4_params" / "gps_only_fw_rl_land.params")}
    assert rl["COM_DISARM_LAND"] == -1.0
    assert {k: v for k, v in rl.items() if k != "COM_DISARM_LAND"} == {
        k: v for k, v in base.items() if k != "COM_DISARM_LAND"
    }


def test_resolve_params_file_selects_baked_when_scaled():
    stock = "/px4_params/gps_only_fw.params"
    assert resolve_params_file(stock, model_scale=1.0) == stock
    assert resolve_params_file(stock, model_scale="5") == "/px4_params/baked/s5.params"
    assert resolve_params_file(stock, model_scale=3) == "/px4_params/baked/s3.params"
    # Explicit Autotune / rl_land names stay put.
    assert resolve_params_file("/px4_params/baked/s5.params", model_scale=5) == "/px4_params/baked/s5.params"
    assert (
        resolve_params_file("/px4_params/gps_only_fw_rl_land.params", model_scale=5)
        == "/px4_params/gps_only_fw_rl_land.params"
    )
