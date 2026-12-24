#!/usr/bin/env bash
# Entry point of the px4_sitl container.
#  1. Exports every value from the PX4 params file as PX4_PARAM_<NAME>=<VALUE>
#     (PX4's rcS applies these with `param set`, see includes/px4_params/README.md).
#  2. Resolves the micro_xrce_agent container IP and passes it as UXRCE_DDS_AG_IP.
#  3. Starts Gazebo, then loops PX4 SITL with PX4_GZ_STANDALONE=1.
#     A training reset (hold file) shuts PX4 down and spawns it again.
#     An unexpected PX4 exit still ends the container, so compose can retry.
#  4. On each PX4 exit copies the ulogs into $ARTIFACTS_DIR/$RUN_ID/ulog.
set -euo pipefail

log() { printf '{"service":"px4_sitl","run_id":"%s","msg":"%s"}\n' "${RUN_ID:-manual}" "$*"; }

PARAMS_FILE="${PX4_PARAMS_FILE:-/px4_params/gps_only_fw.params}"
# Compose bind-mounts includes/px4_params, so MODEL_SCALE≠1 must select
# baked/s<S>.params unless the caller already set a non-stock PX4_PARAMS_FILE
# (rl_land, Autotune override).
if python3 -c "import os,sys; s=float(os.environ.get('MODEL_SCALE') or '1'); sys.exit(0 if abs(s-1.0)>1e-12 else 1)"; then
  case "${PARAMS_FILE}" in
    */gps_only_fw.params|gps_only_fw.params)
      tag="s$(python3 -c "print(f\"{float('${MODEL_SCALE:-1}'):g}\")")"
      PARAMS_FILE="/px4_params/baked/${tag}.params"
      log "MODEL_SCALE=${MODEL_SCALE} selects ${PARAMS_FILE}"
      ;;
  esac
fi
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
# Move the log dir aside and copy it after the next PX4 has been allowed to
# start. A full flight's ulog must not sit on the reset path.
stage_logs() {
  local src="${BUILD_DIR}/rootfs/log"
  [[ -d "${src}" ]] || return 0
  mkdir -p "${ART_DIR}" 2>/dev/null || return 0
  local staged="${ART_DIR}/.ulog_staging_${$}_${RANDOM}"
  if mv "${src}" "${staged}" 2>/dev/null; then
    (
      mkdir -p "${ART_DIR}/ulog" 2>/dev/null || exit 0
      cp -a "${staged}/." "${ART_DIR}/ulog/" 2>/dev/null || true
      rm -rf "${staged}"
    ) &
  fi
}
px4_pid=""
gz_pid=""
reset_pid=""
HOLD="${FWRL_PX4_HOLD:-/tmp/fwrl_px4_hold}"
# shellcheck disable=SC2317  # invoked via trap
on_term() {
  log "stopping PX4"
  if [[ -n "${px4_pid}" ]]; then
    kill -TERM "${px4_pid}" 2>/dev/null || true
  fi
  if [[ -n "${gz_pid}" ]]; then
    kill -TERM "${gz_pid}" 2>/dev/null || true
  fi
  if [[ -n "${reset_pid}" ]]; then
    kill -TERM "${reset_pid}" 2>/dev/null || true
  fi
}
trap on_term TERM INT

# Gazebo stays up across a training reset. PX4 is the process that loops.
# PX4_GZ_STANDALONE=1 makes px4-rc.gzsim attach to this server and spawn the
# model; it does not start a second world. A shutdown then does not kill Gazebo.
rm -f "${HOLD}"
# A container start is a new world. Drop a spawn name left by an old reset.
rm -f "${FWRL_SPAWN_NAME_FILE:-/tmp/fwrl_next_spawn}"
python3 /usr/local/bin/sim_reset.py &
reset_pid=$!

