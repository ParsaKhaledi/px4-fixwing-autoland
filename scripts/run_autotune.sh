#!/usr/bin/env bash
# Local + CI dual-speed Autotune via the fw_autotune compose service.
#
# Usage:
#   MODEL_SCALE=1 scripts/run_autotune.sh
#   scripts/run_autotune.sh 2.0
#
# Starts cpu px4_sitl (+ agent, clock_bridge) without mission_service, runs the
# fw_autotune service at PX4_SIM_SPEED_FACTOR 1 then 4, compares gains, merges
# the preferred set into includes/px4_params/baked/s<S>.params.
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

tag="$(PYTHONPATH=. python3 -c "from scripts.model_scale.contract import scale_tag; print(scale_tag(float('${SCALE}')))")"
RUN_ID="${RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-autotune}"
export RUN_ID
mkdir -p "artifacts/${RUN_ID}" "artifacts/scale-bake"
if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
  chmod 0777 "artifacts/${RUN_ID}" "artifacts/scale-bake"
fi

compose() {
  docker compose --profile cpu --profile autotune "$@"
}

cleanup() {
  compose stop mission_service fake_rl e2e_grader rl_service fw_autotune \
    px4_sitl clock_bridge micro_xrce_agent >/dev/null 2>&1 || true
  compose rm -f px4_sitl clock_bridge micro_xrce_agent fw_autotune >/dev/null 2>&1 || true
}
trap cleanup EXIT

run_episode() {
  local factor="$1"
  local out_host="$2"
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
  # Autotune talks MAVLink only — skip clock_bridge (needs healthy sitl + ROS
  # /clock). Starting it with depends_on:service_healthy fails when uXRCE stays
  # "disconnected" even though PX4 is Ready for takeoff.
  compose -f compose.yaml -f "${OVERRIDE}" up -d micro_xrce_agent px4_sitl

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
      # Cheap local unblock: PX4 Ready + MAVLink UDP 14580 (skip uXRCE-connected
      # docker health). Starting too early loses the pymavlink heartbeat.
      if docker logs "${cid}" 2>&1 | grep -q "Ready for takeoff" \
        && docker exec "${cid}" bash -c "ss -lun 2>/dev/null | grep -q ':14580 '" 2>/dev/null; then
        echo "px4_sitl Ready for takeoff + :14580 (docker health=${health}); continuing without uXRCE healthy"
        break
      fi
    fi
    i=$((i + 1))
    if [[ "${i}" -gt 120 ]]; then
      echo "px4_sitl not ready (health loop exhausted)" >&2
      compose -f compose.yaml -f "${OVERRIDE}" logs --tail 100 px4_sitl || true
      return 1
    fi
    sleep 2
  done

  local out_container
  out_container="/artifacts/scale-bake/$(basename "${out_host}")"
  if ! compose -f compose.yaml -f "${OVERRIDE}" run --rm --no-deps \
    -e "MODEL_SCALE=${SCALE}" \
    -e "AUTOTUNE_MAVLINK_URL=${AUTOTUNE_MAVLINK_URL:-udpout:127.0.0.1:14580}" \
    -e "AUTOTUNE_ALT_M=${AUTOTUNE_ALT_M:-30}" \
    -e "AUTOTUNE_TIMEOUT_S=${AUTOTUNE_TIMEOUT_S:-600}" \
    -e "AUTOTUNE_OUT=${out_container}" \
    -e "AUTOTUNE_MERGE_INTO=" \
    fw_autotune; then
    echo "fw_autotune failed at speed ${factor}; dumping Autotune and PX4 logs" >&2
    dump_autotune_logs "${OVERRIDE}"
    return 1
  fi

  if [[ ! -f "${out_host}" ]]; then
    echo "missing Autotune output ${out_host}" >&2
    dump_autotune_logs "${OVERRIDE}"
    return 1
  fi
}

dump_autotune_logs() {
  local override="$1"
  compose -f compose.yaml -f "${override}" logs --tail 400 fw_autotune >&2 || true
  # Gazebo advertise spam fills a raw --tail 200; keep Autotune / health lines.
  compose -f compose.yaml -f "${override}" logs px4_sitl 2>/dev/null \
    | grep -E 'Autotune|fw_autotune|Attitude|Airspeed|Takeoff|Ready|fail|Fail|WARN|ERROR' \
    | tail -n 80 >&2 || true
}

