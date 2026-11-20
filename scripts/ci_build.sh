#!/usr/bin/env bash
# Build all images used by the cpu and test profiles (GUI images are local-only).
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -f .env ]] || cp .env.example .env
docker compose --profile cpu --profile test build "$@"
