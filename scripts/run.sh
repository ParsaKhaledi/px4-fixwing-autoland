#!/usr/bin/env bash
# Start the stack with one profile and a fresh RUN_ID.
#   scripts/run.sh cpu            # headless (default)
#   scripts/run.sh gui            # Gazebo GUI + QGroundControl (see scripts/gui_up.sh)
#   scripts/run.sh cpu test       # + fake RL + grader
# Extra args after "--" go to `docker compose up`, e.g. scripts/run.sh cpu -- --build
set -euo pipefail
cd "$(dirname "$0")/.."

profiles=()
while [[ $# -gt 0 && "$1" != "--" ]]; do profiles+=("--profile" "$1"); shift; done
[[ "${1:-}" == "--" ]] && shift
[[ ${#profiles[@]} -eq 0 ]] && profiles=(--profile cpu)

[[ -f .env ]] || cp .env.example .env
export RUN_ID="${RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-$RANDOM}"
mkdir -p artifacts
echo "RUN_ID=${RUN_ID} (artifacts in artifacts/${RUN_ID})"
exec docker compose "${profiles[@]}" up "$@"
