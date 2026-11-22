#!/usr/bin/env bash
# Build all images used by the cpu and test profiles (GUI images are local-only).
# GitHub Actions builds this same set, plus the qgc image, with Buildx.
# It does not call this script: the workflow needs the Actions layer cache
# and the GHCR push. See docs/ci.md.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -f .env ]] || cp .env.example .env
docker compose --profile cpu --profile test build "$@"
