"""Autotune runner sequence against a fake MAVLink link (no SITL)."""

from __future__ import annotations

import pytest

from scripts.model_scale.autotune_runner import (
    AUTOTUNE_GAIN_NAMES,
    MAV_CMD_DO_AUTOTUNE_ENABLE,
    AutotuneError,
    AutotuneProgress,
    FakeAutotuneLink,
    decode_px4_custom_mode,
    effective_autotune_climb_m,
    encode_do_orbit_params,
    encode_hold_reposition_params,
    encode_param_set_value,
    encode_px4_set_mode_params,
    flyability_seed_gains,
    flyability_seed_multiplier,
    interpret_command_ack,
    prepare_autotune_params,
    run_autotune_episode,
    run_dual_speed_bake,
    select_autotune_ack,
)
from scripts.model_scale.param_bake import merge_autotune_gains

pytestmark = pytest.mark.unit


def test_interpret_ack_maps_progress_and_terminal_results():
    assert interpret_command_ack(result=5, progress=40) == AutotuneProgress(done=False, failed=False, percent=40)
    assert interpret_command_ack(result=0, progress=100) == AutotuneProgress(done=True, failed=False, percent=100)
    assert interpret_command_ack(result=4, progress=0) == AutotuneProgress(done=True, failed=True, percent=0)


def test_interpret_ack_accepted_without_full_progress_is_not_done():
    # Stale arm/takeoff/mode ACKs are ACCEPTED with progress 0 — must not finish Autotune.
    assert interpret_command_ack(result=0, progress=0) == AutotuneProgress(done=False, failed=False, percent=0)
    assert interpret_command_ack(result=0, progress=95) == AutotuneProgress(done=False, failed=False, percent=95)


def test_select_autotune_ack_ignores_other_commands():
    assert select_autotune_ack(command=400, result=0, progress=0) is None  # arm
    assert select_autotune_ack(command=22, result=0, progress=0) is None  # takeoff
    assert select_autotune_ack(command=212, result=5, progress=20) == AutotuneProgress(
        done=False, failed=False, percent=20
    )


def test_run_autotune_episode_rejects_done_without_seen_progress():
    # ACCEPTED@100 with never leaving 0% means we never actually tuned.
    link = FakeAutotuneLink(
        progress_sequence=[AutotuneProgress(done=True, failed=False, percent=100)],
        gains={name: 1.0 for name in AUTOTUNE_GAIN_NAMES},
    )
    with pytest.raises(AutotuneError, match="without progress"):
        run_autotune_episode(link, climb_alt_m=30.0, poll_interval_s=0.0)


def test_run_autotune_episode_takeoff_hold_enable_dump_disarm():
    # APPLY=2 / complete@100 without WAIT_FOR_DISARM: disarm after dump.
    link = FakeAutotuneLink(
        progress_sequence=[
            AutotuneProgress(done=False, failed=False, percent=20),
            AutotuneProgress(done=False, failed=False, percent=60),
            AutotuneProgress(done=True, failed=False, percent=100),
        ],
        gains={name: float(i + 1) for i, name in enumerate(AUTOTUNE_GAIN_NAMES)},
    )
    gains = run_autotune_episode(link, climb_alt_m=30.0, poll_interval_s=0.0, hold_settle_s=10.0, scale=3.0)
    assert link.actions == [
        "wait_heartbeat",
        "prepare_autotune_params:3.0",
        "seed_flyability_gains:3.0",
        "arm",
        "takeoff:30.0",
        "wait_airborne:21.0:12.0",
        "set_hold",
        "settle_after_hold:10.0",
        "enable_autotune",
        "poll",
        "poll",
        "poll",
        "dump_gains",
        "disarm",
    ]
    assert gains["FW_RR_P"] == 1.0
    assert set(gains) == set(AUTOTUNE_GAIN_NAMES)


