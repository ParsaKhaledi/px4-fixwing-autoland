"""Headless FW Autotune bake (pymavlink; no mission_service).

Unit tests drive :class:`FakeAutotuneLink`. Live SITL uses
:class:`PymavlinkAutotuneLink` on UDP 14580.
"""

from __future__ import annotations

import math
import struct
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from scripts.model_scale.contract import validate_scale
from scripts.model_scale.gain_compare import compare_autotune_gains

# PX4 VehicleCommand / MAVLink MAV_CMD_DO_AUTOTUNE_ENABLE
MAV_CMD_DO_AUTOTUNE_ENABLE = 212
MAV_CMD_DO_ORBIT = 34
MAV_CMD_DO_REPOSITION = 192
MAV_CMD_DO_SET_MODE = 176
MAV_CMD_NAV_TAKEOFF = 22
MAV_CMD_COMPONENT_ARM_DISARM = 400

# MAV_RESULT values used by PX4 Autotune progress ACKs.
MAV_RESULT_ACCEPTED = 0
MAV_RESULT_FAILED = 4
MAV_RESULT_IN_PROGRESS = 5

# Rate / attitude gains Autotune may rewrite (airframe 4003 family).
AUTOTUNE_GAIN_NAMES: tuple[str, ...] = (
    "FW_RR_P",
    "FW_RR_I",
    "FW_RR_FF",
    "FW_PR_P",
    "FW_PR_I",
    "FW_PR_FF",
    "FW_YR_P",
    "FW_YR_I",
    "FW_YR_FF",
    "FW_R_TC",
    "FW_P_TC",
)

# PX4 VehicleCommand DO_SET_MODE (same layout as mission_service):
# param1 = MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, param2 = main, param3 = sub.
# Do NOT pack main/sub into a uint32 custom_mode float — that yields
# "Unsupported main mode" on SITL (scale-bake CI).
_MAV_MODE_FLAG_CUSTOM_MODE_ENABLED = 1.0
_PX4_CUSTOM_MAIN_AUTO = 4
_PX4_CUSTOM_SUB_TAKEOFF = 2
_PX4_CUSTOM_SUB_LOITER = 3
_REPOSITION_FLAG_CHANGE_MODE = 1.0
_DEFAULT_LOITER_RADIUS_M = 120.0


def encode_px4_set_mode_params(*, main_mode: int, sub_mode: int) -> tuple[float, float, float]:
    """Return (param1, param2, param3) for MAV_CMD_DO_SET_MODE on PX4."""
    return (
        _MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
        float(main_mode),
        float(sub_mode),
    )


def encode_hold_reposition_params(
    *,
    lat_deg: float,
    lon_deg: float,
    alt_amsl_m: float,
    radius_m: float = _DEFAULT_LOITER_RADIUS_M,
) -> tuple[float, float, float, float, float, float, float]:
    """Return DO_REPOSITION params matching mission_service Hold (CHANGE_MODE)."""
    return (
        -1.0,
        _REPOSITION_FLAG_CHANGE_MODE,
        float(radius_m),
        math.nan,
        float(lat_deg),
        float(lon_deg),
        float(alt_amsl_m),
    )


def encode_do_orbit_params(
    *,
    lat_deg: float,
    lon_deg: float,
    alt_amsl_m: float,
    radius_m: float,
) -> tuple[float, float, float, float, float, float, float]:
    """Return MAV_CMD_DO_ORBIT params. PX4 v1.18 FW uses param1 as radius."""
    return (
        float(radius_m),
        math.nan,
        math.nan,
        math.nan,
        float(lat_deg),
        float(lon_deg),
        float(alt_amsl_m),
    )


def autotune_hold_radius_m(scale: float) -> float:
    """Hold circle for an Autotune episode. Mission loiter stays 120 m."""
    s = float(scale)
    if s > 1.0:
        return _DEFAULT_LOITER_RADIUS_M * s
    return _DEFAULT_LOITER_RADIUS_M


def decode_px4_custom_mode(custom_mode: int) -> tuple[int, int]:
    """Decode HEARTBEAT custom_mode into (main_mode, sub_mode)."""
    custom = int(custom_mode) & 0xFFFFFFFF
    main_mode = (custom >> 16) & 0xFF
    sub_mode = (custom >> 24) & 0xFF
    return main_mode, sub_mode


# Rate loop terms to seed before Autotune on S>1 (stock airframe gains on an
# S³-mass / S⁵-inertia plant are too soft → amplitude detection timeout).
_FLYABILITY_SEED_GAIN_NAMES: tuple[str, ...] = (
    "FW_RR_P",
    "FW_RR_I",
    "FW_RR_FF",
    "FW_PR_P",
    "FW_PR_I",
    "FW_PR_FF",
    "FW_YR_P",
    "FW_YR_I",
    "FW_YR_FF",
    "FW_R_TC",
    "FW_P_TC",
)

# Proven live S=1 Autotune (CI prefer_four_x @12fef33 / d080ee6). Used as the
# absolute seed base for S>1 so we do not depend on interim stock in s3/s5.
_S1_LIVE_RATE_GAINS: dict[str, float] = {
    "FW_PR_FF": 0.486003160477,
    "FW_PR_I": 0.191314741969,
    "FW_PR_P": 0.188714101911,
    "FW_P_TC": 0.70656222105,
    "FW_RR_FF": 0.654994606972,
    "FW_RR_I": 0.18614500761,
    "FW_RR_P": 0.158296376467,
    "FW_R_TC": 0.851676285267,
    "FW_YR_FF": 0.300000011921,
    "FW_YR_I": 0.699999988079,
    "FW_YR_P": 1.29999995232,
}


