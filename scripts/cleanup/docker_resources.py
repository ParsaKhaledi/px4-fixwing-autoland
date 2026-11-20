"""Remove this project's containers, network and (optionally) images.

Only touches resources with the compose project name ``px4_fw_rl_landing_sim``
or the image prefix ``fwrl/`` - never other projects.
"""

from __future__ import annotations

import subprocess
from collections.abc import Sequence

PROJECT = "px4_fw_rl_landing_sim"
IMAGE_PREFIX = "fwrl/"


def _run(cmd: Sequence[str], dry_run: bool) -> int:
    print(("DRY-RUN " if dry_run else "") + " ".join(cmd))
    if dry_run:
        return 0
    return subprocess.run(list(cmd), check=False).returncode


def down(dry_run: bool = False) -> int:
    """docker compose down for every profile, with volumes and orphans."""
    cmd = ["docker", "compose", "-p", PROJECT]
    for profile in ("cpu", "gpu", "gui", "test"):
        cmd += ["--profile", profile]
    return _run([*cmd, "down", "-v", "--remove-orphans"], dry_run)


def list_images() -> list[str]:
    out = subprocess.run(
        ["docker", "images", "--format", "{{.Repository}}:{{.Tag}}"], capture_output=True, text=True, check=False
    ).stdout
    return [line for line in out.splitlines() if line.startswith(IMAGE_PREFIX)]


def remove_images(dry_run: bool = False) -> int:
    images = list_images()
    if not images:
        print("no fwrl/ images to remove")
        return 0
    return _run(["docker", "rmi", *images], dry_run)