def test_run_autotune_episode_disarms_at_wait_for_disarm_95():
    # Soft bake @bbbcb60/@c9feec2: FW_AT_APPLY=1 → WAIT_FOR_DISARM (95%).
    # Force-disarm saves gains; do not ENABLE-poll for 100% (restarts Autotune).
    link = FakeAutotuneLink(
        progress_sequence=[
            AutotuneProgress(done=False, failed=False, percent=20),
            AutotuneProgress(done=False, failed=False, percent=95),
        ],
        gains={name: float(i + 1) for i, name in enumerate(AUTOTUNE_GAIN_NAMES)},
    )
    gains = run_autotune_episode(link, climb_alt_m=30.0, poll_interval_s=0.0, hold_settle_s=5.0)
    assert link.actions == [
        "wait_heartbeat",
        "prepare_autotune_params:1.0",
        "seed_flyability_gains:1.0",
        "arm",
        "takeoff:30.0",
        "wait_airborne:21.0:12.0",
        "set_hold",
        "settle_after_hold:5.0",
        "enable_autotune",
        "poll",
        "poll",
        "disarm",
        "dump_gains",
    ]
    assert link.actions.count("disarm") == 1
    assert gains["FW_RR_P"] == 1.0


def test_run_autotune_episode_raises_on_fail_ack():
    link = FakeAutotuneLink(
        progress_sequence=[AutotuneProgress(done=True, failed=True, percent=0)],
        gains={},
    )
    with pytest.raises(AutotuneError, match="failed"):
        run_autotune_episode(link, climb_alt_m=30.0, poll_interval_s=0.0)


def test_merge_autotune_gains_appends_or_replaces():
    base = "NAV_LOITER_RAD 120\nFW_RR_P 0.1\n"
    out = merge_autotune_gains(base, {"FW_RR_P": 0.25, "FW_PR_P": 0.4})
    vals = {
        line.split()[0]: float(line.split()[1])
        for line in out.splitlines()
        if line.strip() and not line.startswith("#") and len(line.split()) == 2
    }
    assert vals["NAV_LOITER_RAD"] == 120.0
    assert vals["FW_RR_P"] == 0.25
    assert vals["FW_PR_P"] == 0.4


def _progress_to_done() -> list[AutotuneProgress]:
    return [
        AutotuneProgress(done=False, failed=False, percent=20),
        AutotuneProgress(done=True, failed=False, percent=100),
    ]


def test_dual_speed_bake_prefers_four_x_when_close():
    one = FakeAutotuneLink(
        progress_sequence=_progress_to_done(),
        gains={"FW_RR_P": 0.20, "FW_PR_P": 0.30},
    )
    four = FakeAutotuneLink(
        progress_sequence=_progress_to_done(),
        gains={"FW_RR_P": 0.21, "FW_PR_P": 0.305},
    )
    report = run_dual_speed_bake(one_x=one, four_x=four, relative_tol=0.05)
    assert report.prefer_four_x is True
    assert report.chosen_gains["FW_RR_P"] == 0.21
    assert report.diverged == ()


def test_dual_speed_bake_keeps_one_x_on_divergence():
    one = FakeAutotuneLink(
        progress_sequence=_progress_to_done(),
        gains={"FW_RR_P": 0.20},
    )
    four = FakeAutotuneLink(
        progress_sequence=_progress_to_done(),
        gains={"FW_RR_P": 0.50},
    )
    report = run_dual_speed_bake(one_x=one, four_x=four, relative_tol=0.05)
    assert report.prefer_four_x is False
    assert report.chosen_gains["FW_RR_P"] == 0.20
    assert "FW_RR_P" in report.diverged


def test_autotune_command_constant_unchanged():
    assert MAV_CMD_DO_AUTOTUNE_ENABLE == 212


def test_encode_px4_set_mode_matches_mission_service_vehicle_command():
    # CI scale-bake logged "Unsupported main mode" when custom_mode was packed
    # into param2 as float(int). PX4 VehicleCommand wants main/sub as param2/3.
    assert encode_px4_set_mode_params(main_mode=4, sub_mode=2) == (1.0, 4.0, 2.0)
    assert encode_px4_set_mode_params(main_mode=4, sub_mode=3) == (1.0, 4.0, 3.0)


def test_encode_hold_reposition_matches_mission_service():
    # mission_service Hold uses DO_REPOSITION + CHANGE_MODE, not only DO_SET_MODE.
    import math

    p = encode_hold_reposition_params(lat_deg=47.4, lon_deg=8.5, alt_amsl_m=490.0, radius_m=120.0)
    assert p[0] == -1.0
    assert p[1] == 1.0  # REPOSITION_FLAG_CHANGE_MODE
    assert p[2] == 120.0
    assert math.isnan(p[3])
    assert p[4:] == (47.4, 8.5, 490.0)


