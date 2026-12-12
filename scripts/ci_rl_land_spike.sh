#!/usr/bin/env bash
# Headless §1.4 spike on the cpu profile. workflow_dispatch only.
#
# Brings up the same images the e2e job uses, flies the stock mission until
# the loiter (airborne), stops the mission so it cannot fight Offboard, then
# runs scripts/rl_land_spike.py at 4x only (speed_factor_schedule); a manual
# dispatch with speed_factor 2 or 1 flies just that factor. A factor is
# unstable when PX4 never goes healthy, restarts, the climb times out, or
# the spike never sees vehicle_status. The JSON is printed either way.
set -euo pipefail
cd "$(dirname "$0")/.."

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

BASE_RUN_ID="${BASE_RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-rl-land-spike}"
RUN_ID="${BASE_RUN_ID}"
RUN_DIR="artifacts/${RUN_ID}"
NOTES=""
USED=""
SPIKE_RC=1
STABLE=0
OVERRIDE=""
code=0

compose() {
  docker compose --profile cpu -f compose.yaml -f "${OVERRIDE}" "$@"
}

prepare_run() {
  local factor="$1"
  RUN_ID="${BASE_RUN_ID}-x${factor}"
  export RUN_ID
  RUN_DIR="artifacts/${RUN_ID}"
  mkdir -p "${RUN_DIR}"
  if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
    # px4_sitl is uid 1000. The runner is 1001. Sticky world-writable for the ulog copy.
    chmod 1777 "${RUN_DIR}"
  fi
  local params="${RUN_DIR}/spike_disarm_off.params"
  cp includes/px4_params/gps_only_fw.params "${params}"
  if grep -q '^COM_DISARM_LAND ' "${params}"; then
    sed -i -E 's/^COM_DISARM_LAND .*/COM_DISARM_LAND -1/' "${params}"
  else
    printf '\nCOM_DISARM_LAND -1\n' >> "${params}"
  fi
  SPIKE_PARAMS_FILE="$(pwd)/${params}"
  export SPIKE_PARAMS_FILE
  OVERRIDE="${RUN_DIR}/compose.spike.yml"
  cat > "${OVERRIDE}" << EOF
services:
  px4_sitl:
    environment:
      PX4_SIM_SPEED_FACTOR: "${factor}"
      PX4_PARAMS_FILE: /spike/spike_disarm_off.params
      PX4_GZ_WORLD: demo
    volumes:
      - \${SPIKE_PARAMS_FILE}:/spike/spike_disarm_off.params:ro
  mission_service:
    environment:
      PX4_PARAMS_FILE: /spike/spike_disarm_off.params
      MISSION_CFG__PROFILE: demo
    volumes:
      - \${SPIKE_PARAMS_FILE}:/spike/spike_disarm_off.params:ro
EOF
}

# Achieved real_time_factor from Gazebo's world stats (diagnostic A).
# Prints "rtf=<min>..<max> n=<count>" from a few stats messages, or a note.
gz_rtf() {
  local cid
  cid="$(first_line "$(compose ps -q px4_sitl || true)")"
  if [[ -z "${cid}" ]]; then
    echo "px4_sitl not running"
    return 0
  fi
  docker exec "${cid}" bash -c \
    'timeout 15 gz topic -e -t "/world/${PX4_GZ_WORLD:-pad}/stats" -n 5 2>&1' \
    | awk '/real_time_factor:/ { v=$2; n++; if (min=="" || v<min) min=v; if (max=="" || v>max) max=v }
           END { if (n) printf "rtf=%s..%s n=%d\n", min, max, n; else print "no stats message" }' \
    || echo "gz topic failed"
}

# The physics request the patched px4-rc.gzsim sent (gravity, step, factor).
gz_physics() {
  compose logs --no-color px4_sitl 2>/dev/null \
    | grep -E 'Setting simulation speed factor|Preserving physics' \
    | sed -E 's/^[^|]*\| //' | tr '\n' ' ' || true
}

