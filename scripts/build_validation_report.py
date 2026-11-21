#!/usr/bin/env python3
"""Render docs/validation_report.md to docs/validation_report.pdf.

Same headless-Chrome path as scripts/build_guide.py. Image links in the
markdown are relative to docs/, and the HTML is written there so they resolve.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import markdown  # type: ignore[import-untyped]

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>SITL validation report</title>
<style>
body { font-family: "Liberation Sans", sans-serif; max-width: 920px; margin: 1.5em auto; color: #1a1a1a; }
img { max-width: 100%; }
table { border-collapse: collapse; width: 100%; margin: 1em 0; }
th, td { border: 1px solid #ccc; padding: 4px 8px; vertical-align: top; text-align: left; }
th { background: #f3f3f3; }
code { font-family: "Liberation Mono", monospace; font-size: 0.9em; }
pre { background: #f6f6f6; padding: 0.6em; overflow: auto; }
</style></head><body>
{body}
</body></html>
"""


def find_browser() -> str:
    for name in CANDIDATES:
        path = shutil.which(name)
        if path:
            return path
    raise SystemExit(f"no headless browser found (tried {', '.join(CANDIDATES)})")


def build(md: Path, pdf: Path) -> Path:
    body = markdown.markdown(md.read_text(encoding="utf-8"), extensions=["tables", "fenced_code"])
    html_path = md.with_suffix(".html")
    html_path.write_text(HTML.replace("{body}", body, 1), encoding="utf-8")
    cmd = [
        find_browser(),
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--allow-file-access-from-files",
        f"--print-to-pdf={pdf.resolve()}",
        html_path.resolve().as_uri(),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=180)
    html_path.unlink(missing_ok=True)
    if not pdf.is_file() or pdf.stat().st_size < 10_000:
        raise SystemExit(f"PDF not written or too small: {pdf}")
    print(f"wrote {pdf} ({pdf.stat().st_size} bytes)")
    return pdf


if __name__ == "__main__":
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/validation_report.md"
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs/validation_report.pdf"
    build(source, target)
