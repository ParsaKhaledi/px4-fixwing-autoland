#!/usr/bin/env bash
# Headless SITL runs with crash detection and bounded retries (cpu profile only).
# CI exports IMAGE_REGISTRY and IMAGE_TAG so Compose uses the images just built.
# Locally those stay at the .env defaults (fwrl/<name>:0.1.0).
#   scripts/ci_e2e.sh px4_land
#   scripts/ci_e2e.sh integration
#   scripts/ci_e2e.sh nominal
#   scripts/ci_e2e.sh failure dropout
#
# HOST_UID/HOST_GID follow this user. .env.example says 1000, which is the
# published image uid, not a GitHub-hosted runner (uid 1001). The ROS
# containers run as HOST_UID so they can write ./artifacts/<RUN_ID>.
set -euo pipefail
cd "$(dirname "$0")/.."

# Compose prefers the process environment over .env. Set the ids before the
# runner copies .env.example, or a leftover 1000 wins and the log file is denied.
if [[ -z "${HOST_UID:-}" ]]; then
  HOST_UID="$(id -u)"
fi
if [[ -z "${HOST_GID:-}" ]]; then
  HOST_GID="$(id -g)"
fi
export HOST_UID HOST_GID
if [[ ! -f .env ]]; then
  sed -e "s/^HOST_UID=.*/HOST_UID=${HOST_UID}/" \
      -e "s/^HOST_GID=.*/HOST_GID=${HOST_GID}/" \
      .env.example > .env
fi
# e2e flies at 4x by default (owner decision 2026-11-29). Run 46263595900 on
# 142b065, with ROS sim time and the gravity patch, landed at 50.2 s sim at 4x
# against 48.9 s at 1x, Offboard held to the stop at both, peak pitch 26 vs
# 22 deg. Set PX4_SIM_SPEED_FACTOR=1 to fly realtime.
export PX4_SIM_SPEED_FACTOR="${PX4_SIM_SPEED_FACTOR:-4}"
exec python3 scripts/e2e_runner.py --mode "${1:-px4_land}" ${2:+--scenario "$2"}
