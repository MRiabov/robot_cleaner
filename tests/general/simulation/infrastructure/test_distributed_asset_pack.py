"""Prepared O8 packs must survive producer deletion and bypass repeat work."""

from __future__ import annotations

from pathlib import Path
from shutil import rmtree
from typing import Any, BinaryIO

from botocore.exceptions import ClientError

from robot_cleaner.simulation.infrastructure.assets.distributed_catalog import (
    create_o8_catalog,
    publish_o8_catalog,
)
from robot_cleaner.simulation.infrastructure.assets.store import AssetStoreConfiguration
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8AssetFamily,
    O8CatalogProfile,
    load_o8_asset_catalog,
    prepare_o8_local_fixture_catalog,
)


class FakeS3Client:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], tuple[bytes, dict[str, str], str]] = {}
        self.upload_count = 0
        self.download_count = 0

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, object]:
        try:
            document, metadata, content_type = self.objects[(Bucket, Key)]
        except KeyError:
            raise ClientError(
                {"Error": {"Code": "404", "Message": "not found"}},
                "HeadObject",
            ) from None
        return {
            "ContentLength": len(document),
            "Metadata": metadata,
            "ContentType": content_type,
        }

    def upload_fileobj(
        self,
        stream: BinaryIO,
        bucket: str,
        key: str,
        ExtraArgs: dict[str, Any],
    ) -> None:
        self.upload_count += 1
        self.objects[(bucket, key)] = (
            stream.read(),
            dict(ExtraArgs["Metadata"]),
            str(ExtraArgs["ContentType"]),
        )

    def download_file(self, bucket: str, key: str, destination: str) -> None:
        self.download_count += 1
        Path(destination).write_bytes(self.objects[(bucket, key)][0])


def test_second_o8_invocation_reuses_portable_pack_without_producer(
    tmp_path: Path,
) -> None:
    producer_root = tmp_path / "producer" / "catalog"
    prepare_o8_local_fixture_catalog(producer_root)
    client = FakeS3Client()
    store = AssetStoreConfiguration(bucket="robot-cleaner-development-assets")

    manifest = publish_o8_catalog(
        client=client,
        store=store,
        catalog_root=producer_root,
        logical_root="prepared-catalogs/o8/local-fixtures-v1",
        profile=O8CatalogProfile.CI_FIXTURE,
    )

    sedan_entry = next(
        item
        for item in manifest.objects
        if item.logical_path.endswith("sedan.catalog.json")
    )
    sedan_payload = client.objects[(store.bucket, sedan_entry.storage_key)][0]
    assert str(producer_root).encode() not in sedan_payload
    assert b'"runtime_glb":"prepared/sedan/' in sedan_payload.replace(b" ", b"")
    rmtree(producer_root.parent)

    cache_root = tmp_path / "persistent-cache"
    first_root = create_o8_catalog(
        client=client,
        manifest=manifest,
        output_root=cache_root,
        profile=O8CatalogProfile.CI_FIXTURE,
    )
    first_download_count = client.download_count
    first_catalog = load_o8_asset_catalog(
        first_root, profile=O8CatalogProfile.CI_FIXTURE
    )

    second_root = create_o8_catalog(
        client=client,
        manifest=manifest,
        output_root=cache_root,
        profile=O8CatalogProfile.CI_FIXTURE,
    )
    second_catalog = load_o8_asset_catalog(
        second_root, profile=O8CatalogProfile.CI_FIXTURE
    )

    assert set(first_catalog) == set(O8AssetFamily)
    assert second_catalog.keys() == first_catalog.keys()
    assert first_download_count == len(manifest.objects)
    assert client.download_count == first_download_count
    assert all(
        asset.prepared.runtime_glb.is_relative_to(first_root)
        for asset in second_catalog.values()
    )