def flyability_seed_multiplier(scale: float) -> float:
    """Return how much to boost S=1 live rate P/I before Autotune at MODEL_SCALE.

    Soft bake @3203fb7 at S=3 still axis-timed out with ×S seeds during amp
    detection. Use ×S² so the rate loop can track the excitation toward 75% of
    RMAX inside the 30 s axis window. S=5 @9458841 with a ×12 seed failed 1×
    at pitch (max_seen=40%); @70fe8f6 with ×S² completed 1×.
    """
    s = float(scale)
    return 1.0 if s <= 1.0 else s * s


def flight_gain_floor_multiplier(scale: float) -> float:
    """Post-Autotune roll/pitch P/I floor vs S=1 live (geometric ~×S, not ×S²).

    Low-RMAX sysid at S>1 often identifies soft P (~0.16). Soft bake e2e at
    S=3 then landed ~120 m short; interim P~0.4 / stockish gains landed ~60 m.
    Floor at S=1×S so baked flight params stay flyable while Autotune still
    contributes FF/TC.
    """
    s = float(scale)
    return 1.0 if s <= 1.0 else s


def apply_post_autotune_flight_gains(
    gains: Mapping[str, float],
    *,
    scale: float,
) -> dict[str, float]:
    """Floor roll/pitch P/I and restore yaw/FF/TC after a live Autotune dump.

    Low-RMAX sysid often returns soft P plus high FF / slow TC. Soft e2e at
    S=3 with floored P/I alone still landed ~90–105 m short; interim stockish
    FF≈0.5 and TC≈0.4 landed ~60 m. Keep Autotune only where it does not
    regress approach tracking: P/I floored at S=1×S, FF/TC/yaw from S=1 live.
    """
    out = {str(k): float(v) for k, v in gains.items()}
    if float(scale) <= 1.0:
        return out
    floor_mult = flight_gain_floor_multiplier(scale)
    for name, s1 in _S1_LIVE_RATE_GAINS.items():
        if name.startswith("FW_YR_") or name.endswith("_FF") or name.endswith("_TC"):
            out[name] = float(s1)
            continue
        if name.endswith("_P") or name.endswith("_I"):
            floor = float(s1) * floor_mult
            out[name] = max(float(out.get(name, 0.0)), floor)
    return out


def scaled_autotune_flight_targets(scale: float) -> tuple[float, float, float]:
    """Return (climb_alt_m, min_airspeed_mps, hold_settle_s) for MODEL_SCALE.

    Airspeed must track √S (Froude) near stock trim 15 m/s: wait at 0.9·15·√S.
    Soft bake @b19d1dc at S=5 still used 12·√S (~26.8) vs trim ~33.5 → mushy
    amp detection (max_seen=40%). Settle longer for the heavier plant.
    """
    s = max(1.0, float(scale))
    climb_alt_m = 30.0 * math.sqrt(s)
    # S=1 keeps the proven 12 m/s wait. S>1 waits near trim (15·√S).
    min_airspeed_mps = 12.0 if s <= 1.0 else 0.9 * 15.0 * math.sqrt(s)
    if s <= 1.0:
        hold_settle_s = 10.0
    elif s < 4.0:
        hold_settle_s = 15.0
    elif s < 8.0:
        hold_settle_s = 20.0
    else:
        # 120·S loiter at √S trim is a long lap; give Hold time to settle.
        hold_settle_s = 30.0
    return climb_alt_m, min_airspeed_mps, hold_settle_s


def effective_autotune_climb_m(scale: float, requested_alt_m: float | None) -> float:
    """Climb altitude for a live Autotune episode.

    Compose always passes ``AUTOTUNE_ALT_M=30`` (the S=1 default). At S≥4
    that parks a √S-trim aircraft too low for Hold; use at least 30·√S.
    An explicit altitude above that floor is kept.
    """
    scaled, _, _ = scaled_autotune_flight_targets(scale)
    if requested_alt_m is None:
        return scaled if float(scale) > 1.0 else 30.0
    requested = float(requested_alt_m)
    if float(scale) >= 4.0:
        return max(requested, scaled)
    return requested


def flyability_seed_gains(base: dict[str, float], *, scale: float) -> dict[str, float]:
    """Build pre-Autotune rate gains for flyability at MODEL_SCALE.

    For S>1, start from proven S=1 live gains (not whatever is on the vehicle /
    interim bake): P/I × seed multiplier, FF/TC copied from S=1. ``base`` is
    kept for tests that pass an explicit dict; when empty, live S=1 is used.
    """
    mult = flyability_seed_multiplier(scale)
    if mult == 1.0:
        return dict(base)
    ref = dict(_S1_LIVE_RATE_GAINS)
    if base:
        # Tests may pass a partial dict; fill missing keys from live S=1.
        for name, value in base.items():
            ref[name] = float(value)
    out: dict[str, float] = {}
    for name in _FLYABILITY_SEED_GAIN_NAMES:
        if name not in ref:
            continue
        value = float(ref[name])
        # S>1 bake uses FW_AT_AXES=roll+pitch only; leave yaw at the S=1
        # reference so PARAM_SET seeds are not dumped into baked/*.params.
        if name.startswith("FW_YR_"):
            out[name] = value
            continue
        if name.endswith("_P"):
            # Stay under fw_autotune areGainsGood rate_k < 4 and avoid SITL
            # oscillations from an oversized roll/pitch seed.
            out[name] = min(value * mult, 3.5)
        elif name.endswith("_I"):
            out[name] = min(value * mult, 9.0)
        else:
            out[name] = value
    return out


