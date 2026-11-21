#!/usr/bin/env python3
"""Run one headless SITL job (px4_land / integration / nominal / failure) with crash recovery.

For each attempt (bounded by E2E_MAX_RETRIES):
  1. ``docker compose down -v`` -> fresh Gazebo world and PX4 state (world reset).
  2. ``docker compose --profile cpu --profile test up --exit-code-from e2e_grader``
     with a new RUN_ID and a wall-clock timeout.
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
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ("micro_xrce_agent", "px4_sitl", "mission_service")
DEFAULT_SCENARIO = {
    "px4_land": "px4_land",
    "integration": "silent",
    "nominal": "nominal",
    "failure": "dropout",
}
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
    cmd = ["docker", "compose", "--profile", "cpu", "--profile", "test", *args]
    return subprocess.run(cmd, cwd=ROOT, env=env, timeout=timeout, text=True, capture_output=capture, check=False)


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


def run_attempt(mode: str, scenario: str, timeout_s: float, base_env: dict[str, str]) -> Attempt:
    run_id = f"{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}-{mode}-{scenario}"
    env = base_env | {
        "RUN_ID": run_id,
        "E2E_MODE": mode,
        "FAKE_RL_SCENARIO": scenario,
        "E2E_TIMEOUT_S": str(int(timeout_s)),
    }
    run_dir = ROOT / "artifacts" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    compose("down", "-v", "--remove-orphans", env=env)  # world reset between runs
    log("attempt_start", run_id=run_id, mode=mode, scenario=scenario)
    timed_out = False
    grader_rc: int | None = None
    # Nothing sends RL commands in this scenario. The mission service still
    # logs any that arrive on the waypoint leg, and does not fly them.
    scale = ["--scale", "fake_rl=0"] if mode == "px4_land" else []
    try:
        proc = compose("up", "--no-build", *scale, "--exit-code-from", "e2e_grader", env=env, timeout=timeout_s + 300)
        grader_rc = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
    codes = exited_services(env)
    logs = compose("logs", "--no-color", "--timestamps", env=env, capture=True).stdout
    (run_dir / "compose.log").write_text(logs, encoding="utf-8")
    (run_dir / "exit_codes.json").write_text(json.dumps(codes, indent=2), encoding="utf-8")
    compose("down", "-v", "--remove-orphans", env=env)
    crashed = [s for s in CORE if codes.get(s, 0) not in (0, 137, 143)]  # 137/143 = stopped by compose
    if "e2e_grader" not in codes and not timed_out:
        crashed.append("e2e_grader_missing")
    log("attempt_end", run_id=run_id, grader_rc=grader_rc, crashed=crashed, timed_out=timed_out)
    return Attempt(run_id, grader_rc, crashed, timed_out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["px4_land", "integration", "nominal", "failure"], default="px4_land")
    ap.add_argument("--scenario", default=None, help="fake RL scenario (default depends on mode)")
    ap.add_argument("--timeout", type=float, default=float(os.environ.get("E2E_TIMEOUT_S", "900")))
    ap.add_argument("--retries", type=int, default=int(os.environ.get("E2E_MAX_RETRIES", "2")))
    args = ap.parse_args(argv)
    scenario = args.scenario or DEFAULT_SCENARIO[args.mode]
    base_env = dict(os.environ)
    # Parsa's acceptance limit. Exported so a previously built grader image
    # uses 30 m even if its baked-in default is older.
    base_env.setdefault("E2E_TOUCHDOWN_ALONG_M", "30")
    base_env.setdefault("E2E_TOUCHDOWN_CROSS_M", "30")
    base_env.setdefault("E2E_TOUCHDOWN_TOTAL_M", "30")
    if args.mode == "px4_land":
        # Mission service reads this at startup. The yaml default stays false so
        # the RL scenarios are unchanged.
        base_env["MISSION_CFG__PX4_LAND__ENABLED"] = "true"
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
    if not (ROOT / ".env").exists():
        (ROOT / ".env").write_text((ROOT / ".env.example").read_text())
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
