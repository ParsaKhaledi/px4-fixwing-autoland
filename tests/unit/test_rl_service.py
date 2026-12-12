"""rl_service: artifact loading + hash/approval guard, baseline policy phases, inference client."""

from __future__ import annotations

import json
import math
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from rl_service.baseline_policy import FINAL, FLARE, LEG, ROLLOUT, BaselineParams, BaselinePolicy
from rl_service.client import HELLO, TAKEOVER, RlClient, StatusView
from rl_service.loader import (
    KIND_BASELINE,
    PolicyLoadError,
    UnapprovedPolicyError,
    load_policy,
    sha256_file,
)
from rl_service.policy import STATE_RL_GUIDED_APPROACH, STATE_RL_ROLLOUT, PolicyObservation

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]
BASELINE_DIR = ROOT / "src" / "rl_service" / "policies" / "baseline_v1"
EAST = math.pi / 2


def obs(**kw) -> PolicyObservation:
    base: dict[str, Any] = dict(
        seq=1,
        stamp_s=10.0,
        mission_state=STATE_RL_GUIDED_APPROACH,
        runway_along_m=1200.0,
        runway_cross_m=0.0,
        height_m=80.0,
        course_rad=EAST,
        groundspeed_mps=15.0,
        airspeed_eas_mps=15.0,
        pitch_rad=0.0,
        velocity_down_mps=0.0,
        runway_heading_rad=EAST,
        gate_along_m=400.0,
        gate_height_m=35.0,
    )
    base.update(kw)
    return PolicyObservation(**base)


@pytest.fixture
def policy() -> BaselinePolicy:
    return load_policy(BASELINE_DIR).policy  # type: ignore[return-value]


# ---- loader -------------------------------------------------------------------


def test_shipped_baseline_loads_with_matching_hash():
    loaded = load_policy(BASELINE_DIR)
    assert loaded.kind == KIND_BASELINE and not loaded.trained
    assert loaded.sha256 == sha256_file(BASELINE_DIR / "params.json")
    assert loaded.label == f"baseline_v1@sha256:{loaded.sha256[:12]}"


def _copy(tmp_path: Path) -> Path:
    dst = tmp_path / "pol"
    shutil.copytree(BASELINE_DIR, dst)
    return dst


def test_tampered_artifact_is_refused(tmp_path):
    d = _copy(tmp_path)
    params = json.loads((d / "params.json").read_text())
    params["flare_height_m"] = 30.0
    (d / "params.json").write_text(json.dumps(params))
    with pytest.raises(PolicyLoadError, match="does not match the manifest"):
        load_policy(d)


def test_artifact_path_outside_policy_dir_is_refused(tmp_path):
    """MANIFEST artifact must stay under the policy root (no ../ escape)."""
    d = _copy(tmp_path)
    # A valid baseline params file outside the root: hash and JSON parse would
    # succeed today; confinement must refuse before that.
    outside = tmp_path / "escaped_params.json"
    outside.write_text((d / "params.json").read_text(encoding="utf-8"), encoding="utf-8")
    digest = sha256_file(outside)
    m = json.loads((d / "MANIFEST.json").read_text())
    (d / "MANIFEST.json").write_text(
        json.dumps(m | {"artifact": "../escaped_params.json", "sha256": digest})
    )
    with pytest.raises(PolicyLoadError, match="escapes policy directory"):
        load_policy(d)


def test_unknown_kind_and_bad_schema_refused(tmp_path):
    d = _copy(tmp_path)
    m = json.loads((d / "MANIFEST.json").read_text())
    (d / "MANIFEST.json").write_text(json.dumps(m | {"kind": "magic"}))
    with pytest.raises(PolicyLoadError, match="unknown kind"):
        load_policy(d)
    (d / "MANIFEST.json").write_text(json.dumps(m | {"schema_version": 9}))
    with pytest.raises(PolicyLoadError, match="schema_version"):
        load_policy(d)


