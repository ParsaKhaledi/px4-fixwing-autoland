#!/usr/bin/env bash
# Source ROS 2 Jazzy and the workspace overlay, then exec the given command.
set -eo pipefail
# Compose `user:` may be a uid with no /etc/passwd entry (the CI runner is
# 1001; the image user is 1000). Docker then leaves HOME empty or "/", and
# rclpy dies creating //.ros/log (EACCES) before the node starts.
if [[ -z "${HOME:-}" || "${HOME}" == "/" ]] || ! mkdir -p "${HOME}/.ros/log" 2>/dev/null; then
  export HOME=/tmp
  mkdir -p "${HOME}/.ros/log"
fi
# shellcheck disable=SC1091
source /opt/ros/jazzy/setup.bash
# shellcheck disable=SC1091
source /ws/install/setup.bash
exec "$@"
