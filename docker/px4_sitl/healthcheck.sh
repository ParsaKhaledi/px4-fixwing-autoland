#!/usr/bin/env bash
# Healthy when Gazebo is up and PX4 is publishing.
# A training reset stops PX4 for a few seconds while Gazebo stays up. A missing
# vehicle_status (or a dropped uXRCE link) for under 30 s does not fail the
# container. A dead `gz sim` still fails it.
set -euo pipefail
BIN=/px4/build/px4_sitl_default/bin
STAMP=/tmp/fwrl_px4_health_ok
cd /px4/build/px4_sitl_default/rootfs
pgrep -f "gz sim" >/dev/null
ok=0
if timeout 4 "${BIN}/px4-listener" vehicle_status -n 1 >/dev/null 2>&1 \
  && timeout 4 "${BIN}/px4-uxrce_dds_client" status 2>&1 | grep -q "Running, connected"; then
  ok=1
fi
now=$(date +%s)
if [[ "${ok}" -eq 1 ]]; then
  printf '%s\n' "${now}" > "${STAMP}"
  exit 0
fi
if [[ -f "${STAMP}" ]]; then
  then_s=$(tr -cd '0-9' < "${STAMP}")
  if [[ -n "${then_s}" ]] && (( now - then_s < 30 )); then
    exit 0
  fi
fi
exit 1
