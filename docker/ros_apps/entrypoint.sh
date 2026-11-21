#!/usr/bin/env bash
# Source ROS 2 Jazzy and the workspace overlay, then exec the given command.
set -eo pipefail
# shellcheck disable=SC1091
source /opt/ros/jazzy/setup.bash
# shellcheck disable=SC1091
source /ws/install/setup.bash
exec "$@"
