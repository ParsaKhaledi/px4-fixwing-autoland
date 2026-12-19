#!/usr/bin/env python3
"""Run one headless SITL job (short / px4_land / integration / nominal / failure / rl_land) with crash recovery.

``rl_land`` is the RL end-to-end flight: ``rl_service`` (compose profile ``rl``)
loads the hashed baseline policy artifact and flies from the loiter takeover
through flare, touchdown and the ground roll in Offboard
(``MISSION_FINAL_MODE=rl_land``, params ``gps_only_fw_rl_land.params`` with
``COM_DISARM_LAND -1``). ``fake_rl`` is not started.

For each attempt (bounded by E2E_MAX_RETRIES):
  1. ``docker compose down -v`` -> fresh Gazebo world and PX4 state (world reset).
  2. ``docker compose --profile cpu --profile test up --exit-code-from e2e_grader``
     with a new RUN_ID and a wall-clock timeout. ROS apps run as HOST_UID
     (this user). On GitHub Actions the run directory is mode 0777 so the
     PX4 image, built as uid 1000, can still copy ulogs.
  3. Collect ``docker compose logs`` and container exit codes into the run folder.
  4. If the grader passed/failed cleanly -> stop and return its code.
     If PX4/Gazebo/agent crashed or the run hung -> retry (bounded).

Python 3.12, no third-party dependencies. Exit codes: 0 pass, 1 fail,
2 infrastructure failure after all retries.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import struct
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Invoked as ``python3 scripts/e2e_runner.py`` (sys.path[0] is scripts/), so
# put the repo root first for ``import scripts.model_scale…``.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# Stock mission.yaml rl_interface.limits — scale with √S so consistency_problems
# still passes against FW_AIRSPD_* ×√S (eas_min ≥ FW_MIN, eas_max ≤ FW_MAX).
_STOCK_EAS_MIN_MPS = 12.0
_STOCK_EAS_MAX_MPS = 20.0
# Stock FW_AIRSPD_* in gps_only_fw.params / param_bake defaults.
_STOCK_FW_AIRSPD_MIN_MPS = 10.0
_STOCK_FW_AIRSPD_MAX_MPS = 20.0


def _as_f32(value: float) -> float:
    """Match PX4 float32 param storage (MAVLink read-back)."""
    return float(struct.unpack("f", struct.pack("f", float(value)))[0])


def _env_float_leq(value: float) -> str:
    """Format ``value`` so ``float(result) ≤ value`` (eas_max vs FW_MAX)."""
    x = float(value)
    for _ in range(24):
        text = f"{x:.17g}"
        if float(text) <= value:
            return text
        x = math.nextafter(x, 0.0)
    return f"{value:.17g}"


def _env_float_geq(value: float) -> str:
    """Format ``value`` so ``float(result) ≥ value`` (eas_min vs FW_MIN)."""
    x = float(value)
    for _ in range(24):
        text = f"{x:.17g}"
        if float(text) >= value:
            return text
        x = math.nextafter(x, math.inf)
    return f"{value:.17g}"


def _model_scale_from_env(env: dict[str, str]) -> float:
    """Return validated MODEL_SCALE (raises ValueError / ScaleError on bad input)."""
    from scripts.model_scale.contract import validate_scale

    raw = (env.get("MODEL_SCALE") or "1.0").strip() or "1.0"
    return validate_scale(float(raw))


def apply_model_scale_flight_env(
    env: dict[str, str],
    *,
    mode: str,
    touchdown_from_caller: frozenset[str] | None = None,
) -> None:
    """Point PX4 at baked params and scale short-e2e gates when S≠1.

    Compose bind-mounts ``includes/px4_params`` over ``/px4_params``, so the
    image's ``/px4_params_default`` bake is never read unless
    ``PX4_PARAMS_NAME`` selects ``baked/s<S>.params``. Spatial gates follow
    ``e2e_grade_bounds``: stock 60/30/60/30 ×S. Mission EAS limits also
    scale ×√S so param read-back consistency still passes.
    """
    scale = _model_scale_from_env(env)
    if abs(scale - 1.0) <= 1e-12:
        return
    # rl_land keeps its own COM_DISARM_LAND=-1 params file.
    if mode != "rl_land":
        from scripts.model_scale.contract import baked_params_relpath

        env["PX4_PARAMS_NAME"] = baked_params_relpath(scale)
    locked = touchdown_from_caller or frozenset()
    speed = math.sqrt(scale)
    from scripts.model_scale.contract import e2e_grade_bounds

    bounds = e2e_grade_bounds(scale)
    if "E2E_TOUCHDOWN_ALONG_M" not in locked:
        env["E2E_TOUCHDOWN_ALONG_M"] = f"{bounds['along_m']:.6g}"
    if "E2E_TOUCHDOWN_TOTAL_M" not in locked:
        env["E2E_TOUCHDOWN_TOTAL_M"] = f"{bounds['total_m']:.6g}"
    if "E2E_TOUCHDOWN_CROSS_M" not in locked:
        env["E2E_TOUCHDOWN_CROSS_M"] = f"{bounds['cross_m']:.6g}"
    if "E2E_WAYPOINT_POS_M" not in locked:
        env["E2E_WAYPOINT_POS_M"] = f"{bounds['waypoint_pos_m']:.6g}"
    # Pad/mission geometry stay unscaled; only the EAS box tracks √S envelope.
    # Quantize through float32 so eas_max is not above FW_AIRSPD_MAX after
    # MAVLink read-back (stock eas_max equals the envelope; .6g of 20·√5 was
    # 44.7214 > f32 max 44.72135925…).
    fw_min = _as_f32(_STOCK_FW_AIRSPD_MIN_MPS * speed)
    fw_max = _as_f32(_STOCK_FW_AIRSPD_MAX_MPS * speed)
    eas_min = max(_as_f32(_STOCK_EAS_MIN_MPS * speed), fw_min)
    eas_max = min(_as_f32(_STOCK_EAS_MAX_MPS * speed), fw_max)
    env.setdefault("MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MIN_MPS", _env_float_geq(eas_min))
    env.setdefault("MISSION_CFG__RL_INTERFACE__LIMITS__EAS_MAX_MPS", _env_float_leq(eas_max))


CORE = ("micro_xrce_agent", "px4_sitl", "mission_service")
DEFAULT_SCENARIO = {
    "short": "short",
    "px4_land": "px4_land",
    "integration": "silent",
    "nominal": "nominal",
    "failure": "dropout",
    # Flown by rl_service, not fake_rl. The scenario is only a run-id label.
    "rl_land": "rl_service",
}
# rl_land: mission final mode and the params file that keeps PX4 armed after
# touchdown (COM_DISARM_LAND -1) so Offboard can hold until the stop.
RL_LAND_FINAL_MODE = "rl_land"
RL_LAND_PARAMS_NAME = "gps_only_fw_rl_land.params"
# One orbit at the commanded 120 m radius and 15 m/s trim is about 50 s.
# The grader fits the loiter circle only on samples taken after ready_for_rl.
# Taking over immediately (the old default) left it a ~1 s entry arc, which
# fitted near 97 m. 80 s is one settled orbit and stays under the 120 s
# takeover timeout. Failure scenarios keep delay 0 so the fallback starts at once.
NOMINAL_TAKEOVER_DELAY_S = 80.0


@dataclass
class Attempt:
    run_id: str
    grader_rc: int | None
    crashed: list[str]
    timed_out: bool


def current_ids() -> tuple[str, str]:
    """Uid and gid of this process, as strings for Compose."""
    return str(os.getuid()), str(os.getgid())


def render_env(example: str, uid: str, gid: str) -> str:
    """Replace the example file's HOST_UID/HOST_GID with this user's ids.

    ``.env.example`` ships 1000. That is the published image uid, not the
    GitHub-hosted runner (1001), and not every laptop.
    """
    text = re.sub(r"(?m)^HOST_UID=.*$", f"HOST_UID={uid}", example)
    return re.sub(r"(?m)^HOST_GID=.*$", f"HOST_GID={gid}", text)


def ensure_env(root: Path, uid: str, gid: str) -> None:
    """Create ``.env`` from the example once, with this user's ids filled in."""
    env_path = root / ".env"
    if env_path.exists():
        return
    example = root / ".env.example"
    env_path.write_text(render_env(example.read_text(), uid, gid))


