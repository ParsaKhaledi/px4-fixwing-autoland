#!/usr/bin/env bash
# Headless SITL runs with crash detection and bounded retries (cpu profile only).
#   scripts/ci_e2e.sh px4_land
#   scripts/ci_e2e.sh integration
#   scripts/ci_e2e.sh nominal
#   scripts/ci_e2e.sh failure dropout
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 scripts/e2e_runner.py --mode "${1:-px4_land}" ${2:+--scenario "$2"}
