#!/usr/bin/env bash
# Vendored RL core tests (no ROS, no Docker, no Stable-Baselines3).
# Needs numpy and gymnasium. See src/rl_agent/requirements.txt.
# No artifact upload: the account quota is full, and these logs are short.
set -euo pipefail
cd "$(dirname "$0")/.."
pytest src/rl_agent/rl_agent/tests -q --tb=short "$@"