# Why the stack did not come up: clock_bridge health log (stderr of
# clock_healthcheck.py), its own output, and whether Gazebo publishes /clock.
dump_clock_bridge() {
  local cid
  cid="$(first_line "$(compose ps -a -q clock_bridge || true)")"
  echo "----- clock_bridge health -----"
  if [[ -n "${cid}" ]]; then
    docker inspect -f '{{json .State.Health}}' "${cid}" 2>/dev/null || true
    docker logs --tail 40 "${cid}" 2>&1 || true
  fi
  cid="$(first_line "$(compose ps -q px4_sitl || true)")"
  if [[ -n "${cid}" ]]; then
    echo "----- gz topics in px4_sitl -----"
    docker exec "${cid}" bash -c 'timeout 10 gz topic -l 2>&1 | head -20; timeout 10 gz topic -e -t /clock -n 1 2>&1 | head -5' || true
  fi
}

first_line() {
  local text="$1"
  printf '%s\n' "${text}" | awk 'NF { print; exit }'
}

finalize() {
  local rc="$1"
  trap - EXIT
  if [[ -n "${OVERRIDE}" ]]; then
    compose down -v --remove-orphans >/dev/null 2>&1 || true
  fi
  local report="${RUN_DIR}/rl_land_spike.json"
  local md="${RUN_DIR}/rl_land_spike.md"
  mkdir -p "${RUN_DIR}"
  {
    echo "# RL land spike"
    echo
    echo "RUN_ID: \`${RUN_ID}\`"
    echo
    echo "Speed factor used: \`${USED:-none}\`"
    echo
    echo "Notes: ${NOTES:-none}"
    echo
    if [[ -f "${md}" ]]; then
      cat "${md}"
    elif [[ -f "${report}" ]]; then
      echo '```json'
      cat "${report}"
      echo '```'
    else
      echo "No report file was written."
    fi
  } | tee "${RUN_DIR}/step_summary.md"
  if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
    cat "${RUN_DIR}/step_summary.md" >> "${GITHUB_STEP_SUMMARY}"
  fi
  if [[ -f "${report}" ]]; then
    echo "----- rl_land_spike.json -----"
    cat "${report}"
  fi
  exit "${rc}"
}
trap 'code=$?; finalize "${code}"' EXIT

mapfile -t FACTORS < <(python3 -c 'import os,sys; sys.path.insert(0,"."); from scripts.rl_land_spike import speed_factor_schedule; print("\n".join(str(int(v)) for v in speed_factor_schedule(os.environ.get("SPIKE_SPEED_FACTOR"))))')

