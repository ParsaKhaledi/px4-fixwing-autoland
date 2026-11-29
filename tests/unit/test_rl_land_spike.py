"""The SITL spike records measurements and refuses to invent them."""

import math

import pytest

from scripts.rl_land_spike import (
    EXPERIMENTS,
    main,
    not_executed_report,
    pitch_dt_s,
    pitch_rad_from_quaternion,
    publish_period_s,
    reduce_samples,
    render_markdown,
    sim_clock_summary,
    speed_factor_schedule,
    ulog_contains_groundtruth,
)

pytestmark = pytest.mark.unit


def test_not_executed_report_has_no_measurements():
    report = not_executed_report("no ros")
    assert report["status"] == "not_executed"
    for name in EXPERIMENTS:
        assert report["experiments"][name]["measurements"] is None
    text = render_markdown(report)
    assert "not measured" in text
    assert "not_executed" in text
    # A coast figure must not appear when nothing was flown.
    assert "coast_distance_m" not in text


def test_main_exits_2_when_ros_is_missing(monkeypatch, capsys):
    monkeypatch.setattr("scripts.rl_land_spike.ros_imports_ok", lambda: (False, "rclpy: missing"))
    assert main([]) == 2
    captured = capsys.readouterr().out
    assert "not_executed" in captured
    assert "null" in captured


def test_publish_period_stays_inside_the_offboard_timeout():
    # 20 Hz floor at realtime, and 0.2 s of sim time at factor 4 (0.05 s wall).
    assert publish_period_s(1.0) == pytest.approx(0.05)
    assert publish_period_s(4.0) == pytest.approx(0.05)
    # Factor 8 would be 0.025 s wall so the sim gap is still 0.2 s.
    assert publish_period_s(8.0) == pytest.approx(0.025)


def test_sim_time_period_ignores_the_speed_factor():
    # On Gazebo's /clock the timer is already in PX4 seconds: 20 Hz everywhere.
    for factor in (1.0, 2.0, 4.0, 8.0):
        assert publish_period_s(factor, sim_time=True) == pytest.approx(0.05)
        assert pitch_dt_s(factor, sim_time=True) == pytest.approx(0.05)


def test_wall_clock_pitch_dt_is_px4_seconds_per_heartbeat():
    # One 0.05 s wall period is 0.2 s of PX4 time at factor 4.
    assert pitch_dt_s(1.0) == pytest.approx(0.05)
    assert pitch_dt_s(4.0) == pytest.approx(0.2)


def test_sim_clock_summary_measures_the_achieved_speed():
    # 10 wall seconds, 40 PX4 seconds: the sim really ran at 4x. Landed at
    # 5 s wall / 20 s PX4.
    rows = [
        {"wall_s": 100.0, "px4_timestamp_us": 1_000_000, "landed": False},
        {"wall_s": 105.0, "px4_timestamp_us": 21_000_000, "landed": True},
        {"wall_s": 110.0, "px4_timestamp_us": 41_000_000, "landed": True},
    ]
    out = sim_clock_summary(rows)
    assert out["px4_span_s"] == pytest.approx(40.0)
    assert out["wall_span_s"] == pytest.approx(10.0)
    assert out["achieved_speed_factor"] == pytest.approx(4.0)
    assert out["first_landed_wall_s"] == pytest.approx(5.0)
    assert out["first_landed_px4_s"] == pytest.approx(20.0)


def test_sim_clock_summary_stays_null_without_both_clocks():
    out = sim_clock_summary([{"wall_s": 1.0}, {"px4_timestamp_us": 5}])
    assert all(value is None for value in out.values())


def test_pitch_of_identity_and_pure_pitch():
    assert pitch_rad_from_quaternion(1.0, 0.0, 0.0, 0.0) == pytest.approx(0.0)
    angle = math.radians(20.0)
    w = math.cos(angle / 2.0)
    y = math.sin(angle / 2.0)
    assert pitch_rad_from_quaternion(w, 0.0, y, 0.0) == pytest.approx(angle)


def test_reduce_samples_empty_is_all_null():
    reduced = reduce_samples([])
    assert reduced["sample_count"] == 0
    assert reduced["coast_distance_m"] is None
    assert reduced["throttle_speed_delta_mps"] is None
    assert reduced["first_ground_contact_t_s"] is None
    assert reduced["ground_contact_ever"] is False


