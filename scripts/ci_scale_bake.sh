#!/usr/bin/env bash
# Scale bake: SDF + pre-tune params, optional dual-speed Autotune merge.
#
# Usage:
#   scripts/ci_scale_bake.sh [SCALE]
#   scripts/ci_scale_bake.sh [SCALE] --dry-dual   # fake 1×/4× Autotune + merge (no SITL)
#
# Live Autotune: scripts/ci_scale_bake_live.sh (needs Docker px4_sitl).
# Writes includes/… and copies them to artifacts/scale-bake/ for CI upload.
# Autotune is NOT run inside docker build (Shape B).
set -euo pipefail
cd "$(dirname "$0")/.."

SCALE="${MODEL_SCALE:-1.0}"
MODE=""
for arg in "$@"; do
  case "${arg}" in
    --dry-dual) MODE="--dry-dual" ;;
    *) SCALE="${arg}" ;;
  esac
done
export MODEL_SCALE="${SCALE}"

python3 -m scripts.model_scale.bake --scale "${SCALE}"

mkdir -p "artifacts/scale-bake"
tag="$(PYTHONPATH=. python3 -c "from scripts.model_scale.contract import scale_tag; print(scale_tag(float('${SCALE}')))")"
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
PY

if [[ "${MODE}" == "--dry-dual" ]]; then
  SCALE="${SCALE}" python3 - <<'PY'
"""Closest executable dual-speed check without SITL (fake links)."""
import os
from pathlib import Path

from scripts.model_scale.autotune_runner import (
    AUTOTUNE_GAIN_NAMES,
    AutotuneProgress,
    FakeAutotuneLink,
    run_dual_speed_bake,
)
from scripts.model_scale.contract import scale_tag
from scripts.model_scale.param_bake import merge_autotune_gains

scale = float(os.environ["SCALE"])
tag = scale_tag(scale)
params_path = Path(f"includes/px4_params/baked/{tag}.params")
base = params_path.read_text(encoding="utf-8")
# Must show active Autotune progress (≥20%) before ACCEPTED@100 — same rule as live.
progress = [
    AutotuneProgress(done=False, failed=False, percent=20),
    AutotuneProgress(done=True, failed=False, percent=100),
]
gains_1 = {n: 0.2 + i * 0.01 for i, n in enumerate(AUTOTUNE_GAIN_NAMES)}
gains_4 = {n: v * 1.02 for n, v in gains_1.items()}  # within 5%
one = FakeAutotuneLink(progress_sequence=list(progress), gains=gains_1)
four = FakeAutotuneLink(progress_sequence=list(progress), gains=gains_4)
report = run_dual_speed_bake(one_x=one, four_x=four, relative_tol=0.05)
merged = merge_autotune_gains(base, report.chosen_gains)
# Dry-dual must not pollute the git bake; only artifacts get the merged file.
art = Path("artifacts/scale-bake")
art.mkdir(parents=True, exist_ok=True)
(art / f"{tag}.params").write_text(merged, encoding="utf-8")
(art / "dual_speed_report.txt").write_text(
    f"prefer_four_x={report.prefer_four_x}\n"
    f"diverged={report.diverged}\n"
    f"mode=dry-dual\n",
    encoding="utf-8",
)
print("dry-dual prefer_four_x", report.prefer_four_x)
print("wrote", art / f"{tag}.params")
PY
else
  echo "Autotune flight: use scripts/ci_scale_bake_live.sh or pass --dry-dual"
fi
