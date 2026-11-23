#!/usr/bin/env bash
# Start the stack with one profile and a fresh RUN_ID.
#   scripts/run.sh cpu            # headless (default)
#   scripts/run.sh gui            # Gazebo GUI + QGroundControl (see scripts/gui_up.sh)
#   scripts/run.sh cpu test       # + fake RL + grader
# Extra args after "--" go to `docker compose up`, e.g. scripts/run.sh cpu -- --build
set -euo pipefail
cd "$(dirname "$0")/.."

profiles=()
profile_names=()
while [[ $# -gt 0 && "$1" != "--" ]]; do
  profile_names+=("$1")
  profiles+=("--profile" "$1")
  shift
done
[[ "${1:-}" == "--" ]] && shift
[[ ${#profiles[@]} -eq 0 ]] && profiles=(--profile cpu) && profile_names=(cpu)

# gui without gui_up.sh: still prefer baked-in baylands unless the caller set a world.
for p in "${profile_names[@]}"; do
  if [[ "$p" == "gui" || "$p" == "gpu" ]]; then
    export PX4_GZ_WORLD="${PX4_GZ_WORLD:-baylands}"
    break
  fi
done

# Same ids as ci_e2e.sh. A copied .env that still says 1000 leaves the ROS
# containers unable to write ./artifacts when this user is not uid 1000.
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
export RUN_ID="${RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-$RANDOM}"
mkdir -p artifacts
echo "RUN_ID=${RUN_ID} (artifacts in artifacts/${RUN_ID})"
exec docker compose "${profiles[@]}" up "$@"