def prepare_autotune_params(*, scale: float = 1.0) -> dict[str, float]:
    """PX4 params that make FW Autotune sysid more likely to finish in SITL.

    Lower rate caps ease amplitude detection; linear sine sweep is the
    recommended excitation; apply-after-disarm skips the in-air gain test.
    S>1: longer sweep, RMAX=15 (easier 75% target), roll+pitch only (yaw
    often times out and leaves zeroed gains → verification FAIL).
    """
    s = float(scale)
    large = s > 1.0
    # PX4 axis timeout is 30 s. Target is 75% of RMAX. Scale RMAX ~1/S from
    # the S=3 working 15 deg/s so S=5 asks for ~9 deg/s (75% → 6.75).
    if not large:
        rmax, sysid_s = 45.0, 15.0
    elif s < 4.0:
        rmax, sysid_s = 15.0, 25.0
    elif s < 8.0:
        # S=5 @70fe8f6 1× completed at RMAX=10. Keep SYSID under the 30 s
        # per-axis timeout. @9458841 RMAX=8 + ×12 seed failed 1× at 40%.
        rmax, sysid_s = 10.0, 25.0
    else:
        # S=10: ~1/S from S=3 15 deg/s is ~4.5; 75% of 6 is 4.5. Same 25 s
        # sweep so the 30 s axis window still covers one axis.
        rmax, sysid_s = 6.0, 25.0
    out: dict[str, float] = {
        "FW_AT_SYSID_TYPE": 1.0,  # linear sine sweep
        "FW_AT_SYSID_TIME": sysid_s,
        "FW_AT_APPLY": 1.0,  # apply after disarm
        "FW_R_RMAX": rmax,
        "FW_P_RMAX_POS": rmax,
        "FW_P_RMAX_NEG": rmax,
        "FW_Y_RMAX": rmax,
    }
    if large:
        # Axes bitmask: roll=1, pitch=2, yaw=4. 3 = roll+pitch.
        out["FW_AT_AXES"] = 3.0
        # Hold circles at NAV_LOITER_RAD. Stall speed ×√S, so turn radius ×S.
        # Mission/pad stay 120 m; this override is Autotune-episode only.
        # v1.18 DO_REPOSITION does not refresh a stale loiter radius, so the
        # live Hold path also sends MAV_CMD_DO_ORBIT with this radius.
        out["NAV_LOITER_RAD"] = autotune_hold_radius_m(s)
        # NPFG_PERIOD 12 s is short for a √S-trim intercept of a 120·S circle.
        out["NPFG_PERIOD"] = 12.0 * math.sqrt(s)
        # Sysid time stretches ×√S. Keep the 1–10 Hz sweep inside that slower
        # rate loop; S=10 pitch lag ~0.25 s made the 1.5 Hz ID report kff < 0.
        root = math.sqrt(s)
        out["FW_AT_SYSID_F0"] = 1.0 / root
        out["FW_AT_SYSID_F1"] = 10.0 / root
    return out


# PX4 PARAM_ENCODE_BYTEWISE integer types (MAVLink MAV_PARAM_TYPE_*).
_MAV_PARAM_TYPE_INT32 = 6
_MAV_PARAM_TYPE_REAL32 = 9
_PX4_INT_PARAM_NAMES = frozenset(
    {
        "FW_AT_SYSID_TYPE",
        "FW_AT_APPLY",
        "FW_AT_AXES",
        "FW_AT_MAN_AUX",
    }
)


def encode_param_set_value(name: str, value: float) -> tuple[float, int]:
    """Return (mavlink_float_payload, MAV_PARAM_TYPE) for PARAM_SET."""
    if name in _PX4_INT_PARAM_NAMES:
        encoded = struct.unpack("<f", struct.pack("<i", int(value)))[0]
        return encoded, _MAV_PARAM_TYPE_INT32
    return float(value), _MAV_PARAM_TYPE_REAL32


class AutotuneError(RuntimeError):
    """Autotune sequence failed or timed out."""


@dataclass(frozen=True)
class AutotuneProgress:
    done: bool
    failed: bool
    percent: int


@dataclass(frozen=True)
class AutotuneBakePlan:
    scale: float
    speed_factors: tuple[int, ...]
    uses_mission_service: bool
    steps: tuple[str, ...]


@dataclass(frozen=True)
class DualSpeedBakeReport:
    prefer_four_x: bool
    chosen_gains: dict[str, float]
    gains_one_x: dict[str, float]
    gains_four_x: dict[str, float]
    diverged: tuple[str, ...]