# px4-rc.gzsim publishes /gui/track with `gz topic -p` after the spawn, in the
# same shell that still has to finish booting PX4. Headless has no subscriber.
# Run that one publish in the background so discovery cannot hold the new
# autopilot. `gz sim` and `gz service` stay in the foreground.
GZ_REAL="$(command -v gz)"
mkdir -p /tmp/fwrl_bin
cat > /tmp/fwrl_bin/gz << EOF
#!/bin/sh
if [ "\$1" = "topic" ]; then
  case " \$* " in
    *" -p "*|*" --pub "*)
      ${GZ_REAL} "\$@" >/tmp/fwrl_gz_topic.log 2>&1 &
      exit 0
      ;;
  esac
fi
# px4-rc.gzsim (v1.18) calls set_spherical_coordinates and set_physics on
# every PX4 start. The first call moves the world origin onto PX4_HOME_* and
# sets PX4_SIM_SPEED_FACTOR. A hot respawn runs that script again against the
# world that is already there. The second set_physics lined up with
# "GPS Horizontal Pos Drift too high" (EKF2_REQ_HDRIFT, 0.1 m/s) on the new
# aircraft, and the second origin write is the same class of live-world
# change. Both stay applied from the first boot.
if [ "\$1" = "service" ]; then
  state_dir="\${FWRL_GZ_STATE_DIR:-/tmp}"
  case " \$* " in
    *set_physics*|*set_spherical_coordinates*)
      case " \$* " in
        *set_physics*) flag="\$state_dir/fwrl_physics_set" ;;
        *) flag="\$state_dir/fwrl_origin_set" ;;
      esac
      if [ -f "\$flag" ]; then
        exit 0
      fi
      ${GZ_REAL} "\$@"
      status=\$?
      if [ "\$status" -eq 0 ]; then
        touch "\$flag"
      fi
      exit "\$status"
      ;;
  esac
fi
exec ${GZ_REAL} "\$@"
EOF
chmod +x /tmp/fwrl_bin/gz
export PATH="/tmp/fwrl_bin:${PATH}"

if [[ -f "${BUILD_DIR}/rootfs/gz_env.sh" ]]; then
  set +u
  # shellcheck disable=SC1091
  source "${BUILD_DIR}/rootfs/gz_env.sh"
  set -u
fi
WORLD_SDF="/px4/Tools/simulation/gz/worlds/${PX4_GZ_WORLD}.sdf"
# Same launch as PX4 v1.18 px4-rc.gzsim. Harmonic loads plugins from
# GZ_SIM_SERVER_CONFIG_PATH, which gz_env.sh points at server.config.
# The `gz sim` CLI in this image rejects --server-config.
log "starting Gazebo world=${PX4_GZ_WORLD}"
gz sim --verbose="${GZ_VERBOSE:-1}" -r -s "${WORLD_SDF}" &
gz_pid=$!

# Same ready check as PX4 v1.18 px4-rc.gzsim once the world name is known:
# /world/<name>/scene/info has a service provider. `gz topic -l` returns
# before discovery finishes, so a clock-topic grep never sees the topic and
# PX4 never starts.
log "waiting for Gazebo world=${PX4_GZ_WORLD}"
ready=0
for _ in $(seq 1 60); do
  if ! kill -0 "${gz_pid}" 2>/dev/null; then
    log "Gazebo exited before the world was ready"
    exit 4
  fi
  if gz service -i --service "/world/${PX4_GZ_WORLD}/scene/info" 2>&1 | grep -q "Service providers"; then
    ready=1
    break
  fi
  sleep 1
done
if [[ "${ready}" -ne 1 ]]; then
  log "Gazebo world ${PX4_GZ_WORLD} scene service was not ready"
  exit 4
fi

