"""CLI: ``python3 -m scripts.cleanup [--down] [--images] [--artifacts N] [--dry-run]``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import artifacts, docker_resources


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cleanup", description="Clean up this project's Docker resources/artifacts.")
    ap.add_argument("--down", action="store_true", help="stop and remove containers/network/volumes")
    ap.add_argument("--images", action="store_true", help="also remove fwrl/* images")
    ap.add_argument("--artifacts", type=int, metavar="KEEP", help="keep only the KEEP newest run folders")
    ap.add_argument("--dry-run", action="store_true", help="print what would happen")
    args = ap.parse_args(argv)
    rc = 0
    if args.down:
        rc |= docker_resources.down(args.dry_run)
    if args.images:
        rc |= docker_resources.remove_images(args.dry_run)
    if args.artifacts is not None:
        artifacts.prune(Path(__file__).resolve().parents[2] / "artifacts", args.artifacts, args.dry_run)
    if not (args.down or args.images or args.artifacts is not None):
        ap.print_help()
    return rc


if __name__ == "__main__":
    sys.exit(main())