class AutotuneLink(Protocol):
    """Public seam for one Autotune episode (fake or live pymavlink)."""

    def wait_heartbeat(self, timeout_s: float = 60.0) -> None: ...

    def prepare_autotune_params(self, scale: float = 1.0) -> None: ...

    def seed_flyability_gains(self, scale: float) -> None: ...

    def arm(self) -> None: ...

    def takeoff(self, alt_m: float) -> None: ...

    def wait_airborne(
        self,
        *,
        min_alt_m: float,
        min_airspeed_mps: float,
        timeout_s: float = 90.0,
    ) -> None: ...

    def set_hold(self) -> None: ...

    def settle_after_hold(self, settle_s: float = 5.0) -> None: ...

    def enable_autotune(self) -> None: ...

    def poll_autotune_progress(self) -> AutotuneProgress: ...

    def dump_gains(self, names: Sequence[str]) -> dict[str, float]: ...

    def disarm(self) -> None: ...


@dataclass
class FakeAutotuneLink:
    """Deterministic link for unit tests."""

    progress_sequence: list[AutotuneProgress]
    gains: dict[str, float]
    actions: list[str] = field(default_factory=list)
    _poll_i: int = 0

    def wait_heartbeat(self, timeout_s: float = 60.0) -> None:
        self.actions.append("wait_heartbeat")

    def prepare_autotune_params(self, scale: float = 1.0) -> None:
        self.actions.append(f"prepare_autotune_params:{float(scale)}")

    def seed_flyability_gains(self, scale: float) -> None:
        self.actions.append(f"seed_flyability_gains:{float(scale)}")

    def arm(self) -> None:
        self.actions.append("arm")

    def takeoff(self, alt_m: float) -> None:
        self.actions.append(f"takeoff:{alt_m}")

    def wait_airborne(
        self,
        *,
        min_alt_m: float,
        min_airspeed_mps: float,
        timeout_s: float = 90.0,
    ) -> None:
        self.actions.append(f"wait_airborne:{min_alt_m}:{min_airspeed_mps}")

    def set_hold(self) -> None:
        self.actions.append("set_hold")

    def settle_after_hold(self, settle_s: float = 5.0) -> None:
        self.actions.append(f"settle_after_hold:{settle_s}")

    def enable_autotune(self) -> None:
        self.actions.append("enable_autotune")

    def poll_autotune_progress(self) -> AutotuneProgress:
        self.actions.append("poll")
        if self._poll_i >= len(self.progress_sequence):
            raise AutotuneError("no more fake Autotune progress")
        prog = self.progress_sequence[self._poll_i]
        self._poll_i += 1
        return prog

    def dump_gains(self, names: Sequence[str]) -> dict[str, float]:
        self.actions.append("dump_gains")
        return {n: float(self.gains[n]) for n in names if n in self.gains}

    def disarm(self) -> None:
        self.actions.append("disarm")


def interpret_command_ack(*, result: int, progress: int) -> AutotuneProgress:
    """Map a COMMAND_ACK for DO_AUTOTUNE_ENABLE to progress state.

    PX4 reports Autotune via repeated DO_AUTOTUNE_ENABLE polls: IN_PROGRESS
    with percent stages, then ACCEPTED at 100% when STATE_COMPLETE. An
    ACCEPTED with progress < 100 is treated as not-done so leftover arm /
    takeoff / mode ACKs cannot finish the episode early.
    """
    percent = int(progress) if 0 <= int(progress) <= 100 else 0
    if result == MAV_RESULT_FAILED:
        return AutotuneProgress(done=True, failed=True, percent=percent)
    if result == MAV_RESULT_IN_PROGRESS:
        if percent >= 100:
            return AutotuneProgress(done=True, failed=False, percent=100)
        return AutotuneProgress(done=False, failed=False, percent=percent)
    if result == MAV_RESULT_ACCEPTED:
        if percent >= 100:
            return AutotuneProgress(done=True, failed=False, percent=100)
        return AutotuneProgress(done=False, failed=False, percent=percent)
    return AutotuneProgress(done=True, failed=True, percent=percent)


def select_autotune_ack(*, command: int, result: int, progress: int) -> AutotuneProgress | None:
    """Return progress only for DO_AUTOTUNE_ENABLE ACKs; ignore other commands."""
    if int(command) != MAV_CMD_DO_AUTOTUNE_ENABLE:
        return None
    return interpret_command_ack(result=result, progress=progress)


# Must observe at least roll-stage progress before accepting completion.
_AUTOTUNE_MIN_ACTIVE_PERCENT = 20
# FW_AT_APPLY=1 parks in STATE_WAIT_FOR_DISARM at 95% until the vehicle
# disarms; only then does PX4 save gains and report ACCEPTED@100%.
_AUTOTUNE_WAIT_FOR_DISARM_PERCENT = 95
# MAV_CMD_COMPONENT_ARM_DISARM param2 magic to force disarm while airborne.
_MAV_FORCE_DISARM = 21196.0


