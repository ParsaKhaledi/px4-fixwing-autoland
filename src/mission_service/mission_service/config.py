"""Mission configuration: YAML + env overrides, validated at startup (fail fast).

``load_config`` returns an immutable :class:`MissionConfig` or raises
:class:`ConfigError` listing *every* problem found, so a bad file is fixed in
one go instead of one error per restart.
"""

from __future__ import annotations

import dataclasses
import math
import os
import struct
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

# Prefix for env overrides: MISSION_CFG__<SECTION>__<KEY>[__<SUBKEY>]
ENV_PREFIX = "MISSION_CFG__"
# Deprecated. Selects profile ``demo`` only when MISSION_CFG__PROFILE is unset.
# If both are set and they disagree, startup exits 2.
PX4_LAND_ENABLED_ALIAS = "MISSION_CFG__PX4_LAND__ENABLED"
PROFILE_ENV = "MISSION_CFG__PROFILE"
SUPPORTED_SCHEMA = 1
PROFILES = ("short", "demo", "rl")
FINAL_MODES = ("px4_mission_landing", "rl_full", "rl_land")
FINAL_ACTIONS = ("rtl", "hold")


class ConfigError(ValueError):
    """Raised when the mission configuration is missing or invalid."""


@dataclass(frozen=True)
class TakeoffCfg:
    alt_agl_m: float
    alt_tolerance_m: float


@dataclass(frozen=True)
class LoiterCfg:
    center_north_m: float
    center_east_m: float
    center_lat_deg: float | None
    center_lon_deg: float | None
    radius_m: float
    alt_agl_m: float
    radius_tolerance_m: float
    alt_tolerance_m: float


@dataclass(frozen=True)
class LandingTargetCfg:
    lat_deg: float
    lon_deg: float
    alt_amsl_m: float | None
    runway_heading_deg: float
    runway_length_m: float
    runway_width_m: float
    glide_slope_deg: float
    approach_gate_distance_m: float
    final_mode: str

    @property
    def runway_heading_rad(self) -> float:
        return math.radians(self.runway_heading_deg)

    @property
    def gate_height_m(self) -> float:
        """Height above touchdown of the approach gate on the glide slope."""
        return self.approach_gate_distance_m * math.tan(math.radians(self.glide_slope_deg))


@dataclass(frozen=True)
class ShortCfg:
    """Default mission: WP1 east of home, a level 1 km leg, then a 5° final.

    Offsets are metres east of the home used at upload. The touchdown is
    ``alt_agl_m / tan(glide)`` beyond WP2. It does not use ``landing_target``
    lat/lon, so the demo point can move without moving this flight.
    """

    wp1_east_m: float
    wp_separation_m: float
    alt_agl_m: float


@dataclass(frozen=True)
class DemoCfg:
    """Today's flown mission: loiter, two centreline waypoints, then RTL.

    Distances are metres before the demo touchdown, on the runway centreline.
    ``wp2_reach_m`` is how close we have to be before sending RTL. Passing the
    point also sends RTL. See mission.yaml. Only read when ``profile`` is ``demo``.
    """

    loiter_hold_s: float
    wp1_alt_agl_m: float
    wp1_distance_m: float
    wp2_alt_agl_m: float
    wp2_distance_m: float
    wp2_reach_m: float


@dataclass(frozen=True)
class HandoverGateCfg:
    along_tolerance_m: float
    cross_tolerance_m: float
    height_tolerance_m: float
    course_tolerance_deg: float
    min_airspeed_mps: float
    max_airspeed_mps: float


@dataclass(frozen=True)
class RlLimitsCfg:
    eas_min_mps: float
    eas_max_mps: float
    height_rate_min_mps: float
    height_rate_max_mps: float
    lateral_accel_max_mps2: float
    alt_min_m: float
    alt_max_m: float
    geofence_radius_m: float
    # Pitch safety net. Defaults match pitch_limits.py and the airframe.
    # On by default. The RL is trained to stay inside these boxes; this clamp
    # only catches a command that still steps outside them.
    pitch_clamp_enabled: bool
    pitch_min_deg: float
    pitch_max_deg: float
    pitch_final_min_deg: float
    pitch_final_max_deg: float
    pitch_flare_min_deg: float
    pitch_flare_max_deg: float
    pitch_rate_max_deg_s: float
    # Ceiling for RlCommand.throttle (normalised 0..1). Only used when the
    # command also flies pitch_direct. Same 0.35 the ground env trains with.
    throttle_max: float


