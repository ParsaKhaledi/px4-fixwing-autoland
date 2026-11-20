"""Prune old run folders under ./artifacts, keeping the newest N."""

from __future__ import annotations

import shutil
from pathlib import Path


def prune(root: Path, keep: int, dry_run: bool = False) -> list[Path]:
    """Delete all but the ``keep`` newest run folders; return what was (or would be) removed."""
    if not root.is_dir():
        return []
    runs = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    victims = runs[keep:]
    for path in victims:
        print(("DRY-RUN rm -r " if dry_run else "rm -r ") + str(path))
        if not dry_run:
            shutil.rmtree(path)
    return victims