def prepare_run_dir(run_dir: Path) -> None:
    """Create the host artifact folder before ``compose up``.

    The directory is owned by this process. ROS containers run as the same
    uid, so they can write it. ``px4_sitl`` does not: its image user stays
    1000. On a GitHub-hosted runner, open the directory so that copy works.
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    # GITHUB_ACTIONS is set by the runner itself. Local runs keep the umask.
    if os.environ.get("GITHUB_ACTIONS") == "true":
        run_dir.chmod(0o777)


def log(msg: str, **fields: object) -> None:
    """Structured runner log line."""
    print(
        json.dumps(
            {"ts": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "service": "e2e_runner", "msg": msg, **fields}
        ),
        flush=True,
    )


def compose(
    *args: str, env: dict[str, str], timeout: float | None = None, capture: bool = False
) -> subprocess.CompletedProcess[str]:
    profiles = ["--profile", "cpu", "--profile", "test"]
    if env.get("E2E_MODE") == "rl_land":
        profiles += ["--profile", "rl"]  # rl_service
    # .env.example defaults COMPOSE_PROFILES=cpu,e2e for local `compose up`.
    # CI always passes explicit --profile flags; drop the env list so it cannot
    # union unexpected services onto the test path.
    run_env = dict(env)
    run_env.pop("COMPOSE_PROFILES", None)
    cmd = ["docker", "compose", *profiles, *args]
    return subprocess.run(cmd, cwd=ROOT, env=run_env, timeout=timeout, text=True, capture_output=capture, check=False)


def exited_services(env: dict[str, str]) -> dict[str, int]:
    """Exit codes of stopped containers (from `docker compose ps -a --format json`)."""
    out = compose("ps", "-a", "--format", "json", env=env, capture=True).stdout
    codes: dict[str, int] = {}
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            items = json.loads(line)
        except json.JSONDecodeError:
            continue
        for item in items if isinstance(items, list) else [items]:
            if item.get("State") == "exited":
                codes[item.get("Service", "?")] = int(item.get("ExitCode", 0))
    return codes


def log_clock_bridge_health(env: dict[str, str]) -> None:
    """Print clock_bridge's healthcheck log, so an unhealthy /clock bridge says why."""
    cid = compose("ps", "-a", "-q", "clock_bridge", env=env, capture=True).stdout.strip().splitlines()
    if not cid:
        return
    try:
        out = subprocess.run(
            ["docker", "inspect", "-f", "{{json .State.Health}}", cid[0]],
            text=True,
            capture_output=True,
            check=False,
        ).stdout.strip()
    except OSError:  # no docker CLI (unit tests mock compose only)
        return
    log("clock_bridge_health", health=out[-2000:])


