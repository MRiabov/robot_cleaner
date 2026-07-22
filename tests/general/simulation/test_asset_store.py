from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import BinaryIO

import pytest
from botocore.exceptions import ClientError
from pydantic import ValidationError

from robot_cleaner.simulation.assets.store import (
    AssetPackManifest,
    AssetProvenance,
    AssetStoreConfig,
    fetch_manifest,
    publish_tree,
    verify_materialized_manifest,
    verify_remote_manifest,
)
from scripts.assets.asset_store import primary_checkout, repository_root


class FakeS3Client:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], tuple[bytes, dict[str, str], str]] = {}
        self.upload_count = 0
        self.download_count = 0

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, object]:
        try:
            payload, metadata, content_type = self.objects[(Bucket, Key)]
        except KeyError:
            raise ClientError(
                {"Error": {"Code": "404", "Message": "not found"}},
                "HeadObject",
            ) from None
        return {
            "ContentLength": len(payload),
            "Metadata": metadata,
            "ContentType": content_type,
        }

    def upload_fileobj(
        self,
        stream: BinaryIO,
        bucket: str,
        key: str,
        ExtraArgs: dict[str, object],
    ) -> None:
        self.upload_count += 1
        self.objects[(bucket, key)] = (
            stream.read(),
            dict(ExtraArgs["Metadata"]),
            str(ExtraArgs["ContentType"]),
        )

    def download_file(self, bucket: str, key: str, destination: str) -> None:
        self.download_count += 1
        payload, _, _ = self.objects[(bucket, key)]
        Path(destination).write_bytes(payload)


def _store() -> AssetStoreConfig:
    return AssetStoreConfig(bucket="robot-cleaner-development-assets")


def _provenance() -> AssetProvenance:
    return AssetProvenance(
        provider="poly_haven",
        asset_id="tree_small_02",
        license_id="CC0-1.0",
        source_uri="https://polyhaven.com/a/tree_small_02",
        source_revision="source-sha256",
        derivation_revision="m8-runtime-asset-preparation-v3",
    )


def test_publish_tree_creates_sorted_content_addressed_lock(tmp_path: Path) -> None:
    source = tmp_path / "prepared"
    source.mkdir()
    (source / "runtime.glb").write_bytes(b"glb")
    (source / "textures").mkdir()
    (source / "textures" / "diffuse.png").write_bytes(b"png")
    client = FakeS3Client()

    manifest = publish_tree(
        client=client,
        store=_store(),
        source_root=source,
        logical_prefix="models/tree-small-02/lod0",
        provenance=_provenance(),
    )

    assert [item.logical_path for item in manifest.objects] == [
        "models/tree-small-02/lod0/runtime.glb",
        "models/tree-small-02/lod0/textures/diffuse.png",
    ]
    assert client.upload_count == 2
    for item in manifest.objects:
        assert item.object_key == f"v1/sha256/{item.sha256[:2]}/{item.sha256}"
        assert client.head_object(Bucket=manifest.store.bucket, Key=item.object_key)[
            "Metadata"
        ] == {"sha256": item.sha256}


def test_publish_reuses_matching_content_addressed_objects(tmp_path: Path) -> None:
    source = tmp_path / "prepared"
    source.mkdir()
    (source / "runtime.glb").write_bytes(b"same bytes")
    client = FakeS3Client()
    arguments = {
        "client": client,
        "store": _store(),
        "source_root": source,
        "logical_prefix": "models/tree/lod0",
        "provenance": _provenance(),
    }

    first = publish_tree(**arguments)
    second = publish_tree(**arguments)

    assert first == second
    assert client.upload_count == 1


def test_remote_verification_rejects_metadata_mismatch(tmp_path: Path) -> None:
    source = tmp_path / "prepared"
    source.mkdir()
    (source / "runtime.glb").write_bytes(b"mesh")
    client = FakeS3Client()
    manifest = publish_tree(
        client=client,
        store=_store(),
        source_root=source,
        logical_prefix="models/tree/lod0",
        provenance=_provenance(),
    )
    item = manifest.objects[0]
    payload, _, media_type = client.objects[(manifest.store.bucket, item.object_key)]
    client.objects[(manifest.store.bucket, item.object_key)] = (
        payload,
        {"sha256": "0" * 64},
        media_type,
    )

    with pytest.raises(ValueError, match="REMOTE_METADATA_MISMATCH"):
        verify_remote_manifest(client=client, manifest=manifest)


