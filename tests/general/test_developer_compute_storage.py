from __future__ import annotations

import subprocess
from pathlib import Path
from typing import BinaryIO

import pytest
from botocore.exceptions import ClientError

from scripts.developer_compute.object_store import ImmutableObjectStore
from scripts.developer_compute.source_bundle import (
    create_source_bundle,
    extract_source_bundle,
)


class FakeS3:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, dict[str, object]]] = {}

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, object]:
        del Bucket
        if Key not in self.objects:
            raise ClientError(
                {"Error": {"Code": "404", "Message": "missing"}},
                "HeadObject",
            )
        payload, metadata = self.objects[Key]
        return {"ContentLength": len(payload), "Metadata": metadata}

    def upload_fileobj(
        self,
        stream: BinaryIO,
        bucket: str,
        key: str,
        ExtraArgs: dict[str, object],
    ) -> None:
        del bucket
        self.objects[key] = (
            stream.read(),
            dict(ExtraArgs["Metadata"]),
        )

    def download_file(self, bucket: str, key: str, destination: str) -> None:
        del bucket
        Path(destination).write_bytes(self.objects[key][0])


def _git(root: Path, *arguments: str) -> None:
    subprocess.run(("git", *arguments), cwd=root, check=True, capture_output=True)


def initialized_repository(tmp_path: Path) -> Path:
    root = tmp_path / "repository"
    root.mkdir()
    _git(root, "init", "--initial-branch=main")
    _git(root, "config", "user.email", "ci@example.invalid")
    _git(root, "config", "user.name", "CI")
    (root / "tracked.txt").write_text("before\n", encoding="utf-8")
    _git(root, "add", "tracked.txt")
    _git(root, "commit", "-m", "initial")
    return root


def test_source_bundle_is_deterministic_and_restores_patch_and_untracked_files(
    tmp_path: Path,
) -> None:
    root = initialized_repository(tmp_path)
    (root / "tracked.txt").write_text("after\n", encoding="utf-8")
    (root / "new.txt").write_text("new\n", encoding="utf-8")

    first = create_source_bundle(root, tmp_path / "first.tar.gz")
    second = create_source_bundle(root, tmp_path / "second.tar.gz")
    extracted = tmp_path / "extracted"
    manifest = extract_source_bundle(first.path, extracted)

    assert first.sha256 == second.sha256
    assert manifest.untracked_paths == ("new.txt",)
    assert (extracted / "untracked/new.txt").read_text(encoding="utf-8") == "new\n"
    assert b"after" in (extracted / "tracked.patch").read_bytes()


@pytest.mark.parametrize("name", [".env", "ovh.conf", "secrets/token.txt"])
def test_source_bundle_rejects_untracked_credentials(tmp_path: Path, name: str) -> None:
    root = initialized_repository(tmp_path)
    secret = root / name
    secret.parent.mkdir(parents=True, exist_ok=True)
    secret.write_text("never upload", encoding="utf-8")

    with pytest.raises(ValueError, match="SOURCE_BUNDLE_CREDENTIAL_PATH"):
        create_source_bundle(root, tmp_path / "bundle.tar.gz")


def test_source_bundle_rejects_modified_tracked_credential(tmp_path: Path) -> None:
    root = initialized_repository(tmp_path)
    credential = root / ".env"
    credential.write_text("placeholder\n", encoding="utf-8")
    _git(root, "add", ".env")
    _git(root, "commit", "-m", "tracked fixture")
    credential.write_text("changed\n", encoding="utf-8")

    with pytest.raises(ValueError, match="SOURCE_BUNDLE_CREDENTIAL_PATH"):
        create_source_bundle(root, tmp_path / "bundle.tar.gz")


def test_immutable_store_reuses_verified_object_and_rejects_corruption(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(b"cache payload")
    client = FakeS3()
    store = ImmutableObjectStore(client, "bucket")

    published = store.publish_file(
        source,
        namespace="compiled-code",
        media_type="application/octet-stream",
    )
    repeated = store.publish_file(
        source,
        namespace="compiled-code",
        media_type="application/octet-stream",
    )
    restored = store.fetch(published, tmp_path / "restored.bin")

    assert repeated == published
    assert len(client.objects) == 1
    assert restored.read_bytes() == b"cache payload"

    client.objects[published.object_key] = (b"corrupt", {"sha256": "0" * 64})
    with pytest.raises(ValueError, match="REMOTE_METADATA_MISMATCH"):
        store.publish_file(
            source,
            namespace="compiled-code",
            media_type="application/octet-stream",
        )
