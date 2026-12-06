#!/usr/bin/env bash
# Pure scale bake (SDF + pre-tune params). Autotune gains are a follow-up job.
# Usage: scripts/ci_scale_bake.sh [SCALE]
# Writes includes/… and copies them to artifacts/scale-bake/ for CI upload.
set -euo pipefail
cd "$(dirname "$0")/.."
SCALE="${1:-${MODEL_SCALE:-1.0}}"
python3 -m scripts.model_scale.bake --scale "${SCALE}"
mkdir -p "artifacts/scale-bake"
tag="s$(python3 -c "print(f'{float(\"${SCALE}\"):g}')")"
cp -a "includes/gz/models/rc_cessna_scaled/${tag}" "artifacts/scale-bake/"
cp -a "includes/px4_params/baked/${tag}.params" "artifacts/scale-bake/"
python3 - <<PY
from scripts.model_scale.autotune_runner import build_bake_plan
plan = build_bake_plan(float("${SCALE}"))
print("autotune_plan_scale", plan.scale)
print("autotune_plan_speeds", plan.speed_factors)
print("autotune_plan_mission_service", plan.uses_mission_service)
for step in plan.steps:
    print(" -", step)
print("live Autotune: not run in this job (stub); see scripts/model_scale/autotune_runner.py")
PY
