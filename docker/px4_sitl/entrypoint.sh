#!/usr/bin/env bash
# Entry point of the px4_sitl container.
#  1. Exports every value from the PX4 params file as PX4_PARAM_<NAME>=<VALUE>
#     (PX4's rcS applies these with `param set`, see includes/px4_params/README.md).
#  2. Resolves the micro_xrce_agent container IP and passes it as UXRCE_DDS_AG_IP.
#  3. Runs PX4 SITL (which starts Gazebo Harmonic, headless unless HEADLESS is empty).
#  4. On exit copies the PX4 ulogs into $ARTIFACTS_DIR/$RUN_ID/ulog and returns
#     PX4's exit code, so compose's bounded `restart: on-failure:N` can retry.
set -euo pipefail

log() { printf '{"service":"px4_sitl","run_id":"%s","msg":"%s"}\n' "${RUN_ID:-manual}" "$*"; }

PARAMS_FILE="${PX4_PARAMS_FILE:-/px4_params/gps_only_fw.params}"
AGENT_HOST="${XRCE_AGENT_HOST:-micro_xrce_agent}"
BUILD_DIR=/px4/build/px4_sitl_default
ART_DIR="${ARTIFACTS_DIR:-/artifacts}/${RUN_ID:-manual}"

# --- 1. params file -> PX4_PARAM_* env ------------------------------------------
if [[ ! -f "${PARAMS_FILE}" ]]; then
  log "params file not found: ${PARAMS_FILE}"; exit 2
fi
count=0
while read -r name value _; do
  [[ -z "${name}" || "${name}" == \#* ]] && continue
  [[ "${value}" == "?" ]] && continue          # read-back-only entries
  export "PX4_PARAM_${name}=${value}"
  count=$((count + 1))
done < <(sed 's/#.*//' "${PARAMS_FILE}")
log "exported ${count} PX4_PARAM_* overrides from ${PARAMS_FILE}"

# --- 2. agent IP -> UXRCE_DDS_AG_IP (int32 form of the IPv4 address) ---------------
agent_ip=""
for _ in $(seq 1 30); do
  agent_ip="$(getent hosts "${AGENT_HOST}" | awk '{print $1; exit}')" || true
  [[ -n "${agent_ip}" ]] && break
  sleep 1
done
if [[ -z "${agent_ip}" ]]; then
  log "cannot resolve ${AGENT_HOST}"; exit 3
fi
IFS=. read -r a b c d <<< "${agent_ip}"
ip_int=$(( (a << 24) | (b << 16) | (c << 8) | d ))
# PX4 stores the IP as a signed int32.
(( ip_int > 2147483647 )) && ip_int=$(( ip_int - 4294967296 ))
export PX4_PARAM_UXRCE_DDS_AG_IP="${ip_int}"
log "uXRCE-DDS agent ${AGENT_HOST}=${agent_ip} (UXRCE_DDS_AG_IP=${ip_int})"

# --- 3. run PX4 ----------------------------------------------------------------------
# Best-effort. This image stays at its build uid (1000 in CI) while the host
# directory may belong to someone else. A failed mkdir must not abort SITL.
mkdir -p "${ART_DIR}" 2>/dev/null || true
copy_logs() {
  if [[ -d "${BUILD_DIR}/rootfs/log" ]] && mkdir -p "${ART_DIR}/ulog"; then
    cp -r "${BUILD_DIR}/rootfs/log/." "${ART_DIR}/ulog/" 2>/dev/null || log "could not copy ulogs"
  fi
}
px4_pid=""
# shellcheck disable=SC2317  # invoked via trap
on_term() {
  log "stopping PX4"
  if [[ -n "${px4_pid}" ]]; then
    kill -TERM "${px4_pid}" 2>/dev/null || true
  fi
}
trap on_term TERM INT

log "starting PX4 SYS_AUTOSTART=${PX4_SYS_AUTOSTART} model=${PX4_SIM_MODEL} world=${PX4_GZ_WORLD} headless=${HEADLESS:-0}"
# PX4 SITL and px4-rc.gzsim look for rootfs/gz_env.sh in the working directory.
# -d skips the interactive pxh shell; the process stays in the foreground.
cd "${BUILD_DIR}/rootfs"
"${BUILD_DIR}/bin/px4" -d &
px4_pid=$!
set +e
wait "${px4_pid}"
rc=$?
# A trapped signal interrupts `wait`; wait again so PX4 can flush its ulog.
if kill -0 "${px4_pid}" 2>/dev/null; then
  wait "${px4_pid}"
  rc=$?
fi
set -e
copy_logs
log "PX4 exited with code ${rc}"
exit "${rc}"