def build_bake_plan(scale: float = 1.0) -> AutotuneBakePlan:
    """Return the locked bake sequence for a validated MODEL_SCALE."""
    s = validate_scale(scale)
    steps = (
        "Start cpu px4_sitl with scaled model + pre-tune params (no mission_service)",
        "pymavlink on UDP 14580: arm, takeoff/climb, switch to Hold",
        f"Send MAV_CMD_DO_AUTOTUNE_ENABLE ({MAV_CMD_DO_AUTOTUNE_ENABLE}) param1=1; poll COMMAND_ACK",
        "Dump FW rate/attitude gains; disarm",
        "Repeat at the other PX4_SIM_SPEED_FACTOR",
        "compare 1× vs 4× gains; prefer 4× if within tolerance else keep 1×",
        "Merge gains into includes/px4_params/baked and upload CI artifacts",
    )
    return AutotuneBakePlan(
        scale=s,
        speed_factors=(1, 4),
        uses_mission_service=False,
        steps=steps,
    )


def run_autotune_episode(
    link: AutotuneLink,
    *,
    climb_alt_m: float = 30.0,
    min_airspeed_mps: float = 12.0,
    hold_settle_s: float = 10.0,
    poll_interval_s: float = 1.0,
    timeout_s: float = 300.0,
    scale: float = 1.0,
    gain_names: Sequence[str] = AUTOTUNE_GAIN_NAMES,
) -> dict[str, float]:
    """Arm → takeoff → airborne → Hold → settle → Autotune → dump → disarm.

    PX4 FW Autotune must run while already flying in Hold (cruise airspeed).
    Hold is entered via DO_REPOSITION (mission_service path) and verified on
    HEARTBEAT before settle. Enabling during a mode change aborts to STATE_FAIL.
    For MODEL_SCALE>1, stock rate P/I are seeded ×S so Autotune can excite the
    heavier plant (otherwise axis timeout → verification FAIL at 0%).
    With FW_AT_APPLY=1, progress sticks at 95% (WAIT_FOR_DISARM) until a force
    disarm; the episode disarms then and dumps gains (no further ENABLE polls).
    """
    link.wait_heartbeat()
    link.prepare_autotune_params(scale=scale)
    link.seed_flyability_gains(scale)
    link.arm()
    link.takeoff(climb_alt_m)
    # Require ~70% of climb altitude and cruise-ish airspeed before Hold.
    airborne_timeout_s = min(timeout_s, 180.0 if float(scale) > 1.0 else 120.0)
    link.wait_airborne(
        min_alt_m=max(5.0, 0.7 * climb_alt_m),
        min_airspeed_mps=min_airspeed_mps,
        timeout_s=airborne_timeout_s,
    )
    link.set_hold()
    link.settle_after_hold(hold_settle_s)
    link.enable_autotune()
    deadline = time.monotonic() + timeout_s
    saw_active = False
    max_seen = 0
    disarmed_for_apply = False
    while True:
        prog = link.poll_autotune_progress()
        max_seen = max(max_seen, int(prog.percent))
        if (not prog.done) and (not prog.failed) and prog.percent >= _AUTOTUNE_MIN_ACTIVE_PERCENT:
            saw_active = True
        if prog.failed:
            # After APPLY=1 disarm, COMPLETE lasts ~2s then IDLE; further
            # DO_AUTOTUNE_ENABLE polls restart Autotune on a falling airframe
            # and ACK FAIL@0%. Gains were already saveGainsToParams()'d.
            if disarmed_for_apply and max_seen >= _AUTOTUNE_WAIT_FOR_DISARM_PERCENT:
                break
            raise AutotuneError(f"Autotune failed at {prog.percent}% (max_seen={max_seen}%)")
        if prog.done:
            if not saw_active:
                raise AutotuneError(
                    f"Autotune completed without progress (never reached {_AUTOTUNE_MIN_ACTIVE_PERCENT}%)"
                )
            break
        # APPLY=1: identification done ("Autotune finished successfully") but
        # gains PARAM_SET only on disarm. Do not keep ENABLE-polling for 100%:
        # COMPLETE→IDLE is a short window and the next poll restarts Autotune
        # (soft bake @c9feec2 speed 4: finished → disarm → idle → restart → FAIL).
        if (not disarmed_for_apply) and (not prog.done) and prog.percent >= _AUTOTUNE_WAIT_FOR_DISARM_PERCENT:
            link.disarm()
            disarmed_for_apply = True
            if poll_interval_s > 0:
                time.sleep(max(poll_interval_s, 1.0))
            break
        if time.monotonic() >= deadline:
            raise AutotuneError(f"Autotune timed out after {timeout_s:.0f} s (max_seen={max_seen}%)")
        if poll_interval_s > 0:
            time.sleep(poll_interval_s)
    gains = apply_post_autotune_flight_gains(link.dump_gains(gain_names), scale=scale)
    if not disarmed_for_apply:
        link.disarm()
    return gains


def run_dual_speed_bake(
    *,
    one_x: AutotuneLink,
    four_x: AutotuneLink,
    relative_tol: float = 0.05,
    climb_alt_m: float = 30.0,
    poll_interval_s: float = 0.0,
    gain_names: Sequence[str] | None = None,
) -> DualSpeedBakeReport:
    """Fly Autotune at 1× then 4× (each link is preconfigured for that speed)."""
    names = tuple(gain_names) if gain_names is not None else AUTOTUNE_GAIN_NAMES
    g1 = run_autotune_episode(
        one_x,
        climb_alt_m=climb_alt_m,
        poll_interval_s=poll_interval_s,
        gain_names=names,
    )
    g4 = run_autotune_episode(
        four_x,
        climb_alt_m=climb_alt_m,
        poll_interval_s=poll_interval_s,
        gain_names=names,
    )
    cmp = compare_autotune_gains(g1, g4, relative_tol=relative_tol)
    chosen = dict(g4 if cmp.prefer_four_x else g1)
    return DualSpeedBakeReport(
        prefer_four_x=cmp.prefer_four_x,
        chosen_gains=chosen,
        gains_one_x=dict(g1),
        gains_four_x=dict(g4),
        diverged=cmp.diverged,
    )