@dataclass(frozen=True)
class RlInterfaceCfg:
    observation_rate_hz: float
    status_rate_hz: float
    min_command_rate_hz: float
    command_timeout_s: float
    max_command_age_s: float
    max_future_skew_s: float
    warmup_commands: int
    takeover_timeout_s: float
    limits: RlLimitsCfg


@dataclass(frozen=True)
class FailsafeCfg:
    rl_lost_loiter_s: float
    final_action: str
    max_rl_attempts: int


@dataclass(frozen=True)
class TimeoutsCfg:
    px4_link_s: float
    preflight_s: float
    arm_s: float
    takeoff_s: float
    loiter_capture_s: float
    offboard_switch_s: float
    landing_s: float
    disarm_s: float


@dataclass(frozen=True)
class PreflightCfg:
    max_eph_m: float
    max_epv_m: float
    require_param_readback: bool
    require_mission_upload: bool


@dataclass(frozen=True)
class RetriesCfg:
    command_attempts: int
    command_retry_s: float


@dataclass(frozen=True)
class MissionConfig:
    """Complete, validated mission configuration.

    ``profile`` is the only selector: ``short`` (default), ``demo`` (the flown
    loiter-and-RTL mission), or ``rl`` (handshake, Offboard, ``final_mode``).
    """

    profile: str
    takeoff: TakeoffCfg
    loiter: LoiterCfg
    landing_target: LandingTargetCfg
    short: ShortCfg
    demo: DemoCfg
    handover_gate: HandoverGateCfg
    rl_interface: RlInterfaceCfg
    failsafe: FailsafeCfg
    timeouts: TimeoutsCfg
    preflight: PreflightCfg
    retries: RetriesCfg

    def command_takeoff_alt_agl_m(self) -> float:
        """Altitude the takeoff command climbs to.

        The short profile uses one number for takeoff, WP1 and WP2. Demo and
        RL keep ``takeoff.alt_agl_m`` (the loiter altitude).
        """
        if self.profile == "short":
            return self.short.alt_agl_m
        return self.takeoff.alt_agl_m


def _coerce(raw: str, current: Any) -> Any:
    """Convert an env string to the type of the value it overrides."""
    lowered = raw.strip().lower()
    if lowered in ("null", "none", ""):
        return None
    if isinstance(current, bool):
        if lowered in ("1", "true", "yes", "on"):
            return True
        if lowered in ("0", "false", "no", "off"):
            return False
        raise ConfigError(f"cannot parse boolean from {raw!r}")
    if isinstance(current, int):
        return int(raw)
    if isinstance(current, float) or current is None:
        try:
            return float(raw)
        except ValueError:
            return raw if current is None else _raise(f"cannot parse number from {raw!r}")
    return raw


def _raise(msg: str) -> Any:
    raise ConfigError(msg)


def apply_env_overrides(data: dict[str, Any], env: Mapping[str, str]) -> list[str]:
    """Apply ``MISSION_CFG__A__B=value`` overrides in place; return applied keys."""
    applied: list[str] = []
    for name, value in sorted(env.items()):
        if not name.startswith(ENV_PREFIX):
            continue
        path = [p.lower() for p in name[len(ENV_PREFIX) :].split("__") if p]
        node: Any = data
        for part in path[:-1]:
            if not isinstance(node, dict) or part not in node:
                raise ConfigError(f"env override {name}: unknown section {part!r}")
            node = node[part]
        leaf = path[-1] if path else ""
        if not isinstance(node, dict) or leaf not in node:
            raise ConfigError(f"env override {name}: unknown key {leaf!r}")
        node[leaf] = _coerce(value, node[leaf])
        applied.append(".".join(path))
    return applied


def _section(data: Mapping[str, Any], key: str, errors: list[str]) -> dict[str, Any]:
    value = data.get(key)
    if not isinstance(value, dict):
        errors.append(f"missing section '{key}'")
        return {}
    return value