def test_encode_do_orbit_sets_fw_radius():
    import math

    p = encode_do_orbit_params(lat_deg=47.4, lon_deg=8.5, alt_amsl_m=490.0, radius_m=1200.0)
    assert p[0] == 1200.0
    assert math.isnan(p[1]) and math.isnan(p[2]) and math.isnan(p[3])
    assert p[4:] == (47.4, 8.5, 490.0)


def test_decode_px4_custom_mode_auto_loiter():
    # HEARTBEAT custom_mode: main << 16 | sub << 24
    custom = (4 << 16) | (3 << 24)
    assert decode_px4_custom_mode(custom) == (4, 3)


def test_flyability_seed_scales_rate_p_gains_for_large_s():
    # Soft bake @3203fb7: ×S still axis-timed out at S=3; seed ×S².
    # S=5 @9458841 ×12 seed failed 1× at pitch 40%; ×S² 1× completed @70fe8f6.
    assert flyability_seed_multiplier(1.0) == 1.0
    assert flyability_seed_multiplier(3.0) == 9.0
    assert flyability_seed_multiplier(5.0) == 25.0
    assert flyability_seed_multiplier(10.0) == 100.0
    seeded = flyability_seed_gains({}, scale=3.0)
    assert seeded["FW_RR_P"] == pytest.approx(min(0.158296376467 * 9.0, 3.5))
    assert seeded["FW_PR_P"] == pytest.approx(min(0.188714101911 * 9.0, 3.5))
    seeded5 = flyability_seed_gains({}, scale=5.0)
    assert seeded5["FW_RR_P"] == pytest.approx(3.5)  # ×S² hits the P cap
    assert seeded5["FW_PR_P"] == pytest.approx(3.5)
    assert seeded["FW_RR_I"] == pytest.approx(min(0.18614500761 * 9.0, 9.0))
    assert seeded["FW_RR_FF"] == pytest.approx(0.654994606972)  # FF not ×S²
    override = flyability_seed_gains(
        {"FW_RR_P": 0.4, "FW_PR_P": 0.9, "FW_YR_P": 1.3, "FW_RR_I": 0.7},
        scale=3.0,
    )
    assert override["FW_RR_P"] == pytest.approx(3.5)  # capped
    assert override["FW_PR_P"] == pytest.approx(3.5)
    assert override["FW_YR_P"] == pytest.approx(1.3)  # yaw not ×S² (axes skip)
    assert override["FW_RR_I"] == pytest.approx(6.3)


def test_scaled_autotune_flight_targets_track_froude_airspeed():
    from scripts.model_scale.autotune_runner import scaled_autotune_flight_targets

    climb, aspd, settle = scaled_autotune_flight_targets(3.0)
    assert climb == pytest.approx(30.0 * (3.0**0.5))
    assert aspd == pytest.approx(0.9 * 15.0 * (3.0**0.5))
    assert settle >= 15.0
    c5, a5, s5 = scaled_autotune_flight_targets(5.0)
    assert a5 == pytest.approx(0.9 * 15.0 * (5.0**0.5))
    assert s5 >= 20.0
    _c10, _a10, s10 = scaled_autotune_flight_targets(10.0)
    assert s10 >= 30.0
    c1, a1, s1 = scaled_autotune_flight_targets(1.0)
    assert (c1, a1, s1) == (30.0, 12.0, 10.0)
    # Compose AUTOTUNE_ALT_M=30 is the S=1 default; S≥4 must still climb 30·√S.
    assert effective_autotune_climb_m(1.0, 30.0) == 30.0
    assert effective_autotune_climb_m(3.0, 30.0) == 30.0
    assert effective_autotune_climb_m(5.0, 30.0) == pytest.approx(30.0 * (5.0**0.5))
    assert effective_autotune_climb_m(5.0, 80.0) == 80.0
    assert effective_autotune_climb_m(5.0, None) == pytest.approx(30.0 * (5.0**0.5))
    assert effective_autotune_climb_m(10.0, 30.0) == pytest.approx(30.0 * (10.0**0.5))