class PymavlinkAutotuneLink:
    """Live pymavlink client for PX4 SITL onboard UDP (14580)."""

    def __init__(
        self,
        url: str = "udpout:127.0.0.1:14580",
        *,
        source_system: int = 245,
        source_component: int = 190,
        target_system: int = 1,
        target_component: int = 1,
    ) -> None:
        self.url = url
        self.source_system = source_system
        self.source_component = source_component
        self.target_system = target_system
        self.target_component = target_component
        self._conn: Any | None = None
        self._last_lat_deg = math.nan
        self._last_lon_deg = math.nan
        self._last_alt_amsl_m = math.nan
        self._last_rel_alt_m = math.nan
        self._scale = 1.0
        self._hold_radius_m = _DEFAULT_LOITER_RADIUS_M

    def wait_heartbeat(self, timeout_s: float = 60.0) -> None:
        from pymavlink import mavutil

        conn = mavutil.mavlink_connection(
            self.url,
            source_system=self.source_system,
            source_component=self.source_component,
        )
        self._conn = conn
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            conn.mav.heartbeat_send(18, 8, 0, 0, 0)
            msg = conn.recv_match(type="HEARTBEAT", blocking=True, timeout=1.0)
            if msg is not None and msg.get_srcSystem() == self.target_system:
                return
        raise AutotuneError(f"no PX4 heartbeat on {self.url} within {timeout_s:.0f} s")

    def prepare_autotune_params(self, scale: float = 1.0) -> None:
        """Write sysid-friendly Autotune / rate-cap params before takeoff."""
        self._scale = float(scale)
        self._hold_radius_m = autotune_hold_radius_m(self._scale)
        for name, value in prepare_autotune_params(scale=scale).items():
            self._param_set(name, value)

    def _wait_global_fix(self, timeout_s: float = 30.0) -> None:
        """Block until GLOBAL_POSITION_INT has a usable lat/lon."""
        assert self._conn is not None
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            self._conn.mav.heartbeat_send(18, 8, 0, 0, 0)
            msg = self._conn.recv_match(type="GLOBAL_POSITION_INT", blocking=True, timeout=0.5)
            if msg is None:
                continue
            lat = float(msg.lat) / 1e7
            lon = float(msg.lon) / 1e7
            if math.isfinite(lat) and math.isfinite(lon) and not (lat == 0.0 and lon == 0.0):
                self._last_lat_deg = lat
                self._last_lon_deg = lon
                self._last_alt_amsl_m = float(msg.alt) / 1000.0
                self._last_rel_alt_m = float(msg.relative_alt) / 1000.0
                return
        raise AutotuneError(f"no GLOBAL_POSITION_INT fix within {timeout_s:.0f} s")

    def seed_flyability_gains(self, scale: float) -> None:
        """Seed rate gains from live S=1 ×S before takeoff so Autotune can excite S>1 plants."""
        mult = flyability_seed_multiplier(scale)
        if mult == 1.0:
            return
        seeded = flyability_seed_gains({}, scale=scale)
        for name, value in seeded.items():
            self._param_set(name, value)

    def arm(self) -> None:
        self._command_long(MAV_CMD_COMPONENT_ARM_DISARM, 1.0)

    def disarm(self) -> None:
        # Force: Autotune APPLY=1 reaches WAIT_FOR_DISARM while still airborne
        # in Hold; a normal disarm is rejected until landed.
        self._command_long(MAV_CMD_COMPONENT_ARM_DISARM, 0.0, _MAV_FORCE_DISARM)

    def takeoff(self, alt_m: float) -> None:
        # 0,0 is a finite waypoint. PX4 v1.18 FW takeoff then flies toward
        # Null Island. Aim at the current fix so the climb stays on heading.
        self._wait_global_fix()
        self._set_px4_mode(_PX4_CUSTOM_MAIN_AUTO, _PX4_CUSTOM_SUB_TAKEOFF)
        # NAV_TAKEOFF param7 is the climb altitude used by this SITL path.
        self._command_long(
            MAV_CMD_NAV_TAKEOFF,
            0,
            0,
            0,
            0,
            self._last_lat_deg,
            self._last_lon_deg,
            float(alt_m),
        )

    def wait_airborne(
        self,
        *,
        min_alt_m: float,
        min_airspeed_mps: float,
        timeout_s: float = 90.0,
    ) -> None:
        """Block until GLOBAL_POSITION_INT + VFR_HUD show climb and airspeed."""
        assert self._conn is not None
        deadline = time.monotonic() + timeout_s
        last_alt = 0.0
        last_aspd = 0.0
        while time.monotonic() < deadline:
            # Keep GCS heartbeat alive so PX4 does not drop the link.
            self._conn.mav.heartbeat_send(18, 8, 0, 0, 0)
            msg = self._conn.recv_match(
                type=["GLOBAL_POSITION_INT", "VFR_HUD"],
                blocking=True,
                timeout=0.5,
            )
            if msg is None:
                continue
            mtype = msg.get_type()
            if mtype == "GLOBAL_POSITION_INT":
                # relative_alt is mm above home; lat/lon degE7; alt mm AMSL.
                last_alt = float(msg.relative_alt) / 1000.0
                self._last_rel_alt_m = last_alt
                self._last_lat_deg = float(msg.lat) / 1e7
                self._last_lon_deg = float(msg.lon) / 1e7
                self._last_alt_amsl_m = float(msg.alt) / 1000.0
            elif mtype == "VFR_HUD":
                last_aspd = float(msg.airspeed)
            if last_alt >= min_alt_m and last_aspd >= min_airspeed_mps:
                return
        raise AutotuneError(
            f"not airborne within {timeout_s:.0f} s "
            f"(alt={last_alt:.1f} m need>={min_alt_m:.1f}, "
            f"airspeed={last_aspd:.1f} m/s need>={min_airspeed_mps:.1f})"
        )

    def set_hold(self) -> None:
        """Enter FW Hold the same way mission_service does (DO_REPOSITION).

        Also verify HEARTBEAT custom_mode is AUTO.LOITER before returning —
        Autotune excitation only mixes when attitude control is active in Hold.
        S>1 then commands MAV_CMD_DO_ORBIT at 120·S so the circle stays flyable.
        """
        assert self._conn is not None
        have_fix = (
            math.isfinite(self._last_lat_deg)
            and math.isfinite(self._last_lon_deg)
            and math.isfinite(self._last_alt_amsl_m)
        )
        if not have_fix:
            raise AutotuneError("set_hold requires a GLOBAL_POSITION_INT fix from wait_airborne")
        params = encode_hold_reposition_params(
            lat_deg=self._last_lat_deg,
            lon_deg=self._last_lon_deg,
            alt_amsl_m=self._last_alt_amsl_m,
            radius_m=self._hold_radius_m,
        )
        self._command_long(MAV_CMD_DO_REPOSITION, *params)
        self._wait_custom_mode(
            _PX4_CUSTOM_MAIN_AUTO,
            _PX4_CUSTOM_SUB_LOITER,
            timeout_s=30.0,
            what="Hold (AUTO.LOITER)",
        )
        if self._scale > 1.0:
            # PX4 v1.18 FW DO_REPOSITION leaves the reposition-triplet radius
            # at the boot default (120 m) even after NAV_LOITER_RAD is raised.
            # DO_ORBIT param1 is the documented FW orbit radius.
            self._wait_global_fix(timeout_s=5.0)
            orbit = encode_do_orbit_params(
                lat_deg=self._last_lat_deg,
                lon_deg=self._last_lon_deg,
                alt_amsl_m=self._last_alt_amsl_m,
                radius_m=self._hold_radius_m,
            )
            self._command_long(MAV_CMD_DO_ORBIT, *orbit)
            self._wait_custom_mode(
                _PX4_CUSTOM_MAIN_AUTO,
                _PX4_CUSTOM_SUB_LOITER,
                timeout_s=15.0,
                what="Hold orbit (AUTO.LOITER)",
            )

    def settle_after_hold(self, settle_s: float = 5.0) -> None:
        """Wait after Hold so Autotune does not abort on a fresh mode change."""
        if settle_s <= 0:
            return
        assert self._conn is not None
        deadline = time.monotonic() + settle_s
        min_alt_m = 0.45 * self._last_rel_alt_m if math.isfinite(self._last_rel_alt_m) else 5.0
        while time.monotonic() < deadline:
            self._conn.mav.heartbeat_send(18, 8, 0, 0, 0)
            # Bail early if we left Hold (Autotune would abort on mode change).
            msg = self._conn.recv_match(
                type=["HEARTBEAT", "GLOBAL_POSITION_INT"],
                blocking=True,
                timeout=0.5,
            )
            if msg is None or msg.get_srcSystem() != self.target_system:
                continue
            if msg.get_type() == "GLOBAL_POSITION_INT":
                rel_alt = float(msg.relative_alt) / 1000.0
                self._last_rel_alt_m = rel_alt
                self._last_lat_deg = float(msg.lat) / 1e7
                self._last_lon_deg = float(msg.lon) / 1e7
                self._last_alt_amsl_m = float(msg.alt) / 1000.0
                if rel_alt < min_alt_m:
                    raise AutotuneError(
                        f"altitude collapsed during Hold settle " f"({rel_alt:.1f} m < {min_alt_m:.1f} m)"
                    )
                continue
            main, sub = decode_px4_custom_mode(msg.custom_mode)
            if (main, sub) != (_PX4_CUSTOM_MAIN_AUTO, _PX4_CUSTOM_SUB_LOITER):
                raise AutotuneError(f"left Hold during settle (custom_mode main={main} sub={sub})")

    def enable_autotune(self) -> None:
        self._command_long(MAV_CMD_DO_AUTOTUNE_ENABLE, 1.0, 0.0)

    def poll_autotune_progress(self) -> AutotuneProgress:
        assert self._conn is not None
        self._command_long(MAV_CMD_DO_AUTOTUNE_ENABLE, 1.0, 0.0)
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            remaining = max(0.05, deadline - time.monotonic())
            msg = self._conn.recv_match(type="COMMAND_ACK", blocking=True, timeout=remaining)
            if msg is None:
                break
            selected = select_autotune_ack(
                command=int(msg.command),
                result=int(msg.result),
                progress=int(msg.progress),
            )
            if selected is not None:
                return selected
        return AutotuneProgress(done=False, failed=False, percent=0)

    def dump_gains(self, names: Sequence[str]) -> dict[str, float]:
        assert self._conn is not None
        import struct

        def _decode(value: float, param_type: int) -> float:
            # PX4 PARAM_ENCODE_BYTEWISE for integer types.
            if param_type in {1, 2, 3, 4, 5, 6}:
                return float(struct.unpack("<i", struct.pack("<f", value))[0])
            return float(value)

        wanted = list(names)
        out: dict[str, float] = {}
        need = set(wanted)
        self._conn.mav.param_request_list_send(self.target_system, self.target_component)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and need:
            msg = self._conn.recv_match(type="PARAM_VALUE", blocking=True, timeout=0.2)
            if msg is None:
                continue
            pid = msg.param_id if isinstance(msg.param_id, str) else msg.param_id.decode()
            pid = pid.rstrip("\x00")
            if pid not in need:
                continue
            out[pid] = _decode(msg.param_value, msg.param_type)
            need.discard(pid)
        if need:
            raise AutotuneError(f"missing Autotune gains: {sorted(need)}")
        return out

    def _param_set(self, name: str, value: float) -> None:
        assert self._conn is not None
        encoded, ptype = encode_param_set_value(name, value)
        # CI pymavlink PARAM_SET __init__ calls param_id.split(b"\x00");
        # a str raises TypeError (must be str or None, not bytes).
        self._conn.mav.param_set_send(
            self.target_system,
            self.target_component,
            name.encode("ascii"),
            float(encoded),
            int(ptype),
        )
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            self._conn.mav.heartbeat_send(18, 8, 0, 0, 0)
            msg = self._conn.recv_match(type="PARAM_VALUE", blocking=True, timeout=0.5)
            if msg is None:
                continue
            pid = msg.param_id if isinstance(msg.param_id, str) else msg.param_id.decode()
            if pid.rstrip("\x00") == name:
                return
        raise AutotuneError(f"PARAM_SET timeout for {name}")

    def _command_long(self, command: int, *params: float) -> None:
        assert self._conn is not None
        padded = list(params) + [0.0] * (7 - len(params))
        self._conn.mav.command_long_send(
            self.target_system,
            self.target_component,
            int(command),
            0,
            float(padded[0]),
            float(padded[1]),
            float(padded[2]),
            float(padded[3]),
            float(padded[4]),
            float(padded[5]),
            float(padded[6]),
        )

    def _set_px4_mode(self, main_mode: int, sub_mode: int) -> None:
        assert self._conn is not None
        # Match mission_service VehicleCommand layout (main/sub as plain floats).
        p1, p2, p3 = encode_px4_set_mode_params(main_mode=main_mode, sub_mode=sub_mode)
        self._command_long(MAV_CMD_DO_SET_MODE, p1, p2, p3)

    def _wait_custom_mode(
        self,
        main_mode: int,
        sub_mode: int,
        *,
        timeout_s: float,
        what: str,
    ) -> None:
        assert self._conn is not None
        deadline = time.monotonic() + timeout_s
        last_main, last_sub = -1, -1
        while time.monotonic() < deadline:
            self._conn.mav.heartbeat_send(18, 8, 0, 0, 0)
            msg = self._conn.recv_match(type="HEARTBEAT", blocking=True, timeout=0.5)
            if msg is None or msg.get_srcSystem() != self.target_system:
                continue
            last_main, last_sub = decode_px4_custom_mode(msg.custom_mode)
            if (last_main, last_sub) == (main_mode, sub_mode):
                return
        raise AutotuneError(
            f"{what} not engaged within {timeout_s:.0f} s "
            f"(last custom_mode main={last_main} sub={last_sub}; "
            f"want main={main_mode} sub={sub_mode})"
        )