def _build(cls: type, values: Mapping[str, Any], name: str, errors: list[str], **extra: Any) -> Any:
    """Instantiate a dataclass, recording missing/unknown keys instead of raising."""
    types = {f.name: f.type for f in dataclasses.fields(cls)}
    fields = [f for f in types if f not in extra]
    missing = [f for f in fields if f not in values]
    unknown = [k for k in values if k not in types]
    for f in missing:
        errors.append(f"{name}.{f} is missing")
    for k in unknown:
        errors.append(f"{name}.{k} is not a known key")
    if missing:
        return None
    kwargs = {f: values[f] for f in fields}
    kwargs.update(extra)
    for f in fields:
        default_type = types[f]
        v = kwargs[f]
        if default_type in ("float", "float | None") and isinstance(v, int) and not isinstance(v, bool):
            kwargs[f] = float(v)
    return cls(**kwargs)


def _check(cond: bool, msg: str, errors: list[str]) -> None:
    if not cond:
        errors.append(msg)


def _num(v: Any) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)


def validate(cfg: MissionConfig) -> list[str]:
    """Return a list of semantic problems (empty when the config is usable)."""
    e: list[str] = []
    # Every numeric field must be a finite number. ``profile`` is a string.
    if cfg.profile not in PROFILES:
        e.append(f"profile must be one of {PROFILES}, got {cfg.profile!r}")
    for section_name in cfg.__dataclass_fields__:
        section = getattr(cfg, section_name)
        if not dataclasses.is_dataclass(section):
            continue
        for fname in section.__dataclass_fields__:
            v = getattr(section, fname)
            ftype = section.__dataclass_fields__[fname].type
            if ftype in ("float", "int") and not _num(v):
                e.append(f"{section_name}.{fname} must be a finite number, got {v!r}")
            if ftype == "bool" and not isinstance(v, bool):
                e.append(f"{section_name}.{fname} must be true/false, got {v!r}")
    if e:
        return e
    t, lo, lt, hg, rl, fs = (
        cfg.takeoff,
        cfg.loiter,
        cfg.landing_target,
        cfg.handover_gate,
        cfg.rl_interface,
        cfg.failsafe,
    )
    lim = rl.limits
    _check(10.0 <= t.alt_agl_m <= 300.0, "takeoff.alt_agl_m must be in [10, 300]", e)
    _check(t.alt_tolerance_m > 0, "takeoff.alt_tolerance_m must be > 0", e)
    _check(30.0 <= lo.radius_m <= 1000.0, "loiter.radius_m must be in [30, 1000]", e)
    _check(lo.alt_agl_m >= t.alt_agl_m, "loiter.alt_agl_m must be >= takeoff.alt_agl_m", e)
    _check(lo.alt_agl_m <= lim.alt_max_m, "loiter.alt_agl_m must be <= rl_interface.limits.alt_max_m", e)
    _check(
        (lo.center_lat_deg is None) == (lo.center_lon_deg is None),
        "loiter.center_lat_deg and center_lon_deg must both be set or both null",
        e,
    )
    if lo.center_lat_deg is not None:
        _check(_num(lo.center_lat_deg) and -90 <= lo.center_lat_deg <= 90, "loiter.center_lat_deg out of range", e)
    if lo.center_lon_deg is not None:
        _check(_num(lo.center_lon_deg) and -180 <= lo.center_lon_deg <= 180, "loiter.center_lon_deg out of range", e)
    _check(-90 <= lt.lat_deg <= 90, "landing_target.lat_deg out of range", e)
    _check(-180 <= lt.lon_deg <= 180, "landing_target.lon_deg out of range", e)
    _check(lt.alt_amsl_m is None or _num(lt.alt_amsl_m), "landing_target.alt_amsl_m must be a number or null", e)
    _check(0 <= lt.runway_heading_deg < 360, "landing_target.runway_heading_deg must be in [0, 360)", e)
    _check(2.0 <= lt.glide_slope_deg <= 12.0, "landing_target.glide_slope_deg must be in [2, 12]", e)
    _check(
        100.0 <= lt.approach_gate_distance_m <= 3000.0,
        "landing_target.approach_gate_distance_m must be in [100, 3000]",
        e,
    )
    _check(lt.final_mode in FINAL_MODES, f"landing_target.final_mode must be one of {FINAL_MODES}", e)
    sh = cfg.short
    _check(100.0 <= sh.wp1_east_m <= 2000.0, "short.wp1_east_m must be in [100, 2000]", e)
    _check(100.0 <= sh.wp_separation_m <= 5000.0, "short.wp_separation_m must be in [100, 5000]", e)
    _check(10.0 <= sh.alt_agl_m <= 300.0, "short.alt_agl_m must be in [10, 300]", e)
    # The demo block is the flown loiter-and-RTL mission. Checked even when
    # another profile is selected, so a shared file cannot drift.
    pl = cfg.demo
    _check(pl.loiter_hold_s >= 5.0, "demo.loiter_hold_s must be >= 5 s", e)
    _check(
        pl.wp1_alt_agl_m > pl.wp2_alt_agl_m >= 10.0,
        "demo waypoint altitudes must be wp1 > wp2 >= 10 m",
        e,
    )
    _check(pl.wp1_alt_agl_m < lo.alt_agl_m, "demo.wp1_alt_agl_m must be below the loiter altitude", e)
    _check(pl.wp2_distance_m >= 100.0, "demo.wp2_distance_m must be >= 100 m", e)
    _check(5.0 <= pl.wp2_reach_m <= 40.0, "demo.wp2_reach_m must be 5 to 40 m", e)
    _check(
        pl.wp1_distance_m >= pl.wp2_distance_m + 150.0,
        "demo.wp1_distance_m must be at least 150 m further out than wp2",
        e,
    )
    _check(lt.runway_length_m > 0 and lt.runway_width_m > 0, "runway length/width must be > 0", e)
    _check(hg.min_airspeed_mps < hg.max_airspeed_mps, "handover_gate airspeed min must be < max", e)
    _check(
        hg.along_tolerance_m > 0 and hg.cross_tolerance_m > 0 and hg.height_tolerance_m > 0,
        "handover_gate tolerances must be > 0",
        e,
    )
    _check(0 < hg.course_tolerance_deg <= 90, "handover_gate.course_tolerance_deg must be in (0, 90]", e)
    _check(1.0 <= rl.observation_rate_hz <= 100.0, "rl_interface.observation_rate_hz must be in [1, 100]", e)
    _check(0.2 <= rl.status_rate_hz <= 20.0, "rl_interface.status_rate_hz must be in [0.2, 20]", e)
    _check(rl.min_command_rate_hz > 0, "rl_interface.min_command_rate_hz must be > 0", e)
    _check(
        rl.command_timeout_s >= 1.0 / rl.min_command_rate_hz if rl.min_command_rate_hz > 0 else False,
        "rl_interface.command_timeout_s must be >= 1/min_command_rate_hz",
        e,
    )
    _check(
        0 < rl.max_command_age_s <= rl.command_timeout_s,
        "rl_interface.max_command_age_s must be in (0, command_timeout_s]",
        e,
    )
    _check(rl.max_future_skew_s >= 0, "rl_interface.max_future_skew_s must be >= 0", e)
    _check(rl.warmup_commands >= 1, "rl_interface.warmup_commands must be >= 1", e)
    _check(rl.takeover_timeout_s > 0, "rl_interface.takeover_timeout_s must be > 0", e)
    _check(0 < lim.eas_min_mps < lim.eas_max_mps, "limits: 0 < eas_min_mps < eas_max_mps required", e)
    _check(
        lim.height_rate_min_mps < 0 < lim.height_rate_max_mps,
        "limits: height_rate_min_mps < 0 < height_rate_max_mps required",
        e,
    )
    _check(0 < lim.lateral_accel_max_mps2 <= 15.0, "limits.lateral_accel_max_mps2 must be in (0, 15]", e)
    _check(0 <= lim.alt_min_m < lim.alt_max_m, "limits: 0 <= alt_min_m < alt_max_m required", e)
    _check(
        lim.alt_min_m <= lt.gate_height_m + hg.height_tolerance_m,
        "limits.alt_min_m is above the approach gate: the RL could never reach the gate",
        e,
    )
    _check(
        lim.geofence_radius_m > lt.approach_gate_distance_m,
        "limits.geofence_radius_m must be larger than the approach gate distance",
        e,
    )
    _check(isinstance(lim.pitch_clamp_enabled, bool), "limits.pitch_clamp_enabled must be true/false", e)
    _check(lim.pitch_min_deg < lim.pitch_max_deg, "limits: pitch_min_deg < pitch_max_deg required", e)
    _check(
        lim.pitch_final_min_deg < lim.pitch_final_max_deg,
        "limits: pitch_final_min_deg < pitch_final_max_deg required",
        e,
    )
    _check(
        lim.pitch_flare_min_deg < lim.pitch_flare_max_deg,
        "limits: pitch_flare_min_deg < pitch_flare_max_deg required",
        e,
    )
    _check(lim.pitch_rate_max_deg_s > 0, "limits.pitch_rate_max_deg_s must be > 0", e)
    _check(0.0 < lim.throttle_max <= 1.0, "limits.throttle_max must be in (0, 1]", e)
    _check(
        lim.pitch_min_deg <= lim.pitch_final_min_deg and lim.pitch_final_max_deg <= lim.pitch_max_deg,
        "limits: the FINAL pitch box must lie inside the global box",
        e,
    )
    _check(fs.final_action in FINAL_ACTIONS, f"failsafe.final_action must be one of {FINAL_ACTIONS}", e)
    _check(fs.max_rl_attempts >= 1, "failsafe.max_rl_attempts must be >= 1", e)
    _check(fs.rl_lost_loiter_s >= 0, "failsafe.rl_lost_loiter_s must be >= 0", e)
    for fname in cfg.timeouts.__dataclass_fields__:
        _check(getattr(cfg.timeouts, fname) > 0, f"timeouts.{fname} must be > 0", e)
    _check(cfg.preflight.max_eph_m > 0 and cfg.preflight.max_epv_m > 0, "preflight eph/epv must be > 0", e)
    _check(cfg.retries.command_attempts >= 1, "retries.command_attempts must be >= 1", e)
    _check(cfg.retries.command_retry_s > 0, "retries.command_retry_s must be > 0", e)
    return e


