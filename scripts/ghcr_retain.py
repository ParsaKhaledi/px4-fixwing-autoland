#!/usr/bin/env python3
"""Keep only the last successful GHCR build of each project image.

Called from GitHub Actions after the headless flight passes on ``main``.
The build job has already pushed ``ghcr.io/parsakhaledi/<image>:<git sha>``.
This script points the ``latest`` tag at that same manifest digest, then
deletes every other package version.

Manifest lists (multi-arch indexes) and attestation or referrer manifests
that belong to the kept digest are not deleted. Untagged manifests that
could not be classified are left in place: dropping one can make the kept
tag unpullable when it is only an index entry.

Python 3.12, standard library only. ``GITHUB_TOKEN`` is read from the
environment and is never printed.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

# Image names match docker/compose.yaml (the name after the registry prefix).
IMAGES: tuple[str, ...] = ("px4_sitl", "micro_xrce_agent", "ros_apps", "qgc")
LATEST_TAG = "latest"
# Indexes first so a registry that content-negotiates returns the manifest
# list (and therefore its attestation children) rather than one platform.
MANIFEST_ACCEPT = ", ".join(
    [
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.docker.distribution.manifest.v2+json",
    ]
)
INDEX_MEDIA_TYPES = {
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
}
API_VERSION = "2022-11-28"
USER_AGENT = "px4-fixwing-autoland-ghcr-retain"


@dataclass(frozen=True)
class PackageVersion:
    """One GHCR package version. ``digest`` is the manifest digest."""

    id: int
    digest: str
    tags: tuple[str, ...]


def normalize_digest(value: str) -> str:
    """Return ``sha256:<hex>`` when ``value`` is a digest, otherwise the trimmed text."""
    text = value.strip().lower()
    if text.startswith("sha256:"):
        return text
    if len(text) == 64 and all(character in "0123456789abcdef" for character in text):
        return "sha256:" + text
    return text


def media_type(content_type: str) -> str:
    """Drop charset parameters. Registries reject them on a manifest PUT."""
    return content_type.split(";", 1)[0].strip()


def is_index(manifest: dict[str, Any]) -> bool:
    """True for an OCI index or a Docker manifest list."""
    media = str(manifest.get("mediaType") or "")
    if media in INDEX_MEDIA_TYPES:
        return True
    # Some lists omit mediaType and are recognised by having child manifests
    # and no image layers.
    return "manifests" in manifest and "layers" not in manifest


def child_digests(manifest: dict[str, Any]) -> set[str]:
    """Digests a manifest points at: index children, attestation subjects, in-toto subjects."""
    found: set[str] = set()
    entries = manifest.get("manifests") or []
    if isinstance(entries, list):
        for item in entries:
            if not isinstance(item, dict):
                continue
            digest = item.get("digest")
            if isinstance(digest, str) and digest:
                found.add(normalize_digest(digest))
            annotations = item.get("annotations") or {}
            if isinstance(annotations, dict):
                reference = annotations.get("vnd.docker.reference.digest")
                if isinstance(reference, str) and reference:
                    found.add(normalize_digest(reference))
    subjects = manifest.get("subject") or []
    if isinstance(subjects, list):
        for subject in subjects:
            if not isinstance(subject, dict):
                continue
            digest = subject.get("digest")
            if isinstance(digest, str) and digest:
                found.add(normalize_digest(digest))
    return found


def walk_manifests(
    root_digest: str,
    fetch_manifest: Callable[[str], dict[str, Any]],
    fetch_referrers: Callable[[str], list[str] | None],
) -> tuple[set[str], bool]:
    """Collect every digest that belongs to ``root_digest``.

    The boolean is true when untagged versions that are *not* in the set may
    be deleted. It is false when this registry did not tell us about
    referrers and the root manifest is not an index: an untagged attestation
    of the kept image might then be invisible, so it is left alone.
    """
    keep: set[str] = set()
    referrers_ok = True
    index_seen = False
    stack = [normalize_digest(root_digest)]
    while stack:
        digest = stack.pop()
        if digest in keep:
            continue
        manifest = fetch_manifest(digest)
        keep.add(digest)
        if is_index(manifest):
            index_seen = True
        for child in child_digests(manifest):
            if child not in keep:
                stack.append(child)
        referrers = fetch_referrers(digest)
        if referrers is None:
            referrers_ok = False
            continue
        for referrer in referrers:
            referrer_digest = normalize_digest(referrer)
            if referrer_digest not in keep:
                stack.append(referrer_digest)
    # An index already lists its platform manifests and its attestation
    # children, so a missing referrers API does not hide them.
    return keep, index_seen or referrers_ok


def absorb_referencing_versions(
    versions: list[PackageVersion],
    keep: set[str],
    fetch_manifest: Callable[[str], dict[str, Any]],
) -> bool:
    """Add untagged versions whose manifest points at a kept digest.

    Returns false when a manifest could not be read. The caller then refuses
    to delete unclassified untagged versions.
    """
    readable = True
    for version in versions:
        if version.tags or version.digest in keep:
            continue
        try:
            manifest = fetch_manifest(version.digest)
        except Exception as exc:
            # Any read failure keeps the untagged manifest. Deleting it might
            # drop an attestation the index still points at.
            print(f"warn: could not read untagged manifest {version.digest}: {exc}", file=sys.stderr)
            readable = False
            continue
        if child_digests(manifest) & keep:
            keep.add(version.digest)
    return readable


def versions_to_delete(
    versions: list[PackageVersion],
    keep_digests: set[str],
    keep_tags: set[str],
    *,
    delete_unknown_untagged: bool,
) -> list[PackageVersion]:
    """Versions that are not the kept build.

    Raises ``ValueError`` instead of returning a list when the kept build is
    not visible in ``versions``. Deleting in that state could remove the
    manifest that was just pushed.
    """
    if not keep_digests:
        raise ValueError("refusing to delete when no digest is kept")
    listed = False
    doomed: list[PackageVersion] = []
    for version in versions:
        tagged_keep = any(tag in keep_tags for tag in version.tags)
        if version.digest in keep_digests or tagged_keep:
            listed = True
            continue
        if not version.tags and not delete_unknown_untagged:
            continue
        doomed.append(version)
    if not listed:
        raise ValueError("refusing to delete because the kept build is not in the version list")
    return doomed


def parse_version(raw: dict[str, Any]) -> PackageVersion:
    """Parse one element of the GitHub package-versions API."""
    metadata = raw.get("metadata") or {}
    container = metadata.get("container") if isinstance(metadata, dict) else {}
    tags_raw = container.get("tags") if isinstance(container, dict) else []
    tags = tuple(str(tag) for tag in tags_raw) if isinstance(tags_raw, list) else ()
    return PackageVersion(id=int(raw["id"]), digest=normalize_digest(str(raw.get("name", ""))), tags=tags)


def next_page(link_header: str | None) -> str | None:
    """URL of the next GitHub API page, if the Link header has ``rel=next``."""
    if not link_header:
        return None
    for part in link_header.split(","):
        if 'rel="next"' not in part:
            continue
        start = part.find("<")
        end = part.find(">")
        if start != -1 and end > start:
            return part[start + 1 : end]
    return None


class GhcrError(RuntimeError):
    """Registry or packages API failure, with the HTTP status when there is one."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class GhcrClient:
    """Small GHCR + GitHub packages client. One registry token per image."""

    def __init__(self, actor: str, token: str, api_owner: str, registry_owner: str) -> None:
        self.actor = actor
        self.token = token
        self.api_owner = api_owner
        self.registry_owner = registry_owner
        self._registry_tokens: dict[str, str] = {}

    def _open(self, request: urllib.request.Request) -> tuple[int, str, bytes]:
        request.add_header("User-Agent", USER_AGENT)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                content_type = media_type(response.headers.get("Content-Type", ""))
                digest = response.headers.get("Docker-Content-Digest", "")
                link = response.headers.get("Link", "")
                # Callers need the media type, the digest, and the pagination link.
                body = response.read()
                header_blob = json.dumps({"content_type": content_type, "digest": digest, "link": link})
                return response.status, header_blob, body
        except urllib.error.HTTPError as exc:
            body = exc.read()
            content_type = media_type(exc.headers.get("Content-Type", "") if exc.headers else "")
            digest = exc.headers.get("Docker-Content-Digest", "") if exc.headers else ""
            link = exc.headers.get("Link", "") if exc.headers else ""
            header_blob = json.dumps({"content_type": content_type, "digest": digest, "link": link})
            return exc.code, header_blob, body
        except urllib.error.URLError as exc:
            raise GhcrError(f"request failed: {exc.reason}") from exc

    @staticmethod
    def _headers(header_blob: str) -> dict[str, str]:
        parsed = json.loads(header_blob)
        if not isinstance(parsed, dict):
            return {}
        return {str(key): str(value) for key, value in parsed.items()}

    def _registry_token(self, image: str) -> str:
        cached = self._registry_tokens.get(image)
        if cached:
            return cached
        scope = f"repository:{self.registry_owner}/{image}:pull,push"
        url = "https://ghcr.io/token?service=ghcr.io&scope=" + quote(scope, safe="")
        request = urllib.request.Request(url)
        basic = base64.b64encode(f"{self.actor}:{self.token}".encode()).decode("ascii")
        request.add_header("Authorization", f"Basic {basic}")
        status, _headers, body = self._open(request)
        if status != 200:
            raise GhcrError(
                f"registry token for {image} failed with HTTP {status}: {_snippet(body)}",
                status,
            )
        payload = json.loads(body.decode("utf-8"))
        token = payload.get("token") or payload.get("access_token")
        if not isinstance(token, str) or not token:
            raise GhcrError(f"registry token response for {image} had no token")
        self._registry_tokens[image] = token
        return token

    def get_manifest(self, image: str, reference: str) -> tuple[str, str, bytes]:
        """Return ``(digest, media type, raw bytes)`` for a tag or digest."""
        token = self._registry_token(image)
        url = f"https://ghcr.io/v2/{self.registry_owner}/{image}/manifests/{reference}"
        request = urllib.request.Request(url)
        request.add_header("Authorization", f"Bearer {token}")
        request.add_header("Accept", MANIFEST_ACCEPT)
        status, header_blob, body = self._open(request)
        headers = self._headers(header_blob)
        if status != 200:
            raise GhcrError(
                f"manifest {image}:{reference} failed with HTTP {status}: {_snippet(body)}",
                status,
            )
        digest = normalize_digest(headers.get("digest", ""))
        if not digest.startswith("sha256:"):
            raise GhcrError(f"manifest {image}:{reference} did not return Docker-Content-Digest")
        content_type = headers.get("content_type", "")
        if not content_type:
            raise GhcrError(f"manifest {image}:{reference} did not return Content-Type")
        return digest, content_type, body

    def get_manifest_json(self, image: str, digest: str) -> dict[str, Any]:
        _digest, _content_type, body = self.get_manifest(image, digest)
        payload = json.loads(body.decode("utf-8"))
        if not isinstance(payload, dict):
            raise GhcrError(f"manifest {image}@{digest} was not a JSON object")
        return payload

    def put_manifest(self, image: str, tag: str, raw: bytes, content_type: str) -> None:
        """Point ``tag`` at the exact bytes already stored. Same digest, no rewrite."""
        token = self._registry_token(image)
        url = f"https://ghcr.io/v2/{self.registry_owner}/{image}/manifests/{tag}"
        request = urllib.request.Request(url, data=raw, method="PUT")
        request.add_header("Authorization", f"Bearer {token}")
        request.add_header("Content-Type", content_type)
        status, _header_blob, body = self._open(request)
        if status not in (200, 201, 202):
            raise GhcrError(
                f"tagging {image}:{tag} failed with HTTP {status}: {_snippet(body)}",
                status,
            )

    def referrers(self, image: str, digest: str) -> list[str] | None:
        """Referrer digests, or None when this registry has no referrers API."""
        token = self._registry_token(image)
        url = f"https://ghcr.io/v2/{self.registry_owner}/{image}/referrers/{digest}"
        request = urllib.request.Request(url)
        request.add_header("Authorization", f"Bearer {token}")
        request.add_header("Accept", "application/vnd.oci.image.index.v1+json")
        status, _header_blob, body = self._open(request)
        if status == 404:
            return None
        if status != 200:
            raise GhcrError(
                f"referrers for {image}@{digest} failed with HTTP {status}: {_snippet(body)}",
                status,
            )
        payload = json.loads(body.decode("utf-8"))
        if not isinstance(payload, dict):
            return []
        found: list[str] = []
        entries = payload.get("manifests") or []
        if isinstance(entries, list):
            for item in entries:
                if isinstance(item, dict) and isinstance(item.get("digest"), str):
                    found.append(item["digest"])
        return found

    def list_versions(self, image: str) -> list[PackageVersion]:
        versions: list[PackageVersion] = []
        url: str | None = (
            f"https://api.github.com/users/{quote(self.api_owner)}/packages/container/"
            f"{quote(image)}/versions?per_page=100"
        )
        pages = 0
        while url:
            pages += 1
            if pages > 50:
                raise GhcrError(f"too many package-version pages for {image}")
            request = urllib.request.Request(url)
            request.add_header("Authorization", f"Bearer {self.token}")
            request.add_header("Accept", "application/vnd.github+json")
            request.add_header("X-GitHub-Api-Version", API_VERSION)
            status, header_blob, body = self._open(request)
            if status != 200:
                raise GhcrError(
                    f"listing versions of {image} failed with HTTP {status}: {_snippet(body)}",
                    status,
                )
            payload = json.loads(body.decode("utf-8"))
            if not isinstance(payload, list):
                raise GhcrError(f"version list for {image} was not a JSON array")
            for item in payload:
                if isinstance(item, dict):
                    versions.append(parse_version(item))
            url = next_page(self._headers(header_blob).get("link"))
        return versions

    def delete_version(self, image: str, version_id: int) -> None:
        url = (
            f"https://api.github.com/users/{quote(self.api_owner)}/packages/container/"
            f"{quote(image)}/versions/{version_id}"
        )
        request = urllib.request.Request(url, method="DELETE")
        request.add_header("Authorization", f"Bearer {self.token}")
        request.add_header("Accept", "application/vnd.github+json")
        request.add_header("X-GitHub-Api-Version", API_VERSION)
        status, _header_blob, body = self._open(request)
        if status in (200, 202, 204, 404):
            return
        hint = ""
        if status == 403:
            hint = (
                " Settings → Actions → General → Workflow permissions must be "
                "'Read and write permissions'. If it already is, open the package → "
                "Package settings → Manage Actions access and grant this repository Write."
            )
        raise GhcrError(
            f"deleting {image} version {version_id} failed with HTTP {status}: {_snippet(body)}.{hint}",
            status,
        )


