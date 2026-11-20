#!/usr/bin/env bash
# Unit + contract tests (no Docker, no ROS). Writes JUnit XML and coverage into artifacts/.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p artifacts/unit
pytest -m "unit or contract" --junitxml=artifacts/unit/junit.xml \
  --cov --cov-report=term --cov-report=xml:artifacts/unit/coverage.xml "$@"