def test_reduce_samples_coast_and_flags_from_synthetic_rows():
    # This checks the reducer. It is not a SITL result.
    samples = [
        {
            "t_s": 1.0,
            "nav_state": 14,
            "armed": True,
            "ground_contact": False,
            "maybe_landed": False,
            "landed": False,
            "x_m": 0.0,
            "y_m": 0.0,
            "groundspeed_mps": 13.0,
            "pitch_rad": 0.1,
        },
        {
            "t_s": 2.0,
            "nav_state": 14,
            "armed": True,
            "ground_contact": True,
            "maybe_landed": False,
            "landed": False,
            "x_m": 10.0,
            "y_m": 0.0,
            "groundspeed_mps": 13.0,
            "pitch_rad": 0.05,
        },
        {
            "t_s": 8.0,
            "nav_state": 14,
            "armed": True,
            "ground_contact": True,
            "maybe_landed": True,
            "landed": True,
            "x_m": 40.0,
            "y_m": 0.0,
            "groundspeed_mps": 0.1,
            "pitch_rad": 0.0,
            "throttle_cmd": 0.0,
        },
        {
            "t_s": 9.0,
            "nav_state": 14,
            "armed": True,
            "ground_contact": True,
            "maybe_landed": True,
            "landed": True,
            "x_m": 40.0,
            "y_m": 0.0,
            "groundspeed_mps": 0.1,
            "throttle_cmd": 0.0,
        },
        {
            "t_s": 14.0,
            "nav_state": 14,
            "armed": False,
            "ground_contact": True,
            "maybe_landed": True,
            "landed": True,
            "x_m": 40.0,
            "y_m": 0.0,
            "groundspeed_mps": 0.0,
            "throttle_cmd": 0.3,
        },
        {
            "t_s": 15.0,
            "nav_state": 14,
            "armed": False,
            "ground_contact": True,
            "maybe_landed": True,
            "landed": True,
            "x_m": 40.0,
            "y_m": 0.0,
            "groundspeed_mps": 0.0,
            "throttle_cmd": 0.3,
        },
    ]
    reduced = reduce_samples(samples)
    assert reduced["saw_offboard"] is True
    assert reduced["ground_contact_ever"] is True
    assert reduced["first_ground_contact_t_s"] == pytest.approx(1.0)
    assert reduced["first_landed_t_s"] == pytest.approx(7.0)
    assert reduced["touchdown_speed_mps"] == pytest.approx(13.0)
    assert reduced["coast_distance_m"] == pytest.approx(30.0)
    assert reduced["disarm_observed"] is True
    assert reduced["throttle_speed_delta_mps"] == pytest.approx(-0.1)


def test_main_scans_a_ulog_without_claiming_a_flight(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr("scripts.rl_land_spike.ros_imports_ok", lambda: (False, "rclpy: missing"))
    ulog = tmp_path / "sample.ulg"
    ulog.write_bytes(b"header vehicle_local_position_groundtruth tail")
    assert main(["--ulog", str(ulog)]) == 2
    text = capsys.readouterr().out
    assert "not_executed" in text
    assert '"groundtruth_name_in_file": true' in text
    # The flight rows stay empty even though the log name was found.
    assert text.count('"measurements": null') == len(EXPERIMENTS) - 1


def test_speed_factor_schedule_flies_4x_only_unless_one_is_requested():
    # CI default: 4x only, since 4x matched 1x on sim time.
    assert speed_factor_schedule(None) == [4.0]
    assert speed_factor_schedule("4") == [4.0]
    # A manual dispatch flies exactly the factor it asks for.
    assert speed_factor_schedule("2") == [2.0]
    assert speed_factor_schedule("1") == [1.0]
    # 3 is equally far from 4 and 2; the ladder's first minimum wins (4).
    assert speed_factor_schedule("3")[0] == 4.0
    assert speed_factor_schedule("nope") == [4.0]


def test_offboard_hold_requires_nav_state_through_touchdown():
    # Synthetic. Not a flight.
    held = [
        {"t_s": 0.0, "nav_state": 4, "armed": True, "landed": False, "ground_contact": False},
        {"t_s": 1.0, "nav_state": 14, "armed": True, "landed": False, "ground_contact": False},
        {
            "t_s": 2.0,
            "nav_state": 14,
            "armed": True,
            "landed": True,
            "ground_contact": True,
            "maybe_landed": True,
            "disarm_command_sent": False,
        },
        {
            "t_s": 12.0,
            "nav_state": 14,
            "armed": False,
            "landed": True,
            "ground_contact": True,
            "disarm_command_sent": True,
        },
    ]
    ok = reduce_samples(held)
    assert ok["offboard_held_across_touchdown"] is True
    assert ok["auto_disarm_before_command"] is False
    assert ok["land_detector_mode_switch"] is False
    dropped = [
        {"t_s": 1.0, "nav_state": 14, "armed": True, "landed": False, "ground_contact": False},
        {"t_s": 2.0, "nav_state": 18, "armed": True, "landed": True, "ground_contact": True, "maybe_landed": True},
    ]
    bad = reduce_samples(dropped)
    assert bad["offboard_held_across_touchdown"] is False
    assert bad["offboard_at_landed"] is False
    assert bad["land_detector_mode_switch"] is True
    assert "landed" in bad["land_detector_switch_flags"]
    early = [
        {"t_s": 1.0, "nav_state": 14, "armed": True, "landed": False},
        {"t_s": 2.0, "nav_state": 14, "armed": False, "landed": True, "disarm_command_sent": False},
    ]
    assert reduce_samples(early)["auto_disarm_before_command"] is True


def test_ulog_name_search(tmp_path):
    blob = b"\x00vehicle_local_position\x00"
    assert ulog_contains_groundtruth(blob) is False
    assert ulog_contains_groundtruth(blob + b"vehicle_local_position_groundtruth") is True
    path = tmp_path / "log.ulg"
    path.write_bytes(b"vehicle_local_position_groundtruth")
    assert ulog_contains_groundtruth(path.read_bytes()) is True
