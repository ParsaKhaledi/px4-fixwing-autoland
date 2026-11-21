#!/usr/bin/env python3
"""Docker healthcheck for the mission service (reads the health beacon file).

Healthy = the beacon was written in the last HEALTH_MAX_AGE_S seconds (default 5)
and reports that PX4 messages are arriving (``connected``).
"""

import json
import os
import sys
import time

path = os.environ.get("HEALTH_FILE", "/tmp/fwrl_health.json")
max_age = float(os.environ.get("HEALTH_MAX_AGE_S", "5"))
try:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
except (OSError, ValueError):
    sys.exit(1)
fresh = time.time() - float(data.get("t", 0)) <= max_age
sys.exit(0 if fresh and data.get("connected") else 1)
