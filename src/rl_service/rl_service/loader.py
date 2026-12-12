"""Load a policy artifact: manifest, SHA-256 check, approval guard, policy object.

An artifact is a folder with ``MANIFEST.json``::

    {"schema_version": 1, "name": ..., "version": ..., "kind": ...,
     "trained": false, "artifact": "<file>", "sha256": "<hex of that file>"}

Kinds:

``deterministic_baseline``  ``artifact`` is the baseline's ``params.json``.
                            Not learned, so no approval is needed.
``sb3_ppo``                 ``artifact`` is a Stable-Baselines3 ``.zip``. Refused
                            unless its SHA-256 is listed in ``APPROVED.json``
                            (the untrained-policy guard, plan §3.3). Even when
                            approved it is refused today: the RlObservation ->
                            LandingEnv observation adapter is not built yet.

The hash is always checked against the manifest, so an edited artifact fails
loudly instead of flying silently. No ROS imports.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .baseline_policy import BaselineParams, BaselinePolicy
from .policy import Policy

SUPPORTED_SCHEMA = 1
KIND_BASELINE = "deterministic_baseline"
KIND_PPO = "sb3_ppo"
KINDS = (KIND_BASELINE, KIND_PPO)


class PolicyLoadError(RuntimeError):
    """The artifact is missing, malformed, tampered with, or of an unusable kind."""


class UnapprovedPolicyError(PolicyLoadError):
    """Learned weights whose hash is not in APPROVED.json (plan §3.3 guard)."""


@dataclass
class LoadedPolicy:
    """A ready-to-run policy plus what the logs and the grader need to identify it."""

    policy: Policy
    name: str
    version: str
    kind: str
    sha256: str
    trained: bool
    manifest: dict[str, Any] = field(default_factory=dict)

    @property
    def label(self) -> str:
        """``<name>@sha256:<first 12 hex>``. Sent as RlRequest.rl_name; the grader looks for it."""
        return f"{self.name}@sha256:{self.sha256[:12]}"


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
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {str(item["sha256"]).lower() for item in data.get("approved", [])}
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise PolicyLoadError(f"{path}: unreadable approvals file: {exc}") from exc


def load_policy(policy_dir: str | Path, approvals: str | Path | None = None) -> LoadedPolicy:
    """Load and verify the artifact in ``policy_dir``. Raises :class:`PolicyLoadError`."""
    root = Path(policy_dir)
    manifest_path = root / "MANIFEST.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PolicyLoadError(f"{manifest_path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise PolicyLoadError(f"{manifest_path}: not a JSON object")
    if manifest.get("schema_version") != SUPPORTED_SCHEMA:
        raise PolicyLoadError(f"{manifest_path}: schema_version must be {SUPPORTED_SCHEMA}")
    for key in ("name", "version", "kind", "artifact", "sha256"):
        if not isinstance(manifest.get(key), str) or not manifest[key]:
            raise PolicyLoadError(f"{manifest_path}: '{key}' missing")
    kind = manifest["kind"]
    if kind not in KINDS:
        raise PolicyLoadError(f"{manifest_path}: unknown kind {kind!r}; expected one of {KINDS}")
    root_resolved = root.resolve()
    artifact = (root / manifest["artifact"]).resolve()
    if not artifact.is_relative_to(root_resolved):
        raise PolicyLoadError(
            f"{manifest['artifact']!r}: artifact path escapes policy directory {root_resolved}"
        )
    if not artifact.is_file():
        raise PolicyLoadError(f"artifact not found: {artifact}")
    digest = sha256_file(artifact)
    if digest != manifest["sha256"].lower():
        raise PolicyLoadError(f"{artifact}: sha256 {digest} does not match the manifest ({manifest['sha256']})")

    if kind == KIND_BASELINE:
        if manifest.get("trained", False):
            raise PolicyLoadError(f"{manifest_path}: a deterministic baseline cannot be marked trained")
        try:
            params = BaselineParams.from_dict(json.loads(artifact.read_text(encoding="utf-8")))
        except ValueError as exc:
            raise PolicyLoadError(f"{artifact}: {exc}") from exc
        return LoadedPolicy(
            BaselinePolicy(params), manifest["name"], manifest["version"], kind, digest, False, manifest
        )

    # sb3_ppo: learned weights. The guard comes first, whatever else is true.
    approvals_path = Path(approvals) if approvals is not None else root / "APPROVED.json"
    if digest not in approved_hashes(approvals_path):
        raise UnapprovedPolicyError(
            f"{artifact}: PPO weights sha256 {digest[:12]} are not in {approvals_path}. "
            "Unapproved policies never fly (acceptance gate, rl_integration_plan.md §3.3)."
        )
    raise PolicyLoadError(
        "approved PPO weights found, but the RlObservation -> LandingEnv observation adapter "
        "for Stable-Baselines3 is not built yet (next PR, see docs/rl_mission_and_training_guide.md)"
    )