def _snippet(body: bytes) -> str:
    text = body.decode("utf-8", errors="replace").strip().replace("\n", " ")
    return text[:300]


def _wait_for_versions(
    client: GhcrClient,
    image: str,
    sha: str,
    root_digest: str,
    attempts: int = 6,
    pause_s: float = 5,
) -> list[PackageVersion]:
    """The packages API lags the registry by a few seconds after a push or a retag."""
    last: list[PackageVersion] = []
    for attempt in range(1, attempts + 1):
        last = client.list_versions(image)
        visible = any(sha in version.tags or version.digest == root_digest for version in last)
        if visible:
            return last
        if attempt < attempts:
            print(f"{image}: kept digest not listed yet, retry {attempt}/{attempts - 1}")
            time.sleep(pause_s)
    return last


def retain_image(client: GhcrClient, image: str, sha: str, *, dry_run: bool) -> int:
    """Tag ``latest`` and delete other versions. Returns how many versions were deleted."""
    root_digest, content_type, raw = client.get_manifest(image, sha)
    print(f"{image}: sha {sha} is {root_digest} ({content_type})")

    def fetch_manifest(digest: str) -> dict[str, Any]:
        return client.get_manifest_json(image, digest)

    def fetch_referrers(digest: str) -> list[str] | None:
        return client.referrers(image, digest)

    keep, untagged_classified = walk_manifests(root_digest, fetch_manifest, fetch_referrers)
    print(
        f"{image}: keeping {len(keep)} manifest(s); "
        f"untagged cleanup {'on' if untagged_classified else 'off (referrers unknown)'}"
    )
    if root_digest not in keep:
        raise GhcrError(f"{image}: root digest disappeared from the keep set")

    if dry_run:
        print(f"{image}: dry-run, not moving the {LATEST_TAG} tag")
    else:
        client.put_manifest(image, LATEST_TAG, raw, content_type)
        latest_digest, _latest_type, _latest_raw = client.get_manifest(image, LATEST_TAG)
        if latest_digest != root_digest:
            raise GhcrError(
                f"{image}: {LATEST_TAG} resolved to {latest_digest}, expected {root_digest}. " "Nothing was deleted."
            )
        print(f"{image}: {LATEST_TAG} points at {root_digest}")

    versions = _wait_for_versions(client, image, sha, root_digest)
    if not absorb_referencing_versions(versions, keep, fetch_manifest):
        untagged_classified = False
        print(f"{image}: an untagged manifest was unreadable, so untagged versions are kept")
    try:
        doomed = versions_to_delete(
            versions,
            keep,
            {sha},
            delete_unknown_untagged=untagged_classified,
        )
    except ValueError as exc:
        raise GhcrError(f"{image}: {exc}") from exc
    for version in doomed:
        tag_text = ",".join(version.tags) if version.tags else "(untagged)"
        print(f"{image}: delete id={version.id} {version.digest} tags={tag_text}")
        if not dry_run:
            client.delete_version(image, version.id)
    print(f"{image}: deleted {len(doomed)} version(s), kept the {sha} build")
    return len(doomed)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--owner", required=True, help="GitHub user that owns the packages (repository_owner)")
    parser.add_argument("--sha", required=True, help="40-character commit sha to keep")
    parser.add_argument("--actor", default=os.environ.get("GITHUB_ACTOR", ""), help="registry basic-auth user")
    parser.add_argument(
        "--registry-owner",
        default="",
        help="lowercase GHCR namespace (default: owner lowercased)",
    )
    parser.add_argument("--image", action="append", dest="images", help="limit to one image (repeatable)")
    parser.add_argument("--dry-run", action="store_true", help="print the plan, do not tag or delete")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    sha = args.sha.lower()
    if re.fullmatch(r"[0-9a-f]{40}", sha) is None:
        print("sha must be the 40-character git commit sha", file=sys.stderr)
        return 1
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        print("GITHUB_TOKEN is required", file=sys.stderr)
        return 1
    if not args.actor:
        print("--actor or GITHUB_ACTOR is required (registry login user)", file=sys.stderr)
        return 1
    images = tuple(args.images) if args.images else IMAGES
    unknown = [image for image in images if image not in IMAGES]
    if unknown:
        print(f"unknown image(s): {', '.join(unknown)}", file=sys.stderr)
        return 1
    registry_owner = (args.registry_owner or args.owner).lower()
    client = GhcrClient(args.actor, token, args.owner, registry_owner)
    deleted = 0
    try:
        for image in images:
            deleted += retain_image(client, image, sha, dry_run=args.dry_run)
    except GhcrError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"retain done, deleted {deleted} version(s) across {len(images)} image(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
