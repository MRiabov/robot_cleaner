"""Immutable R2 storage for source bundles, caches, and CI artifacts."""

from __future__ import annotations

import json
import os
from hashlib import sha256
from pathlib import Path
from typing import BinaryIO, Mapping, Protocol, cast
from uuid import uuid4

from botocore.exceptions import ClientError
from pydantic import BaseModel, ConfigDict, Field


class S3Client(Protocol):
    def head_object(self, *, Bucket: str, Key: str) -> dict[str, object]: ...

    def upload_fileobj(
        self,
        stream: BinaryIO,
        bucket: str,
        key: str,
        ExtraArgs: dict[str, object],
    ) -> None: ...

    def download_file(self, bucket: str, key: str, destination: str) -> None: ...


class StoredObject(BaseModel):
    """Verified identity of one immutable object."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    object_key: str = Field(pattern=r"^[a-z0-9/_.-]+$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    media_type: str = Field(min_length=1)


class ImmutableObjectStore:
    """Content-addressed store that never overwrites mismatched bytes."""

    def __init__(
        self, client: S3Client, bucket: str, prefix: str = "developer-compute/v1"
    ) -> None:
        self.client = client
        self.bucket = bucket
        self.prefix = prefix.strip("/")

    def publish_file(
        self, path: Path, *, namespace: str, media_type: str
    ) -> StoredObject:
        """Publish or verify one immutable local file."""
        if path.is_symlink() or not path.is_file():
            raise ValueError("DEVELOPER_STORE_SOURCE_INVALID")
        digest = _sha256(path)
        size = path.stat().st_size
        key = f"{self.prefix}/{namespace}/sha256/{digest[:2]}/{digest}"
        try:
            response = self.client.head_object(Bucket=self.bucket, Key=key)
        except ClientError as error:
            code = str(error.response.get("Error", {}).get("Code", ""))
            if code not in {"404", "NoSuchKey", "NotFound"}:
                raise
            with path.open("rb") as stream:
                self.client.upload_fileobj(
                    stream,
                    self.bucket,
                    key,
                    ExtraArgs={
                        "ContentType": media_type,
                        "Metadata": {"sha256": digest},
                    },
                )
            response = self.client.head_object(Bucket=self.bucket, Key=key)
        _verify(response, digest, size, key)
        return StoredObject(
            object_key=key,
            sha256=digest,
            size_bytes=size,
            media_type=media_type,
        )

    def fetch(self, item: StoredObject, destination: Path) -> Path:
        """Download atomically and reject corrupt remote content."""
        if destination.exists() and destination.is_file():
            if (
                destination.stat().st_size == item.size_bytes
                and _sha256(destination) == item.sha256
            ):
                return destination
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(f".{destination.name}.{uuid4().hex}.part")
        try:
            self.client.download_file(self.bucket, item.object_key, str(temporary))
            if (
                temporary.stat().st_size != item.size_bytes
                or _sha256(temporary) != item.sha256
            ):
                raise ValueError("DEVELOPER_STORE_DOWNLOADED_HASH_MISMATCH")
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination

    def describe(
        self, *, object_key: str, expected_sha256: str, media_type: str
    ) -> StoredObject:
        """Resolve size from R2 while verifying immutable digest metadata."""
        response = self.client.head_object(Bucket=self.bucket, Key=object_key)
        size = response.get("ContentLength")
        if not isinstance(size, int) or size < 0:
            raise ValueError("DEVELOPER_STORE_REMOTE_SIZE_INVALID")
        _verify(response, expected_sha256, size, object_key)
        return StoredObject(
            object_key=object_key,
            sha256=expected_sha256,
            size_bytes=size,
            media_type=media_type,
        )


def _verify(
    response: Mapping[str, object], digest: str, size: int, object_key: str
) -> None:
    metadata = cast(Mapping[str, object], response.get("Metadata", {}))
    if response.get("ContentLength") != size or metadata.get("sha256") != digest:
        raise ValueError(f"DEVELOPER_STORE_REMOTE_METADATA_MISMATCH:{object_key}")


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def r2_bucket(root: Path) -> str:
    """Resolve the shared development bucket without duplicating config parsing."""
    override = os.environ.get("DEVELOPER_COMPUTE_R2_BUCKET")
    if override:
        return override
    config = json.loads(
        (root / "config/assets/r2-development-v1.json").read_text(encoding="utf-8")
    )
    return str(config["bucket"])
