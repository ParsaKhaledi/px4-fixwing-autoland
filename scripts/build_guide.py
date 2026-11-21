#!/usr/bin/env python3
"""Render docs/guide/guide.html to PDF with headless Chrome/Chromium.

Usage: python scripts/build_guide.py [output.pdf]
Default output: docs/guide/px4_fw_rl_landing_sim_guide.pdf (git-ignored).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")


def find_browser() -> str:
    for name in CANDIDATES:
        path = shutil.which(name)
        if path:
            return path
    raise SystemExit(f"no headless browser found (tried {', '.join(CANDIDATES)})")


def build(out: Path) -> Path:
    src = ROOT / "docs/guide/guide.html"
    cmd = [
        find_browser(),
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--allow-file-access-from-files",
        f"--print-to-pdf={out}",
        src.as_uri(),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=180)
    if not out.is_file() or out.stat().st_size < 10_000:
        raise SystemExit(f"PDF not written or too small: {out}")
    print(f"wrote {out}")
    return out


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/guide/px4_fw_rl_landing_sim_guide.pdf"
    build(target.resolve())
