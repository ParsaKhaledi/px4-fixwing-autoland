"""PX4 SITL + mission service, headless (no GUI): param read-back, arming gates,
takeoff -> loiter handoff. Runs `scripts/e2e_runner.py --mode integration`.

Requires Docker and pre-built images (scripts/ci_build.sh). Skipped unless
RUN_SITL=1 so the unit job stays fast.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("RUN_SITL") != "1" or shutil.which("docker") is None, reason="needs Docker and RUN_SITL=1"
    ),
]
ROOT = Path(__file__).resolve().parents[2]


def test_takeoff_to_loiter_with_param_readback():
    rc = subprocess.run(
        [sys.executable, "scripts/e2e_runner.py", "--mode", "integration"], cwd=ROOT, check=False
    ).returncode
    assert rc == 0, "see artifacts/<run_id>/grade_integration.json and compose.log"