def test_baseline_marked_trained_is_refused(tmp_path):
    d = _copy(tmp_path)
    m = json.loads((d / "MANIFEST.json").read_text())
    (d / "MANIFEST.json").write_text(json.dumps(m | {"trained": True}))
    with pytest.raises(PolicyLoadError, match="cannot be marked trained"):
        load_policy(d)


def _ppo_dir(tmp_path: Path) -> tuple[Path, str]:
    d = tmp_path / "ppo"
    d.mkdir()
    (d / "model.zip").write_bytes(b"not really a zip, only hashed")
    digest = sha256_file(d / "model.zip")
    manifest = {
        "schema_version": 1,
        "name": "ppo_air",
        "version": "0.0.1",
        "kind": "sb3_ppo",
        "trained": True,
        "artifact": "model.zip",
        "sha256": digest,
    }
    (d / "MANIFEST.json").write_text(json.dumps(manifest))
    return d, digest


def test_unapproved_ppo_weights_never_load(tmp_path):
    d, _ = _ppo_dir(tmp_path)
    with pytest.raises(UnapprovedPolicyError, match="not in"):
        load_policy(d)
    (d / "APPROVED.json").write_text(json.dumps({"approved": [{"sha256": "0" * 64}]}))
    with pytest.raises(UnapprovedPolicyError):
        load_policy(d)


def test_approved_ppo_still_refused_until_adapter_exists(tmp_path):
    d, digest = _ppo_dir(tmp_path)
    (d / "APPROVED.json").write_text(json.dumps({"approved": [{"sha256": digest}]}))
    with pytest.raises(PolicyLoadError, match="adapter") as err:
        load_policy(d)
    assert not isinstance(err.value, UnapprovedPolicyError)


def test_params_are_strict():
    good = json.loads((BASELINE_DIR / "params.json").read_text())
    with pytest.raises(ValueError, match="missing"):
        BaselineParams.from_dict({k: v for k, v in good.items() if k != "flare_tau_s"})
    with pytest.raises(ValueError, match="unknown"):
        BaselineParams.from_dict(good | {"extra": 1.0})
    with pytest.raises(ValueError, match="throttles"):
        BaselineParams.from_dict(good | {"flare_throttle": 2.0})


# ---- baseline policy phases ------------------------------------------------------


def test_leg_from_loiter_heads_for_intercept_at_cruise(policy):
    # Loiter: 500 m left of the centreline (cross -500), 100 m before touchdown.
    a = policy.act(obs(runway_along_m=100.0, runway_cross_m=-500.0, course_rad=0.0))
    assert a.phase == LEG and a.altitude_m == pytest.approx(80.0)
    assert math.isnan(a.pitch_rad) and math.isnan(a.throttle)  # TECS flies the leg
    # Intercept is 1100 m before touchdown on the centreline: west-south-west, i.e. not east.
    assert abs(math.remainder(a.course_rad - EAST, 2 * math.pi)) > math.radians(120)


def test_established_leg_descends_on_glide_path(policy):
    a = policy.act(obs(runway_along_m=700.0, runway_cross_m=5.0))
    p = policy.p
    expected = (700.0 - p.aim_before_touchdown_m) * math.tan(math.radians(p.glide_slope_deg))
    assert a.phase == LEG and a.altitude_m == pytest.approx(expected)
    assert a.course_rad < EAST  # right of centreline -> steer left


def test_final_inside_gate_and_go_around_when_not_established(policy):
    a = policy.act(obs(runway_along_m=300.0, height_m=23.0))
    assert a.phase == FINAL and a.equivalent_airspeed_mps == policy.p.eas_final_mps
    b = policy.act(obs(runway_along_m=300.0, height_m=23.0, runway_cross_m=150.0))
    assert b.phase == LEG  # far off the centreline inside the gate: back to the intercept


