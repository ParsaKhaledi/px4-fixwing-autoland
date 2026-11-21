"""Fake RL scenarios produce the scripted handshake and command patterns."""

import math

import pytest

from fake_rl.brain import ABORT, TAKEOVER, FakeRlBrain, ObsView, StatusView, guidance

pytestmark = pytest.mark.unit


def obs(along=1500.0, cross=300.0, course=0.0):
    return ObsView(1, along, cross, 80.0, course, math.radians(90), 400.0, 35.0)


def ready(session="s1", in_ctrl=False, state=4):
    return StatusView(state, session, not in_ctrl, in_ctrl)


def test_unknown_scenario():
    with pytest.raises(ValueError):
        FakeRlBrain("chaos")


def test_nothing_before_status():
    assert FakeRlBrain().tick(0.0) == (None, None)


@pytest.mark.parametrize("scenario", ["nominal", "stale", "garbage", "dropout", "abort", "blip"])
def test_takeover_then_commands(scenario):
    b = FakeRlBrain(scenario)
    b.on_status(ready())
    b.on_observation(obs())
    req, cmd = b.tick(10.0)
    assert req is not None and req.request == TAKEOVER and req.session_id == "s1"
    assert cmd is not None and cmd.session_id == "s1"
    if scenario == "stale":
        assert cmd.stamp_s == pytest.approx(9.0)
    if scenario == "garbage":
        assert math.isnan(cmd.course_rad) and cmd.equivalent_airspeed_mps < 0


def test_silent_sends_only_takeover():
    b = FakeRlBrain("silent")
    b.on_status(ready())
    b.on_observation(obs())
    req, cmd = b.tick(1.0)
    assert req is not None and req.request == TAKEOVER and cmd is None


def test_too_early_never_takes_over():
    b = FakeRlBrain("too_early")
    b.on_status(StatusView(3, "", False, False))
    b.on_observation(obs())
    req, cmd = b.tick(1.0)
    assert req is None and cmd is not None


def test_wrong_session():
    b = FakeRlBrain("wrong_session")
    b.on_status(ready())
    b.on_observation(obs())
    req, cmd = b.tick(1.0)
    assert req is not None and cmd is not None
    assert req.session_id == "s1-x" and cmd.session_id == "s1-x"


def test_dropout_and_abort_after_delay():
    for scenario in ("dropout", "abort"):
        b = FakeRlBrain(scenario, dropout_after_s=5.0)
        b.on_status(ready(in_ctrl=True, state=5))
        b.on_observation(obs())
        b.tick(0.0)
        req, cmd = b.tick(6.0)
        if scenario == "dropout":
            assert cmd is None
        else:
            assert req is not None and req.request == ABORT and cmd is None


def test_guidance_tracks_centreline_and_glide_path():
    course, alt, eas = guidance(obs(along=800.0, cross=20.0, course=math.radians(90)))
    assert course < math.radians(90)  # right of centreline -> steer left
    assert alt == pytest.approx(max(35.0, 800 * math.tan(math.radians(5))))
    assert eas == 15.0
    course2, alt2, _ = guidance(obs(along=100.0, cross=-500.0, course=math.radians(-90)))
    assert alt2 == 80.0  # intercept phase keeps cruise altitude
    assert -math.pi <= course2 < math.pi


def test_takeover_delay():
    b = FakeRlBrain("nominal", takeover_delay_s=5.0)
    b.on_status(ready())
    b.on_observation(obs())
    assert b.tick(0.0) == (None, None)
    assert b.tick(4.0) == (None, None)
    req, _ = b.tick(5.5)
    assert req is not None and req.request == TAKEOVER