ONE_JSON="artifacts/scale-bake/${tag}-gains-1x.json"
FOUR_JSON="artifacts/scale-bake/${tag}-gains-4x.json"
ONE_OK=1
FOUR_OK=1
if ! run_episode 1 "${ONE_JSON}"; then
  ONE_OK=0
  echo "1x Autotune failed for MODEL_SCALE=${SCALE}; trying live 4x" >&2
fi
if ! run_episode 4 "${FOUR_JSON}"; then
  FOUR_OK=0
  echo "4x Autotune failed for MODEL_SCALE=${SCALE}; keeping live 1x gains" >&2
fi
if [[ "${ONE_OK}" -eq 0 && "${FOUR_OK}" -eq 0 ]]; then
  echo "live Autotune failed at 1x and 4x for MODEL_SCALE=${SCALE}; no live dump to bake" >&2
  exit 1
fi

SCALE="${SCALE}" TAG="${tag}" ONE_JSON="${ONE_JSON}" FOUR_JSON="${FOUR_JSON}" ONE_OK="${ONE_OK}" FOUR_OK="${FOUR_OK}" python3 - <<'PY'
import json
import os
from pathlib import Path

from scripts.model_scale.gain_compare import compare_autotune_gains
from scripts.model_scale.param_bake import merge_autotune_gains

tag = os.environ["TAG"]
scale = os.environ["SCALE"]
one_ok = os.environ["ONE_OK"] == "1"
four_ok = os.environ["FOUR_OK"] == "1"
prefer_four_x = False
diverged: tuple[str, ...] | list[str]
if one_ok and four_ok:
    g1 = json.loads(Path(os.environ["ONE_JSON"]).read_text(encoding="utf-8"))
    g4 = json.loads(Path(os.environ["FOUR_JSON"]).read_text(encoding="utf-8"))
    cmp = compare_autotune_gains(g1, g4, relative_tol=0.05)
    chosen = g4 if cmp.prefer_four_x else g1
    prefer_four_x = cmp.prefer_four_x
    diverged = cmp.diverged
    mode = "live-compose-service"
elif four_ok:
    # Local S=5 @258b5b5: 1× stuck in pitch (max_seen=40%); 4× finished.
    chosen = json.loads(Path(os.environ["FOUR_JSON"]).read_text(encoding="utf-8"))
    prefer_four_x = True
    diverged = ("one_x_failed",)
    mode = "live-4x-one_x_failed"
else:
    # S=5 @70fe8f6: 1× finished; 4× stuck in pitch (max_seen=40%). Live 1×
    # is a tune. Geometric S=1×S is not.
    chosen = json.loads(Path(os.environ["ONE_JSON"]).read_text(encoding="utf-8"))
    prefer_four_x = False
    diverged = ("four_x_failed",)
    mode = "live-1x-four_x_failed"
params_path = Path(f"includes/px4_params/baked/{tag}.params")
merged = merge_autotune_gains(params_path.read_text(encoding="utf-8"), chosen)
params_path.write_text(merged, encoding="utf-8")
art = Path("artifacts/scale-bake")
(art / f"{tag}.params").write_text(merged, encoding="utf-8")
(art / "dual_speed_report.txt").write_text(
    f"prefer_four_x={prefer_four_x}\n"
    f"diverged={diverged}\n"
    f"mode={mode}\n"
    f"scale={scale}\n",
    encoding="utf-8",
)
prov = {
    "scale": float(scale),
    "params_file": f"{tag}.params",
    "rate_gains_status": (
        "live_dual_speed" if one_ok and four_ok else ("live_4x" if four_ok else "live_1x")
    ),
    "source": {
        "kind": "live_compose_fw_autotune",
        "prefer_four_x": prefer_four_x,
        "diverged": list(diverged) if not isinstance(diverged, str) else [diverged],
        "mode": mode,
        "flight_floor": "S1_live_x_S" if float(scale) > 1.0 else "none",
    },
}
prov_text = json.dumps(prov, indent=2) + "\n"
(art / f"{tag}.gains.provenance.json").write_text(prov_text, encoding="utf-8")
Path(f"includes/px4_params/baked/{tag}.gains.provenance.json").write_text(
    prov_text, encoding="utf-8"
)
print("prefer_four_x", prefer_four_x)
print("diverged", diverged)
print("mode", mode)
print("wrote", params_path)
PY

cp -a "includes/gz/models/rc_cessna_scaled/${tag}" "artifacts/scale-bake/"
echo "Autotune complete for MODEL_SCALE=${SCALE} (fw_autotune compose service)"