def config_from_dict(data: Mapping[str, Any]) -> MissionConfig:
    """Build and validate a :class:`MissionConfig` from an already-parsed mapping."""
    errors: list[str] = []
    if data.get("schema_version") != SUPPORTED_SCHEMA:
        errors.append(f"schema_version must be {SUPPORTED_SCHEMA}, got {data.get('schema_version')!r}")
    profile_raw = data.get("profile")
    profile = profile_raw.strip().lower() if isinstance(profile_raw, str) else ""
    if profile not in PROFILES:
        errors.append(f"profile must be one of {PROFILES}, got {profile_raw!r}")
    rl_raw = _section(data, "rl_interface", errors)
    limits = _build(RlLimitsCfg, _section(rl_raw, "limits", errors) if rl_raw else {}, "rl_interface.limits", errors)
    rl_values = {k: v for k, v in rl_raw.items() if k != "limits"}
    sections = {
        "takeoff": _build(TakeoffCfg, _section(data, "takeoff", errors), "takeoff", errors),
        "loiter": _build(LoiterCfg, _section(data, "loiter", errors), "loiter", errors),
        "landing_target": _build(LandingTargetCfg, _section(data, "landing_target", errors), "landing_target", errors),
        "short": _build(ShortCfg, _section(data, "short", errors), "short", errors),
        "demo": _build(DemoCfg, _section(data, "demo", errors), "demo", errors),
        "handover_gate": _build(HandoverGateCfg, _section(data, "handover_gate", errors), "handover_gate", errors),
        "rl_interface": _build(RlInterfaceCfg, rl_values, "rl_interface", errors, limits=limits)
        if limits is not None
        else None,
        "failsafe": _build(FailsafeCfg, _section(data, "failsafe", errors), "failsafe", errors),
        "timeouts": _build(TimeoutsCfg, _section(data, "timeouts", errors), "timeouts", errors),
        "preflight": _build(PreflightCfg, _section(data, "preflight", errors), "preflight", errors),
        "retries": _build(RetriesCfg, _section(data, "retries", errors), "retries", errors),
    }
    unknown_top = set(data) - set(sections) - {"schema_version", "profile"}
    errors.extend(f"unknown top-level section '{k}'" for k in sorted(unknown_top))
    if errors or any(v is None for v in sections.values()) or profile not in PROFILES:
        raise ConfigError("invalid mission config:\n  - " + "\n  - ".join(errors or ["incomplete"]))
    cfg = MissionConfig(profile=profile, **sections)
    problems = validate(cfg)
    if problems:
        raise ConfigError("invalid mission config:\n  - " + "\n  - ".join(problems))
    return cfg


