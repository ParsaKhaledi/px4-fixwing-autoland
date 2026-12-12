"""Hash / approval gate for Stable-Baselines3 weight files.

``PPO.load`` deserializes pickle inside the zip. Only call it on weights
whose SHA-256 is listed in an ``APPROVED.json`` (same shape as the flight
loader), or on a path the operator already trusts for offline training.

No SB3 import here so unit tests can exercise the gate without torch.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


class UnapprovedWeightsError(RuntimeError):
    """Weights whose digest is not listed in the approvals file."""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def approved_hashes(path: Path) -> set[str]:
    """SHA-256 values listed in ``APPROVED.json`` (``{"approved": [{"sha256": ...}, ...]}``)."""
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(item["sha256"]).lower() for item in data.get("approved", [])}


def resolve_model_file(model_path: Path | str) -> Path:
    """Resolve ``model.zip`` when the caller omits the suffix (SB3 naming)."""
    path = Path(model_path)
    if path.is_file():
        return path
    zipped = Path(str(path) + ".zip")
    if zipped.is_file():
        return zipped
    raise FileNotFoundError(f"PPO model not found: {model_path}")


def resolve_approvals_path(model_path: Path | str, approvals: Path | str | None) -> Path:
    """Explicit approvals file, or ``APPROVED.json`` next to the weight file."""
    if approvals is not None:
        return Path(approvals)
    return resolve_model_file(model_path).parent / "APPROVED.json"


def ensure_weights_approved(model_path: Path | str, approvals: Path | str) -> str:
    """Return the file digest if it is listed in ``approvals``, else raise.

    Resolves ``model.zip`` when the caller passes a path without the suffix,
    matching Stable-Baselines3's save/load naming.
    """
    path = resolve_model_file(model_path)
    digest = sha256_file(path)
    approved = approved_hashes(Path(approvals))
    if digest not in approved:
        raise UnapprovedWeightsError(
            f"{path}: sha256 {digest[:12]} is not in {approvals}. Refuse pickle load of unapproved weights."
        )
    return digest
