"""Standalone FW Autotune service entrypoint (compose + local + CI).

One episode against a reachable PX4 SITL on MAVLink. Dual-speed bake is
orchestrated by ``scripts/run_autotune.sh``, which starts the stack and invokes
this module (via the ``fw_autotune`` compose service) once per speed factor.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from scripts.model_scale.autotune_runner import run_live_autotune
from scripts.model_scale.contract import scale_tag, validate_scale
from scripts.model_scale.param_bake import merge_autotune_gains

# Default inside the compose network; local host override via env/CLI.
DEFAULT_MAVLINK_URL = "udpout:127.0.0.1:14580"


@dataclass(frozen=True)
class ServiceConfig:
    scale: float
    url: str
    climb_alt_m: float
    timeout_s: float
    out_path: Path
    merge_into: Path | None


def parse_service_argv(
    argv: list[str] | None = None,
    *,
    environ: dict[str, str] | None = None,
) -> ServiceConfig:
    """Resolve CLI + env into a validated service config (pure; no flight)."""
    env = environ if environ is not None else dict(os.environ)
    parser = argparse.ArgumentParser(
        description="Headless FW Autotune episode (no mission_service).",
    )
    parser.add_argument(
        "--scale",
        type=float,
        default=None,
        help="MODEL_SCALE (default: env MODEL_SCALE or 1.0)",
    )
    parser.add_argument(
        "--url",
        default=None,
        help=f"MAVLink URL (default: env AUTOTUNE_MAVLINK_URL or {DEFAULT_MAVLINK_URL})",
    )
    parser.add_argument(
        "--alt",
        type=float,
        default=None,
        help="Climb altitude m (default: env AUTOTUNE_ALT_M or 30)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="Episode timeout s (default: env AUTOTUNE_TIMEOUT_S or 300)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Gain JSON path (default: env AUTOTUNE_OUT or artifacts/...)",
    )
    parser.add_argument(
        "--merge-into",
        type=Path,
        default=None,
        help="Optional baked .params to merge gains into",
    )
    args = parser.parse_args(argv)

    scale = validate_scale(float(args.scale if args.scale is not None else env.get("MODEL_SCALE", "1.0")))
    url = args.url or env.get("AUTOTUNE_MAVLINK_URL", DEFAULT_MAVLINK_URL)
    climb = float(args.alt if args.alt is not None else env.get("AUTOTUNE_ALT_M", "30"))
    timeout = float(args.timeout if args.timeout is not None else env.get("AUTOTUNE_TIMEOUT_S", "300"))
    tag = scale_tag(scale)
    default_out = Path(env.get("AUTOTUNE_OUT", f"artifacts/scale-bake/{tag}-gains.json"))
    out_path = Path(args.out) if args.out is not None else default_out
    merge_env = env.get("AUTOTUNE_MERGE_INTO", "").strip()
    merge_into: Path | None
    if args.merge_into is not None:
        merge_into = Path(args.merge_into)
    elif merge_env:
        merge_into = Path(merge_env)
    else:
        merge_into = None
    return ServiceConfig(
        scale=scale,
        url=url,
        climb_alt_m=climb,
        timeout_s=timeout,
        out_path=out_path,
        merge_into=merge_into,
    )


def write_gains_json(path: Path, gains: dict[str, float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(gains, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run_service(cfg: ServiceConfig) -> dict[str, float]:
    """Fly one Autotune episode and persist gains."""
    gains = run_live_autotune(
        url=cfg.url,
        climb_alt_m=cfg.climb_alt_m,
        timeout_s=cfg.timeout_s,
        scale=cfg.scale,
    )
    write_gains_json(cfg.out_path, gains)
    if cfg.merge_into is not None:
        base = cfg.merge_into.read_text(encoding="utf-8")
        cfg.merge_into.write_text(merge_autotune_gains(base, gains), encoding="utf-8")
    return gains


def main(argv: list[str] | None = None) -> int:
    cfg = parse_service_argv(argv)
    gains = run_service(cfg)
    json.dump(gains, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
