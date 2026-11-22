"""GHCR retention: keep the current manifest list and its attestations, delete the rest."""

from __future__ import annotations

from typing import Any

import pytest

from scripts.ghcr_retain import (
    IMAGES,
    PackageVersion,
    absorb_referencing_versions,
    child_digests,
    next_page,
    normalize_digest,
    parse_version,
    versions_to_delete,
    walk_manifests,
)

pytestmark = pytest.mark.unit

INDEX = "sha256:index"
AMD64 = "sha256:amd64"
ARM64 = "sha256:arm64"
ATTEST = "sha256:attest"
REFERRER = "sha256:referrer"


def _index_manifests() -> dict[str, dict[str, Any]]:
    return {
        INDEX: {
            "mediaType": "application/vnd.oci.image.index.v1+json",
            "manifests": [
                {"digest": AMD64, "platform": {"architecture": "amd64", "os": "linux"}},
                {"digest": ARM64, "platform": {"architecture": "arm64", "os": "linux"}},
                {
                    "digest": ATTEST,
                    "platform": {"architecture": "unknown", "os": "unknown"},
                    "annotations": {
                        "vnd.docker.reference.digest": AMD64,
                        "vnd.docker.reference.type": "attestation-manifest",
                    },
                },
            ],
        },
        AMD64: {"mediaType": "application/vnd.oci.image.manifest.v1+json", "layers": []},
        ARM64: {"mediaType": "application/vnd.oci.image.manifest.v1+json", "layers": []},
        ATTEST: {"mediaType": "application/vnd.oci.image.manifest.v1+json", "layers": []},
        REFERRER: {"mediaType": "application/vnd.oci.image.manifest.v1+json", "layers": []},
    }


def test_normalize_digest_accepts_prefixed_and_bare_hex():
    assert normalize_digest("SHA256:Ab") == "sha256:ab"
    assert normalize_digest("a" * 64) == "sha256:" + ("a" * 64)
    assert normalize_digest("latest") == "latest"


def test_child_digests_include_attestation_subject():
    found = child_digests(_index_manifests()[INDEX])
    assert found == {AMD64, ARM64, ATTEST}


def test_walk_keeps_multi_arch_children_attestations_and_referrers():
    manifests = _index_manifests()

    def referrers(digest: str) -> list[str] | None:
        if digest == INDEX:
            return [REFERRER]
        return []

    keep, delete_untagged = walk_manifests(INDEX, manifests.__getitem__, referrers)
    assert keep == set(manifests)
    assert delete_untagged is True


def test_index_classifies_untagged_even_without_referrers_api():
    manifests = _index_manifests()
    keep, delete_untagged = walk_manifests(INDEX, manifests.__getitem__, lambda _digest: None)
    assert {INDEX, AMD64, ARM64, ATTEST} <= keep
    assert REFERRER not in keep
    assert delete_untagged is True


def test_single_manifest_without_referrers_does_not_classify_untagged():
    image = "sha256:image"
    manifests = {image: {"mediaType": "application/vnd.oci.image.manifest.v1+json", "layers": []}}
    keep, delete_untagged = walk_manifests(image, manifests.__getitem__, lambda _digest: None)
    assert keep == {image}
    assert delete_untagged is False


def test_versions_to_delete_spares_kept_build_and_drops_older_ones():
    versions = [
        PackageVersion(1, "sha256:old", ("oldsha",)),
        PackageVersion(2, INDEX, ("a" * 40,)),
        PackageVersion(3, ATTEST, ()),
        PackageVersion(4, "sha256:old-untagged", ()),
    ]
    doomed = versions_to_delete(
        versions,
        {INDEX, AMD64, ARM64, ATTEST},
        {"a" * 40},
        delete_unknown_untagged=True,
    )
    assert [version.id for version in doomed] == [1, 4]


def test_versions_to_delete_keeps_unknown_untagged_when_unclassified():
    versions = [
        PackageVersion(2, INDEX, ("a" * 40,)),
        PackageVersion(9, "sha256:maybe-attestation", ()),
    ]
    doomed = versions_to_delete(versions, {INDEX}, {"a" * 40}, delete_unknown_untagged=False)
    assert doomed == []


def test_versions_to_delete_keeps_sha_tag_even_if_digest_text_differs():
    versions = [PackageVersion(7, "not-a-digest", ("a" * 40,))]
    doomed = versions_to_delete(versions, {INDEX}, {"a" * 40}, delete_unknown_untagged=True)
    assert doomed == []


def test_versions_to_delete_refuses_when_kept_build_is_missing():
    versions = [PackageVersion(1, "sha256:old", ("old",))]
    with pytest.raises(ValueError, match="not in the version list"):
        versions_to_delete(versions, {INDEX}, {"a" * 40}, delete_unknown_untagged=True)


def test_versions_to_delete_refuses_empty_keep_set():
    with pytest.raises(ValueError, match="no digest"):
        versions_to_delete([], set(), set(), delete_unknown_untagged=True)


def test_absorb_referencing_versions_keeps_loose_attestation():
    loose = PackageVersion(5, "sha256:loose", ())
    keep = {AMD64}
    manifest = {"manifests": [{"digest": AMD64, "annotations": {"vnd.docker.reference.type": "attestation-manifest"}}]}
    assert absorb_referencing_versions([loose], keep, lambda _digest: manifest) is True
    assert "sha256:loose" in keep


def test_absorb_referencing_versions_reports_unreadable_manifests():
    loose = PackageVersion(5, "sha256:loose", ())
    keep = {AMD64}

    def fetch(_digest: str) -> dict[str, Any]:
        raise RuntimeError("denied")

    assert absorb_referencing_versions([loose], keep, fetch) is False
    assert "sha256:loose" not in keep


def test_parse_version_and_next_page():
    version = parse_version(
        {
            "id": 12,
            "name": "sha256:" + "ab" * 32,
            "metadata": {"container": {"tags": ["latest"]}},
        }
    )
    assert version.id == 12
    assert version.digest.startswith("sha256:")
    assert version.tags == ("latest",)
    untagged = parse_version({"id": 13, "name": "sha256:" + "cd" * 32, "metadata": {}})
    assert untagged.tags == ()
    header = '<https://api.github.com/next>; rel="next", <https://api.github.com/last>; rel="last"'
    assert next_page(header) == "https://api.github.com/next"
    assert next_page(None) is None
    assert next_page('rel="prev"') is None


def test_image_names_are_the_compose_images():
    assert IMAGES == ("px4_sitl", "micro_xrce_agent", "ros_apps", "qgc")