for factor in "${FACTORS[@]}"; do
  echo "spike: trying PX4_SIM_SPEED_FACTOR=${factor}"
  prepare_run "${factor}"
  export SPIKE_SPEED_FACTOR="${factor}"
  SPIKE_SPEED_NOTES="${NOTES}"
  export SPIKE_SPEED_NOTES
  compose down -v --remove-orphans >/dev/null 2>&1 || true
  if ! compose up -d --no-build micro_xrce_agent px4_sitl mission_service; then
    dump_clock_bridge
    NOTES="${NOTES}factor ${factor}: compose up failed (see clock_bridge dump). "
    echo "spike: ${factor} compose up failed"
    continue
  fi

  healthy=0
  for _ in $(seq 1 36); do
    cid="$(first_line "$(compose ps -a -q px4_sitl || true)")"
    if [[ -n "${cid}" ]]; then
      status="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "${cid}" 2>/dev/null || echo missing)"
      if [[ "${status}" == "healthy" ]]; then
        healthy=1
        break
      fi
    fi
    sleep 5
  done
  if [[ "${healthy}" -ne 1 ]]; then
    NOTES="${NOTES}factor ${factor}: PX4 did not become healthy. "
    echo "spike: ${factor} unhealthy"
    continue
  fi

  # Wall-clock budget. A faster factor gets less time; realtime gets the most.
  climb_s=$((240 + 600 / factor))
  deadline=$((SECONDS + climb_s))
  climbed=0
  unstable=0
  while (( SECONDS < deadline )); do
    cid="$(first_line "$(compose ps -a -q px4_sitl || true)")"
    restarts="0"
    if [[ -n "${cid}" ]]; then
      restarts="$(docker inspect -f '{{.RestartCount}}' "${cid}" 2>/dev/null || echo 0)"
    fi
    if [[ "${restarts}" != "0" ]]; then
      NOTES="${NOTES}factor ${factor}: PX4 restarted ${restarts} time(s) during climb. "
      unstable=1
      break
    fi
    if [[ -f "${RUN_DIR}/mission_service.log" ]] && grep -q 'LOITER_WAIT_RL' "${RUN_DIR}/mission_service.log"; then
      climbed=1
      break
    fi
    sleep 5
  done
  if [[ "${unstable}" -eq 1 ]]; then
    echo "spike: ${factor} unstable during climb"
    continue
  fi
  if [[ "${climbed}" -ne 1 ]]; then
    NOTES="${NOTES}factor ${factor}: no LOITER_WAIT_RL within ${climb_s}s. "
    echo "spike: ${factor} climb timeout"
    continue
  fi

  # Measured, not requested: what Gazebo reached and the physics PX4 sent.
  SPIKE_GZ_STATS="climb: $(gz_rtf)"
  SPIKE_GZ_PHYSICS="$(gz_physics)"
  echo "spike: x${factor} ${SPIKE_GZ_STATS} | ${SPIKE_GZ_PHYSICS:-no physics log line}"
  compose stop mission_service || true
  duration=$((120 + 360 / factor))
  set +e
  compose run --rm --no-deps \
    -v "${PWD}/scripts:/ws/scripts:ro" \
    -e "SPIKE_SPEED_FACTOR=${factor}" \
    -e "SPIKE_SPEED_NOTES=${SPIKE_SPEED_NOTES}" \
    -e "SPIKE_GZ_STATS=${SPIKE_GZ_STATS}" \
    -e "SPIKE_GZ_PHYSICS=${SPIKE_GZ_PHYSICS}" \
    -e HOME=/tmp \
    mission_service \
    python3 /ws/scripts/rl_land_spike.py \
      --duration-s "${duration}" \
      --output "/artifacts/${RUN_ID}/rl_land_spike.json" \
      --markdown "/artifacts/${RUN_ID}/rl_land_spike.md"
  SPIKE_RC=$?
  set -e
  compose stop px4_sitl || true
  # The entrypoint copies ulogs after PX4 exits. Give that copy a moment.
  sleep 3
  ulog=""
  if [[ -d "${RUN_DIR}/ulog" ]]; then
    ulog="$(find "${RUN_DIR}/ulog" -name '*.ulg' -type f -print -quit 2>/dev/null || true)"
  fi
  if [[ -n "${ulog}" && -f "${RUN_DIR}/rl_land_spike.json" ]]; then
    python3 scripts/rl_land_spike.py \
      --merge-report "${RUN_DIR}/rl_land_spike.json" \
      --ulog "${ulog}" \
      --markdown "${RUN_DIR}/rl_land_spike.md" || true
  fi
  mission_status="unknown"
  mission_cid="$(first_line "$(compose ps -a -q mission_service || true)")"
  if [[ -n "${mission_cid}" ]]; then
    mission_status="$(docker inspect -f '{{.State.Status}}' "${mission_cid}" 2>/dev/null || echo missing)"
  fi
  NOTES="${NOTES}factor ${factor}: mission_service ${mission_status} after stop. "
  if [[ "${SPIKE_RC}" -eq 0 ]]; then
    USED="${factor}"
    STABLE=1
    NOTES="${NOTES}factor ${factor}: capture finished (exit 0). "
  elif [[ "${SPIKE_RC}" -eq 2 ]]; then
    NOTES="${NOTES}factor ${factor}: spike exit 2 (ROS missing in the container). "
    USED="${factor}"
    echo "spike: ROS missing, not trying further factors"
    break
  else
    NOTES="${NOTES}factor ${factor}: spike exit ${SPIKE_RC} (no vehicle_status or capture error). "
    echo "spike: ${factor} capture exit ${SPIKE_RC}"
  fi
done

mkdir -p "artifacts/${BASE_RUN_ID}"
{
  echo "# Speed-factor comparison"
  echo
  echo "Factors requested: ${FACTORS[*]}"
  echo
  echo "${NOTES:-none}"
} > "artifacts/${BASE_RUN_ID}/comparison.md"
cp "artifacts/${BASE_RUN_ID}/comparison.md" "artifacts/${BASE_RUN_ID}/rl_land_spike.md"
RUN_ID="${BASE_RUN_ID}"
RUN_DIR="artifacts/${BASE_RUN_ID}"

if [[ "${STABLE}" -ne 1 ]]; then
  echo "spike: no factor finished a capture. ${NOTES}"
  finalize 1
fi
echo "spike: finished factors, last capture PX4_SIM_SPEED_FACTOR=${USED}"
finalize 0
