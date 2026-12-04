#!/usr/bin/env bash
# All static checks, same as pre-commit: ruff, mypy, shellcheck, hadolint, yamllint,
# README-per-folder and the coverage table check.
set -euo pipefail
cd "$(dirname "$0")/.."
ruff check .
ruff format --check .
mypy --config-file pyproject.toml src/mission_service/mission_service src/fake_rl/fake_rl src/rl_service/rl_service tests scripts
# .agents holds copied skill scripts. They are not this repo's shell.
mapfile -t shells < <(git ls-files '*.sh' 2>/dev/null | grep -v '^\.agents/' || find . -name '*.sh' -not -path './artifacts/*' -not -path './.agents/*')
shellcheck "${shells[@]}"
mapfile -t dockerfiles < <(find docker -name Dockerfile)
hadolint "${dockerfiles[@]}"
yamllint -c .yamllint.yaml .
python3 scripts/check_readmes.py
python3 scripts/check_coverage_table.py
echo "lint: all checks passed"
