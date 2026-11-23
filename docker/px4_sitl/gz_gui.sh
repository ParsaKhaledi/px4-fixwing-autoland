#!/usr/bin/env bash
# Gazebo GUI client for the `gui`/`gpu` profiles. Runs in the px4_sitl network
# namespace (network_mode: service:px4_sitl), so it finds the headless server
# over gz-transport on localhost. Software rendering by default (no GPU needed).
set -euo pipefail
# PX4 models first, then the image path (/opt/gz_models holds Baylands).
export GZ_SIM_RESOURCE_PATH="/px4/Tools/simulation/gz/models:/px4/Tools/simulation/gz/worlds:${GZ_SIM_RESOURCE_PATH:-}"
if [[ -z "${DISPLAY:-}" ]]; then
  echo "DISPLAY is not set; see docs/gui.md (xhost +local:docker)" >&2
  exit 2
fi
# Ogre2 on llvmpipe can be slow; GZ_GUI_RENDER_ENGINE=ogre falls back to Ogre 1.x.
exec gz sim -g --render-engine-gui "${GZ_GUI_RENDER_ENGINE:-ogre2}" -v "${GZ_VERBOSE:-1}"