def _env_lookup(env: Mapping[str, str], name: str) -> str | None:
    """Return the value of ``name``, matching the key case-insensitively."""
    target = name.upper()
    for key, value in env.items():
        if key.upper() == target:
            return value
    return None


def _apply_profile_alias(data: dict[str, Any], env: Mapping[str, str]) -> dict[str, str]:
    """Honour the deprecated ENABLED alias and drop it from the override env.

    ``true`` selects ``demo`` only when ``MISSION_CFG__PROFILE`` was not set.
    Both set and disagreeing is a :class:`ConfigError`. ``false`` with an
    explicit ``demo`` profile is the same disagreement.
    """
    alias_raw = _env_lookup(env, PX4_LAND_ENABLED_ALIAS)
    profile_raw = _env_lookup(env, PROFILE_ENV)
    filtered = {k: v for k, v in env.items() if k.upper() != PX4_LAND_ENABLED_ALIAS}
    if alias_raw is None or alias_raw.strip() == "":
        return filtered
    wants_demo = _coerce(alias_raw, True)
    if not isinstance(wants_demo, bool):
        raise ConfigError(f"{PX4_LAND_ENABLED_ALIAS} must be true or false")
    profile_set = profile_raw is not None and profile_raw.strip() != ""
    if profile_set:
        chosen = profile_raw.strip().lower() if profile_raw is not None else ""
        if wants_demo and chosen != "demo":
            raise ConfigError(f"{PX4_LAND_ENABLED_ALIAS}=true disagrees with {PROFILE_ENV}={chosen}")
        if not wants_demo and chosen == "demo":
            raise ConfigError(f"{PX4_LAND_ENABLED_ALIAS}=false disagrees with {PROFILE_ENV}=demo")
    elif wants_demo:
        data["profile"] = "demo"
    return filtered


