#!/usr/bin/env bash
# The only copy of the CI image inputs.
#
# .github/workflows/ci.yml builds four images, and on a pull request the
# flight job rebuilds the three it flies. Both call this script so the
# Dockerfile path and the build-args are not written twice in the workflow.
#
# Usage: scripts/ci_image_build.sh <image>
#   image is px4_sitl, micro_xrce_agent, ros_apps, or qgc.
#
# When GITHUB_OUTPUT is set (Actions), append:
#   dockerfile, build_args
#   <image>_dockerfile, <image>_build_args
# The prefixed keys survive a second call in the same step, which is how
# the flight job resolves three images at once. The short keys are what
# the matrix build job reads after a single call.
# Without GITHUB_OUTPUT, print the Dockerfile path and the build-args.
set -euo pipefail

image="${1:-}"

case "${image}" in
  px4_sitl)
    dockerfile="docker/px4_sitl/Dockerfile"
    # Pinned to the same tags as .env.example. UID 1000 is the image user.
    # GZ_BAYLANDS=1 runs the gz_assets stage. The build job and the
    # pull-request flight rebuild both read this list, so the cache
    # and the loaded image include the same Baylands models.
    # MODEL_SCALE defaults to 1 (stock). Non-1 builds COPY baked SDF/params from includes/.
    build_args="$(printf '%s\n' \
      'UBUNTU_TAG=24.04' \
      'PX4_TAG=v1.18.0' \
      'APP_UID=1000' \
      'APP_GID=1000' \
      'GZ_BAYLANDS=1' \
      "MODEL_SCALE=${MODEL_SCALE:-1.0}")"
    ;;
  micro_xrce_agent)
    dockerfile="docker/micro_xrce_agent/Dockerfile"
    build_args="$(printf '%s\n' \
      'UBUNTU_TAG=24.04' \
      'XRCE_AGENT_TAG=v2.4.3' \
      'APP_UID=1000' \
      'APP_GID=1000')"
    ;;
  ros_apps)
    dockerfile="docker/ros_apps/Dockerfile"
    build_args="$(printf '%s\n' \
      'ROS_TAG=jazzy-ros-base-noble' \
      'PX4_MSGS_TAG=v1.18.0' \
      'PYMAVLINK_VERSION=2.4.50' \
      'APP_UID=1000' \
      'APP_GID=1000')"
    ;;
  qgc)
    dockerfile="docker/qgc/Dockerfile"
    build_args="$(printf '%s\n' \
      'UBUNTU_TAG=24.04' \
      'QGC_VERSION=v5.1.5' \
      'APP_UID=1000' \
      'APP_GID=1000')"
    ;;
  *)
    echo "usage: scripts/ci_image_build.sh {px4_sitl|micro_xrce_agent|ros_apps|qgc}" >&2
    exit 1
    ;;
esac

# Command substitution above already dropped the trailing newline.
if [[ -z "${GITHUB_OUTPUT:-}" ]]; then
  echo "dockerfile=${dockerfile}"
  printf '%s\n' "${build_args}"
  exit 0
fi

{
  echo "dockerfile=${dockerfile}"
  echo "${image}_dockerfile=${dockerfile}"
  echo "build_args<<EOF"
  printf '%s\n' "${build_args}"
  echo "EOF"
  echo "${image}_build_args<<EOF"
  printf '%s\n' "${build_args}"
  echo "EOF"
} >> "${GITHUB_OUTPUT}"
