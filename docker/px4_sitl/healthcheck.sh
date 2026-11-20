#!/usr/bin/env bash
# Healthy when: the Gazebo server runs, PX4 publishes vehicle_status (heartbeat),
# and the uXRCE-DDS client reports "Running, connected" to the agent.
set -euo pipefail
BIN=/px4/build/px4_sitl_default/bin
cd /px4/build/px4_sitl_default/rootfs
pgrep -f "gz sim" >/dev/null
timeout 4 "${BIN}/px4-listener" vehicle_status -n 1 >/dev/null 2>&1
timeout 4 "${BIN}/px4-uxrce_dds_client" status 2>&1 | grep -q "Running, connected"
