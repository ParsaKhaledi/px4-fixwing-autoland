#!/usr/bin/env bash
# Build all images used by the cpu and test profiles (GUI images are local-only).
# GitHub Actions builds this same set, plus the qgc image, with Buildx.
# It does not call this script: the workflow needs the Actions layer cache
# and the GHCR push. See docs/ci.md.
set -euo pipefail
cd "$(dirname "$0")/.."
# Build the images as this user so a later `up` writes ./artifacts as them.
# CI does not call this script; its images stay uid 1000 (see docs/ci.md).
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
docker compose --profile cpu --profile test build "$@"
