#!/usr/bin/env bash
# CI wrapper: live dual-speed Autotune via the shared local entrypoint.
#
# Usage: MODEL_SCALE=1 scripts/ci_scale_bake_live.sh
# Delegates to scripts/run_autotune.sh (fw_autotune compose service).
set -euo pipefail
cd "$(dirname "$0")/.."
exec scripts/run_autotune.sh "${1:-${MODEL_SCALE:-1.0}}"
