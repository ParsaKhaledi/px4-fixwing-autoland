#!/usr/bin/env bash
# Live dual-speed Autotune bake against cpu px4_sitl (no mission_service).
#
# Usage: MODEL_SCALE=1 scripts/ci_scale_bake_live.sh
#
# Requires images already tagged as IMAGE_REGISTRY/IMAGE_TAG. Starts only
# micro_xrce_agent + px4_sitl (+ clock_bridge). Runs the pymavlink runner in a
# sidecar sharing px4_sitl's network namespace (UDP 14580). Compares 1× vs 4×,
# merges preferred gains into includes/px4_params/baked/, copies artifacts.
set -euo pipefail
cd "$(dirname "$0")/.."

SCALE="${1:-${MODEL_SCALE:-1.0}}"
export MODEL_SCALE="${SCALE}"
HOST_UID="${HOST_UID:-$(id -u)}"
HOST_GID="${HOST_GID:-$(id -g)}"
export HOST_UID HOST_GID
IMAGE_REGISTRY="${IMAGE_REGISTRY:-fwrl}"
IMAGE_TAG="${IMAGE_TAG:-0.1.0}"
export IMAGE_REGISTRY IMAGE_TAG

if [[ ! -f .env ]]; then
  sed -e "s/^HOST_UID=.*/HOST_UID=${HOST_UID}/" \
      -e "s/^HOST_GID=.*/HOST_GID=${HOST_GID}/" \
      .env.example > .env
fi

python3 -m scripts.model_scale.bake --scale "${SCALE}"

tag="s$(python3 -c "print(f'{float(\"${SCALE}\"):g}')")"
RUN_ID="${RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-scale-bake}"
export RUN_ID
mkdir -p "artifacts/${RUN_ID}" "artifacts/scale-bake"
if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
  chmod 0777 "artifacts/${RUN_ID}"
fi

compose() {
  docker compose --profile cpu "$@"
}

cleanup() {
  compose stop mission_service fake_rl e2e_grader rl_service \
    px4_sitl clock_bridge micro_xrce_agent >/dev/null 2>&1 || true
  compose rm -f px4_sitl clock_bridge micro_xrce_agent >/dev/null 2>&1 || true
}
trap cleanup EXIT

run_autotune_json() {
  local factor="$1"
  local out="$2"
  cleanup
  OVERRIDE="artifacts/${RUN_ID}/compose.autotune.x${factor}.yml"
  cat > "${OVERRIDE}" << EOF
services:
  px4_sitl:
    environment:
      PX4_SIM_SPEED_FACTOR: "${factor}"
      PX4_GZ_WORLD: pad
      PX4_PARAMS_FILE: /px4_params/baked/${tag}.params
  mission_service:
    profiles: ["disabled-for-autotune"]
  fake_rl:
    profiles: ["disabled-for-autotune"]
  e2e_grader:
    profiles: ["disabled-for-autotune"]
  rl_service:
    profiles: ["disabled-for-autotune"]
EOF
  compose -f compose.yaml -f "${OVERRIDE}" up -d micro_xrce_agent px4_sitl clock_bridge

  local i=0
  local cid=""
  while true; do
    cid="$(compose -f compose.yaml -f "${OVERRIDE}" ps -q px4_sitl 2>/dev/null || true)"
    if [[ -n "${cid}" ]]; then
      local health
      health="$(docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "${cid}" 2>/dev/null || echo missing)"
      if [[ "${health}" == "healthy" ]]; then
        break
      fi
    fi
    i=$((i + 1))
    if [[ "${i}" -gt 120 ]]; then
      echo "px4_sitl not healthy" >&2
      compose -f compose.yaml -f "${OVERRIDE}" logs --tail 100 px4_sitl || true
      return 1
    fi
    sleep 2
  done

  docker run --rm --network "container:${cid}" \
    -v "$(pwd):/work" -w /work \
    python:3.12-slim-bookworm \
    bash -c "pip install -q pymavlink==2.4.50 && python3 -m scripts.model_scale.autotune_runner \
      --url udpout:127.0.0.1:14580 --alt 30 --timeout 420" \
    > "${out}"
}

ONE_JSON="artifacts/scale-bake/${tag}-gains-1x.json"
FOUR_JSON="artifacts/scale-bake/${tag}-gains-4x.json"
run_autotune_json 1 "${ONE_JSON}"
run_autotune_json 4 "${FOUR_JSON}"

SCALE="${SCALE}" TAG="${tag}" ONE_JSON="${ONE_JSON}" FOUR_JSON="${FOUR_JSON}" python3 - <<'PY'
import json
import os
from pathlib import Path

from scripts.model_scale.gain_compare import compare_autotune_gains
from scripts.model_scale.param_bake import merge_autotune_gains

tag = os.environ["TAG"]
scale = os.environ["SCALE"]
g1 = json.loads(Path(os.environ["ONE_JSON"]).read_text(encoding="utf-8"))
g4 = json.loads(Path(os.environ["FOUR_JSON"]).read_text(encoding="utf-8"))
cmp = compare_autotune_gains(g1, g4, relative_tol=0.05)
chosen = g4 if cmp.prefer_four_x else g1
params_path = Path(f"includes/px4_params/baked/{tag}.params")
merged = merge_autotune_gains(params_path.read_text(encoding="utf-8"), chosen)
params_path.write_text(merged, encoding="utf-8")
art = Path("artifacts/scale-bake")
(art / f"{tag}.params").write_text(merged, encoding="utf-8")
(art / "dual_speed_report.txt").write_text(
    f"prefer_four_x={cmp.prefer_four_x}\n"
    f"diverged={cmp.diverged}\n"
    f"mode=live\n"
    f"scale={scale}\n",
    encoding="utf-8",
)
print("prefer_four_x", cmp.prefer_four_x)
print("diverged", cmp.diverged)
print("wrote", params_path)
PY

cp -a "includes/gz/models/rc_cessna_scaled/${tag}" "artifacts/scale-bake/"
echo "scale-bake live complete for MODEL_SCALE=${SCALE}"
