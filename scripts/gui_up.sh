#!/usr/bin/env bash
# Local GUI workflow (Linux desktop, no GPU needed): Gazebo GUI + QGroundControl.
# Allows local containers to use your X server, then starts the `gui` profile.
# Never used in CI. Undo X access afterwards with: xhost -local:docker
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -z "${DISPLAY:-}" ]]; then
  echo "DISPLAY is empty: run this from a desktop session (X11 or XWayland)." >&2
  exit 2
fi
if command -v xhost >/dev/null 2>&1; then
  xhost +local:docker >/dev/null
else
  echo "xhost not found (sudo apt install x11-xserver-utils); X access may be denied." >&2
fi
export DISPLAY HOST_UID="${HOST_UID:-$(id -u)}" HOST_GID="${HOST_GID:-$(id -g)}"
export LIBGL_ALWAYS_SOFTWARE=1
# GUI world: stock PX4 baylands (Fuel terrain). cpu/CI keep PX4_GZ_WORLD=default.
export PX4_GZ_WORLD="${PX4_GZ_WORLD:-baylands}"
# QGC HOME bind: settings land in ./.qground on the host (see docker/compose.yaml).
mkdir -p .qground
exec scripts/run.sh gui "$@"