def run_live_autotune(
    *,
    url: str = "udpout:127.0.0.1:14580",
    climb_alt_m: float | None = None,
    min_airspeed_mps: float | None = None,
    hold_settle_s: float | None = None,
    poll_interval_s: float = 1.0,
    timeout_s: float = 300.0,
    scale: float = 1.0,
) -> dict[str, float]:
    """Run one live Autotune episode against a reachable PX4 SITL."""
    _climb, aspd, settle = scaled_autotune_flight_targets(scale)
    link = PymavlinkAutotuneLink(url=url)
    return run_autotune_episode(
        link,
        climb_alt_m=effective_autotune_climb_m(scale, climb_alt_m),
        min_airspeed_mps=aspd if min_airspeed_mps is None else min_airspeed_mps,
        hold_settle_s=settle if hold_settle_s is None else hold_settle_s,
        poll_interval_s=poll_interval_s,
        timeout_s=timeout_s,
        scale=scale,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI: one live Autotune dump (JSON lines of name=value)."""
    import argparse
    import json
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="udpout:127.0.0.1:14580")
    parser.add_argument("--alt", type=float, default=30.0)
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args(argv)
    gains = run_live_autotune(url=args.url, climb_alt_m=args.alt, timeout_s=args.timeout)
    json.dump(gains, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