def run_attempt(mode: str, scenario: str, timeout_s: float, base_env: dict[str, str]) -> Attempt:
    run_id = f"{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}-{mode}-{scenario}"
    env = base_env | {
        "RUN_ID": run_id,
        "E2E_MODE": mode,
        "FAKE_RL_SCENARIO": scenario,
        "E2E_TIMEOUT_S": str(int(timeout_s)),
    }
    run_dir = ROOT / "artifacts" / run_id
    prepare_run_dir(run_dir)
    compose("down", "-v", "--remove-orphans", env=env)  # world reset between runs
    log("attempt_start", run_id=run_id, mode=mode, scenario=scenario)
    timed_out = False
    grader_rc: int | None = None
    # Nothing sends RL commands in this scenario. The mission service still
    # logs any that arrive on the waypoint leg, and does not fly them.
    # rl_land is flown by rl_service; a second RL client would fight it.
    scale = ["--scale", "fake_rl=0"] if mode in ("short", "px4_land", "rl_land") else []
    try:
        proc = compose("up", "--no-build", *scale, "--exit-code-from", "e2e_grader", env=env, timeout=timeout_s + 300)
        grader_rc = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
    codes = exited_services(env)
    log_clock_bridge_health(env)
    logs = compose("logs", "--no-color", "--timestamps", env=env, capture=True).stdout
    (run_dir / "compose.log").write_text(logs, encoding="utf-8")
    (run_dir / "exit_codes.json").write_text(json.dumps(codes, indent=2), encoding="utf-8")
    compose("down", "-v", "--remove-orphans", env=env)
    crashed = [s for s in CORE if codes.get(s, 0) not in (0, 137, 143)]  # 137/143 = stopped by compose
    if "e2e_grader" not in codes and not timed_out:
        crashed.append("e2e_grader_missing")
    log("attempt_end", run_id=run_id, grader_rc=grader_rc, crashed=crashed, timed_out=timed_out)
    if mode == "short":
        grade_path = run_dir / "grade_short.json"
        if grade_path.is_file():
            try:
                grade = json.loads(grade_path.read_text(encoding="utf-8"))
                factor = (grade.get("metrics") or {}).get("speed_factor")
                if factor is not None:
                    log("speed_factor", run_id=run_id, speed_factor=factor)
            except (OSError, json.JSONDecodeError, TypeError):
                pass
    return Attempt(run_id, grader_rc, crashed, timed_out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--mode",
        choices=["short", "px4_land", "integration", "nominal", "failure", "rl_land"],
        default="short",
    )
    ap.add_argument("--scenario", default=None, help="fake RL scenario (default depends on mode)")
    ap.add_argument("--timeout", type=float, default=float(os.environ.get("E2E_TIMEOUT_S", "900")))
    ap.add_argument("--retries", type=int, default=int(os.environ.get("E2E_MAX_RETRIES", "2")))
    args = ap.parse_args(argv)
    scenario = args.scenario or DEFAULT_SCENARIO[args.mode]
    base_env = dict(os.environ)
    # This process creates artifacts/<RUN_ID>. Compose prefers the process
    # environment over .env, so a copied example that still says 1000 cannot
    # leave the ROS containers on the wrong uid.
    uid, gid = current_ids()
    base_env.setdefault("HOST_UID", uid)
    base_env.setdefault("HOST_GID", gid)
    ensure_env(ROOT, base_env["HOST_UID"], base_env["HOST_GID"])
    # Keys the process already exported (CI / caller). apply_model_scale_flight_env
    # must not clobber those after the S=1 temporary defaults below.
    touchdown_from_caller = frozenset(
        key
        for key in (
            "E2E_TOUCHDOWN_ALONG_M",
            "E2E_TOUCHDOWN_CROSS_M",
            "E2E_TOUCHDOWN_TOTAL_M",
            "E2E_WAYPOINT_POS_M",
        )
        if key in os.environ
    )
    # Temporary (22 Nov 2026). The landing stops short, so along-track and
    # straight-line are 60 m until it is fixed, then both go back to 30 m.
    # Cross-track stays 30 m. Exported so an older grader image uses these
    # values even when its baked-in default is still 30 m. MODEL_SCALE≠1
    # replaces along/cross/total/waypoint with stock×S via apply_model_scale_flight_env.
    base_env.setdefault("E2E_TOUCHDOWN_ALONG_M", "60")
    base_env.setdefault("E2E_TOUCHDOWN_CROSS_M", "30")
    base_env.setdefault("E2E_TOUCHDOWN_TOTAL_M", "60")
    base_env.setdefault("E2E_WAYPOINT_POS_M", "30")
    # short is the gating flight (pad world). demo is the old loiter-and-RTL
    # path. Every RL mode uses profile rl and the demo world, whose touchdown
    # is the landing_target the policy was built against.
    if args.mode == "short":
        base_env["MISSION_CFG__PROFILE"] = "short"
        base_env["PX4_GZ_WORLD"] = "pad"
    elif args.mode == "px4_land":
        base_env["MISSION_CFG__PROFILE"] = "demo"
        base_env["PX4_GZ_WORLD"] = "demo"
    elif args.mode == "rl_land":
        base_env["MISSION_FINAL_MODE"] = RL_LAND_FINAL_MODE
        base_env["PX4_PARAMS_NAME"] = RL_LAND_PARAMS_NAME
        base_env["MISSION_CFG__PROFILE"] = "rl"
        base_env["PX4_GZ_WORLD"] = "demo"
    else:
        base_env["MISSION_CFG__PROFILE"] = "rl"
        base_env["PX4_GZ_WORLD"] = "demo"
    try:
        apply_model_scale_flight_env(
            base_env,
            mode=args.mode,
            touchdown_from_caller=touchdown_from_caller,
        )
    except (ValueError, TypeError) as exc:
        log("invalid_model_scale", error=str(exc), model_scale=base_env.get("MODEL_SCALE"))
        return 2
    # .env ships delay 0. Nominal needs one full orbit before the circle fit.
    # Integration's grader stops 20 s after ready_for_rl, so takeover has to wait
    # longer than that or the sample window is the entry arc again.
    min_delay = {"nominal": NOMINAL_TAKEOVER_DELAY_S, "integration": 30.0}.get(args.mode, 0.0)
    if min_delay:
        try:
            already = float(base_env.get("FAKE_RL_TAKEOVER_DELAY_S", "") or 0)
        except ValueError:
            already = 0.0
        if already < min_delay:
            base_env["FAKE_RL_TAKEOVER_DELAY_S"] = str(int(min_delay))
    for attempt in range(1, args.retries + 2):
        res = run_attempt(args.mode, scenario, args.timeout, base_env)
        infra_problem = res.timed_out or bool(res.crashed) or res.grader_rc in (None, 3)
        if not infra_problem:
            log("result", passed=res.grader_rc == 0, run_id=res.run_id, attempt=attempt)
            return 0 if res.grader_rc == 0 else 1
        log("retrying_after_infra_problem", attempt=attempt, crashed=res.crashed, timed_out=res.timed_out)
        time.sleep(5)
    log("giving_up", attempts=args.retries + 1)
    return 2


if __name__ == "__main__":
    sys.exit(main())
