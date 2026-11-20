"""Tiny file-based health beacon used by the Docker healthcheck.

The node calls :meth:`HealthBeacon.beat` every tick with ``connected=True`` only
while PX4 messages are fresh. ``docker/ros_apps/healthcheck.py`` reads the file
and reports healthy when the beat is recent and connected.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path


class HealthBeacon:
    def __init__(self, path: str | os.PathLike[str] = "/tmp/fwrl_health.json", period_s: float = 1.0) -> None:
        self.path = Path(path)
        self.period_s = period_s
        self._last = 0.0

    def beat(self, connected: bool, state: str, force: bool = False) -> None:
        now = time.time()
        if not force and now - self._last < self.period_s:
            return
        self._last = now
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"t": now, "connected": connected, "state": state}), encoding="utf-8")
        os.replace(tmp, self.path)


def is_healthy(path: str | os.PathLike[str], max_age_s: float = 5.0, now: float | None = None) -> bool:
    """True if the beacon file is fresh and reports connected."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    now = time.time() if now is None else now
    return bool(data.get("connected")) and (now - float(data.get("t", 0))) <= max_age_s