def test_flare_is_latched_boxed_and_idles_throttle(policy):
    policy.act(obs(runway_along_m=200.0, height_m=12.0))
    a = policy.act(obs(runway_along_m=100.0, height_m=5.0, velocity_down_mps=3.0))
    p = policy.p
    assert a.phase == FLARE and a.throttle == p.flare_throttle
    assert math.radians(p.flare_pitch_min_deg) <= a.pitch_rad <= math.radians(p.flare_pitch_max_deg)
    # Sinking fast -> pitch at the top of the box; slow sink -> lower.
    slow = policy.act(obs(runway_along_m=90.0, height_m=5.0, velocity_down_mps=0.5))
    assert slow.pitch_rad < a.pitch_rad
    # A height spike (GPS) above the flare height does not re-enter an air phase.
    again = policy.act(obs(runway_along_m=80.0, height_m=9.0))
    assert again.phase == FLARE and math.isfinite(again.height_rate_mps)


def test_rollout_on_mission_rollout_state(policy):
    a = policy.act(obs(runway_along_m=-10.0, height_m=0.1, mission_state=STATE_RL_ROLLOUT, groundspeed_mps=6.0))
    assert a.phase == ROLLOUT and a.throttle == policy.p.rollout_throttle
    assert a.pitch_rad == pytest.approx(math.radians(policy.p.rollout_pitch_deg))
    assert policy.act(obs(height_m=50.0)).phase == ROLLOUT  # never back to the air
    policy.reset()
    assert policy.act(obs(height_m=50.0, runway_along_m=1200.0)).phase == LEG


# ---- client (handshake + inference loop) -----------------------------------------


def test_client_handshake_and_inference_stream():
    loaded = load_policy(BASELINE_DIR)
    ticks = iter(range(10_000))
    c = RlClient(loaded, perf_counter=lambda: next(ticks) * 1e-6)
    req, cmd = c.tick(1.0)
    assert req is not None and req.request == HELLO and cmd is None
    c.on_status(StatusView(4, "s1", True, False))
    c.on_observation(obs(seq=7), receive_s=1.0)
    req, cmd = c.tick(1.05)
    assert req is not None and req.request == TAKEOVER and req.session_id == "s1"
    # Warm-up: commands flow before the mission reports control.
    assert cmd is not None and cmd.session_id == "s1" and cmd.obs_seq == 7 and cmd.seq == 1
    c.on_status(StatusView(5, "s1", False, True))
    seqs = []
    for k in range(2, 22):
        t = 1.0 + k * 0.05
        c.on_observation(obs(seq=7 + k), receive_s=t)
        _, cmd = c.tick(t)
        assert cmd is not None
        seqs.append(cmd.seq)
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
    assert c.stats.count == 21 and c.stats.rate_hz == pytest.approx(20.0, rel=0.06)
    # Stale observation: no command (the mission must see the RL as lost).
    _, cmd = c.tick(10.0)
    assert cmd is None and c.stats.skipped_stale_obs == 1
    # The mission took control away (LANDED): stop, and never re-take this session.
    c.on_status(StatusView(7, "s1", False, False))
    c.on_observation(obs(seq=99), receive_s=10.0)
    req, cmd = c.tick(10.0)
    assert cmd is None and (req is None or req.request == HELLO)


def test_client_retakes_a_new_session_after_failsafe():
    loaded = load_policy(BASELINE_DIR)
    c = RlClient(loaded)
    c.on_status(StatusView(4, "s1", True, False))
    c.on_observation(obs(), receive_s=1.0)
    assert c.tick(1.0)[0].request == TAKEOVER  # type: ignore[union-attr]
    c.on_status(StatusView(5, "s1", False, True))
    c.on_status(StatusView(9, "s2", True, False))  # FAILSAFE_LOITER, new session
    req, cmd = c.tick(1.05)
    assert req is not None and req.request == TAKEOVER and req.session_id == "s2" and cmd is not None


def test_nonfinite_observation_sends_nothing():
    c = RlClient(load_policy(BASELINE_DIR))
    c.on_status(StatusView(4, "s1", True, False))
    c.on_observation(replace(obs(), runway_along_m=math.nan), receive_s=1.0)
    _, cmd = c.tick(1.0)
    assert cmd is None
