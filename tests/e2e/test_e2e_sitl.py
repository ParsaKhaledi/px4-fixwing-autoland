"""End-to-end SITL runs in compose (cpu profile + test profile).

* nominal: takeoff, loiter, fake-RL approach, PX4 mission landing, disarm; graded on
  numeric tolerances (loiter radius/altitude, touchdown along/cross).
* failure: fake RL drops out mid-approach; graded ONLY on the safe fallback.

Requires Docker + images; skipped unless RUN_SITL=1.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(
        os.environ.get("RUN_SITL") != "1" or shutil.which("docker") is None, reason="needs Docker and RUN_SITL=1"
    ),
]
ROOT = Path(__file__).resolve().parents[2]


def run(mode: str, scenario: str) -> int:
    return subprocess.run(
        [sys.executable, "scripts/e2e_runner.py", "--mode", mode, "--scenario", scenario], cwd=ROOT, check=False
    ).returncode


def test_nominal_smoke():
    assert run("nominal", "nominal") == 0


@pytest.mark.parametrize("scenario", ["dropout"])
def test_failure_rl_dropout_safe_fallback(scenario):
    assert run("failure", scenario) == 0