def test_fetch_is_explicit_hash_verified_and_cache_reusing(tmp_path: Path) -> None:
    source = tmp_path / "prepared"
    source.mkdir()
    (source / "runtime.glb").write_bytes(b"prepared mesh")
    client = FakeS3Client()
    manifest = publish_tree(
        client=client,
        store=_store(),
        source_root=source,
        logical_prefix="models/tree/lod0",
        provenance=_provenance(),
    )
    output = tmp_path / "checkout"

    fetched = fetch_manifest(client=client, manifest=manifest, output_root=output)
    first_download_count = client.download_count
    fetched_again = fetch_manifest(client=client, manifest=manifest, output_root=output)

    assert fetched == fetched_again
    assert fetched[0].read_bytes() == b"prepared mesh"
    assert first_download_count == 1
    assert client.download_count == first_download_count


def test_fetch_rejects_corrupt_download_without_installing_it(tmp_path: Path) -> None:
    source = tmp_path / "prepared"
    source.mkdir()
    (source / "runtime.glb").write_bytes(b"prepared mesh")
    client = FakeS3Client()
    manifest = publish_tree(
        client=client,
        store=_store(),
        source_root=source,
        logical_prefix="models/tree/lod0",
        provenance=_provenance(),
    )
    item = manifest.objects[0]
    client.objects[(manifest.store.bucket, item.object_key)] = (
        b"corrupt mesh",
        {"sha256": item.sha256},
        item.media_type,
    )
    output = tmp_path / "checkout"

    with pytest.raises(ValueError, match="DOWNLOADED_HASH_MISMATCH"):
        fetch_manifest(client=client, manifest=manifest, output_root=output)

    assert not (output / item.logical_path).exists()


def test_materialized_manifest_verification_requires_exact_locked_bytes(
    tmp_path: Path,
) -> None:
    source = tmp_path / "prepared"
    source.mkdir()
    payload = b"prepared mesh"
    (source / "runtime.glb").write_bytes(payload)
    client = FakeS3Client()
    manifest = publish_tree(
        client=client,
        store=_store(),
        source_root=source,
        logical_prefix="models/tree/lod0",
        provenance=_provenance(),
    )
    output = tmp_path / "checkout"
    target = output / manifest.objects[0].logical_path
    target.parent.mkdir(parents=True)
    target.write_bytes(payload)

    assert verify_materialized_manifest(manifest=manifest, output_root=output) == (
        target,
    )

    target.write_bytes(b"corrupt mesh")
    with pytest.raises(ValueError, match="MATERIALIZED_OBJECT_MISMATCH"):
        verify_materialized_manifest(manifest=manifest, output_root=output)

    target.unlink()
    with pytest.raises(ValueError, match="MATERIALIZED_OBJECT_MISSING"):
        verify_materialized_manifest(manifest=manifest, output_root=output)


def test_manifest_rejects_escaping_paths_and_non_cc0_marketplace_assets() -> None:
    with pytest.raises(ValidationError, match="LICENSE_NOT_ALLOWED"):
        AssetProvenance(
            provider="blenderkit",
            asset_id="car",
            license_id="ROYALTY-FREE",
            source_uri="https://example.test/car",
            source_revision="source-v1",
            derivation_revision="derived-v1",
        )

    payload = {
        "store": _store().model_dump(),
        "logical_root": "models/tree/lod0",
        "objects": (
            {
                "logical_path": "../escape.glb",
                "object_key": "v1/sha256/00/" + "0" * 64,
                "sha256": sha256(b"").hexdigest(),
                "size_bytes": 0,
                "media_type": "model/gltf-binary",
                "provenance": _provenance().model_dump(),
            },
        ),
    }
    with pytest.raises(ValidationError, match="LOGICAL_PATH_INVALID"):
        AssetPackManifest.model_validate(payload)


def test_manifest_requires_nonempty_objects_under_its_logical_root() -> None:
    with pytest.raises(ValidationError, match="MANIFEST_EMPTY"):
        AssetPackManifest(
            store=_store(),
            logical_root="models/tree/lod0",
            objects=(),
        )

    payload = {
        "store": _store().model_dump(),
        "logical_root": "models/tree/lod0",
        "objects": (
            {
                "logical_path": "models/other/runtime.glb",
                "object_key": "v1/sha256/00/" + "0" * 64,
                "sha256": sha256(b"").hexdigest(),
                "size_bytes": 0,
                "media_type": "model/gltf-binary",
                "provenance": _provenance().model_dump(),
            },
        ),
    }
    with pytest.raises(ValidationError, match="OBJECT_OUTSIDE_LOGICAL_ROOT"):
        AssetPackManifest.model_validate(payload)


def test_root_discovery_supports_lightning_sync_trees_without_git(
    tmp_path: Path,
) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    (tmp_path / "Justfile").write_text("default:\n", encoding="utf-8")
    nested = tmp_path / "src" / "package"
    nested.mkdir(parents=True)

    assert repository_root(nested) == tmp_path
    assert primary_checkout(tmp_path) == tmp_path