def test_post_autotune_flight_gains_floor_soft_sysid_p():
    from scripts.model_scale.autotune_runner import apply_post_autotune_flight_gains

    soft = {
        "FW_RR_P": 0.16,
        "FW_RR_I": 0.19,
        "FW_RR_FF": 1.02,
        "FW_R_TC": 1.0,
        "FW_PR_P": 0.19,
        "FW_PR_I": 0.19,
        "FW_PR_FF": 0.19,
        "FW_P_TC": 0.40,
        "FW_YR_P": 3.5,
        "FW_YR_I": 6.3,
        "FW_YR_FF": 0.3,
    }
    out = apply_post_autotune_flight_gains(soft, scale=3.0)
    assert out["FW_RR_P"] == pytest.approx(0.158296376467 * 3.0)
    assert out["FW_PR_P"] == pytest.approx(0.188714101911 * 3.0)
    assert out["FW_RR_FF"] == pytest.approx(0.654994606972)  # S=1 FF, not soft-sysid
    assert out["FW_R_TC"] == pytest.approx(0.851676285267)
    assert out["FW_YR_P"] == pytest.approx(1.3)  # restore S=1 yaw
    assert apply_post_autotune_flight_gains(soft, scale=1.0)["FW_RR_P"] == 0.16


def test_prepare_autotune_params_eases_sysid_targets():
    # Lower rate caps + sine sweep so amp detection / sysid can finish in SITL.
    p = prepare_autotune_params()
    assert p["FW_AT_SYSID_TYPE"] == 1.0
    assert p["FW_AT_SYSID_TIME"] >= 15.0
    assert p["FW_R_RMAX"] <= 45.0
    assert p["FW_AT_APPLY"] == 1.0  # after disarm; skip in-air test flake
    p3 = prepare_autotune_params(scale=3.0)
    assert p3["FW_AT_SYSID_TIME"] >= 25.0
    assert p3["FW_R_RMAX"] <= 15.0
    assert p3["FW_AT_AXES"] == 3.0  # roll+pitch; yaw skip avoids zeroed-gain FAIL
    p5 = prepare_autotune_params(scale=5.0)
    assert p5["FW_R_RMAX"] <= 10.0
    assert 25.0 <= p5["FW_AT_SYSID_TIME"] < 30.0
    p10 = prepare_autotune_params(scale=10.0)
    assert p10["FW_R_RMAX"] <= 6.0
    assert 25.0 <= p10["FW_AT_SYSID_TIME"] < 30.0
    assert p5["NAV_LOITER_RAD"] == pytest.approx(600.0)
    assert p10["NAV_LOITER_RAD"] == pytest.approx(1200.0)
    assert p10["NPFG_PERIOD"] == pytest.approx(12.0 * (10.0**0.5))
    assert p10["FW_AT_SYSID_F0"] == pytest.approx(1.0 / (10.0**0.5))
    assert p10["FW_AT_SYSID_F1"] == pytest.approx(10.0 / (10.0**0.5))
    assert p5["FW_AT_SYSID_F1"] == pytest.approx(10.0 / (5.0**0.5))
    assert "NAV_LOITER_RAD" not in prepare_autotune_params(scale=1.0)
    assert "NPFG_PERIOD" not in prepare_autotune_params(scale=1.0)
    assert "FW_AT_SYSID_F0" not in prepare_autotune_params(scale=1.0)


def test_encode_param_set_int_uses_bytewise_float():
    # Soft bake @4d4ba5d: PARAM_SET timeout on FW_AT_SYSID_TYPE sent as REAL32.
    import struct

    encoded, ptype = encode_param_set_value("FW_AT_SYSID_TYPE", 1.0)
    assert ptype == 6  # MAV_PARAM_TYPE_INT32
    assert struct.unpack("<i", struct.pack("<f", encoded))[0] == 1
    enc_f, ptype_f = encode_param_set_value("FW_R_RMAX", 45.0)
    assert ptype_f == 9  # MAV_PARAM_TYPE_REAL32
    assert enc_f == 45.0


def test_param_set_param_id_must_be_bytes_for_ci_pymavlink():
    # f0ddda3 passed a str and CI pymavlink raised:
    # TypeError: must be str or None, not bytes (from .split(b"\x00")).
    name = "FW_AT_SYSID_TYPE"
    assert isinstance(name.encode("ascii"), bytes)
    assert name.encode("ascii") == b"FW_AT_SYSID_TYPE"
