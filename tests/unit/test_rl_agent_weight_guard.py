"""Seam: ensure_weights_approved — hash gate before PPO.load."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rl_agent.weight_guard import (
    UnapprovedWeightsError,
    ensure_weights_approved,
    resolve_approvals_path,
    sha256_file,
)


def test_ensure_weights_approved_accepts_listed_hash(tmp_path: Path) -> None:
    model = tmp_path / "model.zip"
    model.write_bytes(b"fake-weights")
    digest = sha256_file(model)
    approvals = tmp_path / "APPROVED.json"
    approvals.write_text(json.dumps({"approved": [{"sha256": digest}]}), encoding="utf-8")
    assert ensure_weights_approved(model, approvals) == digest


def test_ensure_weights_approved_refuses_unlisted_hash(tmp_path: Path) -> None:
    model = tmp_path / "model.zip"
    model.write_bytes(b"fake-weights")
    approvals = tmp_path / "APPROVED.json"
    approvals.write_text(json.dumps({"approved": [{"sha256": "0" * 64}]}), encoding="utf-8")
    with pytest.raises(UnapprovedWeightsError, match="not in"):
        ensure_weights_approved(model, approvals)


def test_resolve_approvals_defaults_to_sibling_approved_json(tmp_path: Path) -> None:
    model = tmp_path / "model.zip"
    model.write_bytes(b"x")
    assert resolve_approvals_path(model, None) == tmp_path / "APPROVED.json"
    explicit = tmp_path / "other.json"
    assert resolve_approvals_path(model, explicit) == explicit