export PX4_GZ_STANDALONE=1
# px4-rc.gzsim names the model ${MODEL}_${px4_instance} and passes that to
# both the create call and `gz_bridge start -n`. gz-sim 8.16 does not drop
# the navsat / mag / baro publishers when the model entity is removed, so a
# second create of the same name puts two GPS streams on one topic. The
# override keeps px4_instance at 0 (MAVLink and uXRCE stay put) and only
# changes the Gazebo name. Absent FWRL_SPAWN_NAME, the stock name is used.
# The file in etc/ is what a fresh rootfs is copied from. rootfs/etc appears
# only after PX4 has run, and a later start reads that copy.
patch_gzsim() {
  local gzsim="$1"
  [[ -f "${gzsim}" ]] || return 0
  if grep -q 'FWRL_SPAWN_NAME' "${gzsim}"; then
    return 0
  fi
  # The ${} is text written into px4-rc.gzsim. This shell must not expand it.
  # shellcheck disable=SC2016
  if ! grep -q 'MODEL_NAME_INSTANCE="${MODEL_NAME}_${px4_instance}"' "${gzsim}"; then
    log "px4-rc.gzsim has no MODEL_NAME_INSTANCE assignment to override (${gzsim})"
    exit 4
  fi
  # shellcheck disable=SC2016
  sed -i 's|MODEL_NAME_INSTANCE="${MODEL_NAME}_${px4_instance}"|MODEL_NAME_INSTANCE="${FWRL_SPAWN_NAME:-${MODEL_NAME}_${px4_instance}}"|' "${gzsim}"
  log "px4-rc.gzsim spawn name can be overridden (${gzsim})"
}
if [[ ! -f "${BUILD_DIR}/etc/init.d-posix/px4-rc.gzsim" ]]; then
  log "px4-rc.gzsim missing at ${BUILD_DIR}/etc/init.d-posix/px4-rc.gzsim"
  exit 4
fi
patch_gzsim "${BUILD_DIR}/etc/init.d-posix/px4-rc.gzsim"
patch_gzsim "${BUILD_DIR}/rootfs/etc/init.d-posix/px4-rc.gzsim"
while true; do
  while [[ -f "${HOLD}" ]]; do
    sleep 0.05
  done
  # Create path. A set PX4_GZ_MODEL_NAME makes px4-rc.gzsim attach to the
  # model that is already there, which after a landing is the touchdown.
  # The pose is explicit so the spawn is the world origin (the pad). v1.18
  # logs "Gazebo model pose:" from this value. Upstream still discards the
  # create Boolean; sim_reset.py fails the reset if the old model is listed.
  unset PX4_GZ_MODEL_NAME
  # Stock spawn is z=0. Wheel bottoms sit 0.15 m below the model origin
  # (joint -0.12 m, radius 0.03 m). PX4 spawn pose overrides the SDF pose,
  # so a scaled cessna keeps that same 0.15 m start penetration:
  # z = 0.15*(S-1). S=1 stays 0.
  spawn_z="$(python3 -c "s=float('${MODEL_SCALE:-1}'); print(0.0 if abs(s-1.0)<1e-12 else 0.15*(s-1.0))")"
  export PX4_GZ_MODEL_POSE="0,0,${spawn_z},0,0,0"
  # PX4 copies etc/ into rootfs on its first start. Patch that copy too.
  patch_gzsim "${BUILD_DIR}/rootfs/etc/init.d-posix/px4-rc.gzsim"
  unset FWRL_SPAWN_NAME
  spawn_file="${FWRL_SPAWN_NAME_FILE:-/tmp/fwrl_next_spawn}"
  if [[ -s "${spawn_file}" ]]; then
    spawn_name="$(tr -d '[:space:]' < "${spawn_file}")"
    if [[ ! "${spawn_name}" =~ ^[A-Za-z0-9_]+$ ]]; then
      log "refusing spawn name ${spawn_name}"
      exit 4
    fi
    export FWRL_SPAWN_NAME="${spawn_name}"
  fi
  log "starting PX4 SYS_AUTOSTART=${PX4_SYS_AUTOSTART} model=${PX4_SIM_MODEL} world=${PX4_GZ_WORLD} pose=${PX4_GZ_MODEL_POSE} spawn=${FWRL_SPAWN_NAME:-default} headless=${HEADLESS:-0}"
  # PX4 SITL and px4-rc.gzsim look for rootfs/gz_env.sh in the working directory.
  # -d skips the interactive pxh shell.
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
  if [[ -f "${HOLD}" ]]; then
    stage_logs
    log "PX4 exited for training reset"
    continue
  fi
  copy_logs
  log "PX4 exited with code ${rc}"
  kill -TERM "${gz_pid}" 2>/dev/null || true
  kill -TERM "${reset_pid}" 2>/dev/null || true
  exit "${rc}"
done
