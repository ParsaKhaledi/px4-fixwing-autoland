#!/usr/bin/env python3
"""Fail if any project folder lacks a README.md (Parsa's docs rule)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# .qground is QGC's runtime home (gui profile). It is not a project folder.
# .agents is a copied third-party skill tree (mattpocock/skills), not project docs.
SKIP = {
    ".git",
    ".qground",
    ".agents",
    "artifacts",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "build",
    "resource",
}


def missing_readmes(root: Path = ROOT) -> list[Path]:
    out = []
    for d in [root, *sorted(p for p in root.rglob("*") if p.is_dir())]:
        rel = d.relative_to(root)
        if any(part in SKIP or part.endswith(".egg-info") for part in rel.parts):
            continue
        # graphify's AST cache / dated backups are regenerated, not project docs.
        if "graphify-out" in rel.parts and "cache" in rel.parts:
            continue
        if len(rel.parts) >= 2 and rel.parts[0] == "graphify-out":
            # e.g. graphify-out/2026-12-06 from `graphify update` backups
            stamp = rel.parts[1]
            if len(stamp) == 10 and stamp[4] == "-" and stamp[7] == "-" and stamp[:4].isdigit():
                continue
        # .github/ is exempt on purpose: GitHub shows .github/README.md on the
        # repo front page instead of the root README. .github/workflows/README.md
        # documents the CI config instead.
        if rel == Path(".github"):
            continue
        if not (d / "README.md").is_file():
            out.append(rel)
    return out


if __name__ == "__main__":
    missing = missing_readmes()
    for m in missing:
        print(f"missing README.md in {m}/")
    sys.exit(1 if missing else 0)
