#!/usr/bin/env python3
"""Fail if a row of docs/coverage.md has no test, or names a test file that does not exist."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(path: Path = ROOT / "docs" / "coverage.md") -> list[str]:
    problems: list[str] = []
    rows = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.startswith("|") and not re.match(r"^\|\s*[-:]", line)
    ]
    for line in rows[1:]:  # skip header
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 3:
            problems.append(f"malformed row: {line}")
            continue
        component, tests = cells[0], cells[2]
        files = re.findall(r"`(tests/[^`:]+\.py)", tests)
        if not files:
            problems.append(f"no test listed for: {component}")
        for f in files:
            if not (ROOT / f).is_file():
                problems.append(f"{component}: test file {f} does not exist")
    return problems


if __name__ == "__main__":
    issues = check()
    for i in issues:
        print(i)
    sys.exit(1 if issues else 0)