def load_config(path: str | os.PathLike[str], env: Mapping[str, str] | None = None) -> MissionConfig:
    """Load YAML from ``path``, apply env overrides, validate, return the config."""
    p = Path(path)
    if not p.is_file():
        raise ConfigError(f"mission config not found: {p}")
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"mission config is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError("mission config must be a YAML mapping")
    source: Mapping[str, str] = os.environ if env is None else env
    apply_env_overrides(data, _apply_profile_alias(data, source))
    cfg = config_from_dict(data)
    return _scale_eas_for_model_scale(cfg, source)


def _as_f32(value: float) -> float:
    """Match PX4 float32 param storage (MAVLink read-back)."""
    return float(struct.unpack("f", struct.pack("f", float(value)))[0])


def _scale_eas_for_model_scale(cfg: MissionConfig, env: Mapping[str, str]) -> MissionConfig:
    """When MODEL_SCALE≠1 and EAS is still the stock 12–20 box, track ×√S.

    ``e2e_runner`` already exports scaled EAS; those values are left alone.
    """
    raw = _env_lookup(env, "MODEL_SCALE")
    if raw is None or raw.strip() == "":
        return cfg
    try:
        scale = float(raw)
    except ValueError:
        return cfg
    if abs(scale - 1.0) <= 1e-12:
        return cfg
    lim = cfg.rl_interface.limits
    if abs(lim.eas_min_mps - 12.0) > 1e-9 or abs(lim.eas_max_mps - 20.0) > 1e-9:
        return cfg
    speed = math.sqrt(scale)
    # Match PX4 float32 FW_AIRSPD_* so eas_max is not above the read-back max.
    fw_min = _as_f32(10.0 * speed)
    fw_max = _as_f32(20.0 * speed)
    eas_min = max(_as_f32(12.0 * speed), fw_min)
    eas_max = min(_as_f32(20.0 * speed), fw_max)
    new_lim = dataclasses.replace(
        lim,
        eas_min_mps=eas_min,
        eas_max_mps=eas_max,
    )
    new_rl = dataclasses.replace(cfg.rl_interface, limits=new_lim)
    return dataclasses.replace(cfg, rl_interface=new_rl)
