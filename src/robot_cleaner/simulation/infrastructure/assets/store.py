"""Explicit, hash-verified distribution of prepared simulation assets through R2."""

from __future__ import annotations

import mimetypes
from dataclasses import dataclass
from hashlib import sha256
from os import getpid
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Iterable, Mapping, Protocol, cast, override
from uuid import uuid4

import boto3
import structlog
from botocore.exceptions import ClientError
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = structlog.get_logger(__name__)

_ALLOWED_LICENSES = frozenset({"CC0-1.0", "PROJECT-OWNED"})


class S3Client(Protocol):
    """Small vendor-neutral subset of the boto S3 client used here."""

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, object]: ...

    def upload_fileobj(
        self,
        stream: BinaryIO,
        bucket: str,
        key: str,
        ExtraArgs: dict[str, object],
    ) -> None: ...

    def download_file(self, bucket: str, key: str, destination: str) -> None: ...


class AssetStoreConfiguration(BaseModel):
    """Non-secret coordinates for one private development asset store."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: int = Field(default=1, ge=1, le=1)
    bucket: str = Field(pattern=r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")
    storage_key_prefix: str = Field(default="v1", pattern=r"^[a-z0-9][a-z0-9/_.-]*$")


class R2Credentials(BaseSettings):
    """Cloudflare S3 credentials loaded from the process settings or ignored dotenv files."""

    model_config = SettingsConfigDict(extra="ignore")

    endpoint_url: str = Field(validation_alias="CLOUDFLARE_S3_API_ENDPOINT")
    access_key_id: SecretStr = Field(validation_alias="CLOUDFLARE_R2_ACCESS_KEY_ID")
    secret_access_key: SecretStr = Field(
        validation_alias="CLOUDFLARE_SECRET_ACCESS_KEY"
    )


class AssetSourceFacts(BaseModel):
    """License and derivation facts shared by files from one prepared asset family."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    upstream_source: str = Field(pattern=r"^[a-z][a-z0-9_.-]*$")
    asset_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]*$")
    license_id: str
    source_uri: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    derivation_revision: str = Field(min_length=1)

    @override
    def model_post_init(self, __context: object) -> None:
        if self.license_id not in _ALLOWED_LICENSES:
            raise ValueError("ASSET_STORE_LICENSE_NOT_ALLOWED")


class AssetFile(BaseModel):
    """One never-overwritten file and its checkout location inside an asset pack."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    logical_path: str
    storage_key: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    media_type: str = Field(min_length=1)
    origin: AssetSourceFacts

    @override
    def model_post_init(self, __context: object) -> None:
        _validate_logical_path(self.logical_path)


class AssetPackManifest(BaseModel):
    """Git-trackable lock manifest for an explicitly fetched asset pack."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: int = Field(default=1, ge=1, le=1)
    store: AssetStoreConfiguration
    logical_root: str
    objects: tuple[AssetFile, ...]

    @override
    def model_post_init(self, __context: object) -> None:
        root = _validate_logical_path(self.logical_root)
        logical_paths = [item.logical_path for item in self.objects]
        if not logical_paths:
            raise ValueError("ASSET_STORE_MANIFEST_EMPTY")
        if logical_paths != sorted(logical_paths):
            raise ValueError("ASSET_STORE_MANIFEST_NOT_SORTED")
        if len(logical_paths) != len(set(logical_paths)):
            raise ValueError("ASSET_STORE_DUPLICATE_LOGICAL_PATH")
        root_parts = PurePosixPath(root).parts
        if any(
            PurePosixPath(path).parts[: len(root_parts)] != root_parts
            for path in logical_paths
        ):
            raise ValueError("ASSET_STORE_FILE_OUTSIDE_LOGICAL_ROOT")


@dataclass(frozen=True)
class AssetFileSource:
    """One local file plus its checkout path and where the file came from."""

    source_path: Path
    logical_path: str
    origin: AssetSourceFacts


def load_store_configuration(path: Path) -> AssetStoreConfiguration:
    """Load non-secret R2 coordinates from a tracked configuration file."""
    return AssetStoreConfiguration.model_validate_json(path.read_text(encoding="utf-8"))


def load_manifest(path: Path) -> AssetPackManifest:
    """Load and strictly validate one asset-pack lock manifest."""
    return AssetPackManifest.model_validate_json(path.read_text(encoding="utf-8"))


def publish_tree(
    *,
    client: S3Client,
    store: AssetStoreConfiguration,
    source_root: Path,
    logical_prefix: str,
    source_facts: AssetSourceFacts,
) -> AssetPackManifest:
    """Publish regular files beneath a root and return their never-overwritten lock manifest."""
    root = source_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("ASSET_STORE_SOURCE_ROOT_NOT_DIRECTORY")
    prefix = _validate_logical_path(logical_prefix)
    files = sorted(path for path in root.rglob("*") if path.is_file())
    if not files:
        raise ValueError("ASSET_STORE_SOURCE_ROOT_EMPTY")

    return publish_files(
        client=client,
        store=store,
        logical_root=prefix,
        files=(
            AssetFileSource(
                source_path=path,
                logical_path=f"{prefix}/{path.relative_to(root).as_posix()}",
                origin=source_facts,
            )
            for path in files
        ),
    )


def publish_files(
    *,
    client: S3Client,
    store: AssetStoreConfiguration,
    logical_root: str,
    files: Iterable[AssetFileSource],
) -> AssetPackManifest:
    """Publish a file closure of mixed sources beneath one logical pack root."""
    root = _validate_logical_path(logical_root)
    selected = tuple(sorted(files, key=lambda item: item.logical_path))
    if not selected:
        raise ValueError("ASSET_STORE_SOURCE_ROOT_EMPTY")
    logical_paths = tuple(
        _validate_logical_path(item.logical_path) for item in selected
    )
    if len(logical_paths) != len(set(logical_paths)):
        raise ValueError("ASSET_STORE_DUPLICATE_LOGICAL_PATH")
    root_parts = PurePosixPath(root).parts
    if any(
        PurePosixPath(path).parts[: len(root_parts)] != root_parts
        for path in logical_paths
    ):
        raise ValueError("ASSET_STORE_FILE_OUTSIDE_LOGICAL_ROOT")
    objects = tuple(
        _publish_file(
            client=client,
            store=store,
            source=item.source_path,
            logical_path=logical_path,
            source_facts=item.origin,
        )
        for item, logical_path in zip(selected, logical_paths, strict=True)
    )
    return AssetPackManifest(store=store, logical_root=root, objects=objects)


def verify_remote_manifest(*, client: S3Client, manifest: AssetPackManifest) -> None:
    """Verify every locked file exists with the expected never-overwritten metadata."""

    for item in manifest.objects:
        response = client.head_object(
            Bucket=manifest.store.bucket,
            Key=item.storage_key,
        )
        _verify_head(response, item.sha256, item.size_bytes, item.storage_key)
    logger.info(
        "asset_store.remote_manifest_verified",
        bucket=manifest.store.bucket,
        file_count=len(manifest.objects),
    )


def fetch_manifest(
    *, client: S3Client, manifest: AssetPackManifest, output_root: Path
) -> tuple[Path, ...]:
    """Fetch a locked pack explicitly, atomically, and with local SHA-256 verification."""
    root = output_root.resolve()
    fetched: list[Path] = []
    for item in manifest.objects:
        target = root.joinpath(*PurePosixPath(item.logical_path).parts)
        if target.is_file() and target.stat().st_size == item.size_bytes:
            if _sha256(target) == item.sha256:
                fetched.append(target)
                continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(f".{target.name}.part-{getpid()}-{uuid4().hex}")
        try:
            client.download_file(manifest.store.bucket, item.storage_key, str(partial))
            if (
                partial.stat().st_size != item.size_bytes
                or _sha256(partial) != item.sha256
            ):
                raise ValueError(
                    f"ASSET_STORE_DOWNLOADED_HASH_MISMATCH:{item.logical_path}"
                )
            partial.replace(target)
        finally:
            if partial.exists():
                partial.unlink()
        logger.info(
            "asset_store.file_fetched",
            logical_path=item.logical_path,
            sha256=item.sha256,
            size_bytes=item.size_bytes,
        )
        fetched.append(target)
    return tuple(fetched)


def created_pack_root(*, output_root: Path, manifest: AssetPackManifest) -> Path:
    """Return the local directory represented by one fetched manifest."""
    return output_root.resolve().joinpath(*PurePosixPath(manifest.logical_root).parts)


def make_r2_client(credentials: R2Credentials) -> S3Client:
    """Create a path-style S3 client without exposing credentials in argv or logs."""
    return cast(
        S3Client,
        boto3.client(
            "s3",
            endpoint_url=credentials.endpoint_url,
            region_name="auto",
            aws_access_key_id=credentials.access_key_id.get_secret_value(),
            aws_secret_access_key=credentials.secret_access_key.get_secret_value(),
        ),
    )


def _publish_content_addressed_file(
    *,
    client: S3Client,
    bucket: str,
    storage_key: str,
    path: Path,
    digest: str,
    size_bytes: int,
    media_type: str,
) -> None:
    try:
        response = client.head_object(Bucket=bucket, Key=storage_key)
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "")
        if code not in {"404", "NoSuchKey", "NotFound"}:
            raise
    else:
        _verify_head(response, digest, size_bytes, storage_key)
        logger.info(
            "asset_store.file_reused",
            bucket=bucket,
            storage_key=storage_key,
            sha256=digest,
            size_bytes=size_bytes,
        )
        return
    with path.open("rb") as stream:
        client.upload_fileobj(
            stream,
            bucket,
            storage_key,
            ExtraArgs={
                "ContentType": media_type,
                "Metadata": {"sha256": digest},
            },
        )
    response = client.head_object(Bucket=bucket, Key=storage_key)
    _verify_head(response, digest, size_bytes, storage_key)
    logger.info(
        "asset_store.file_published",
        bucket=bucket,
        storage_key=storage_key,
        sha256=digest,
        size_bytes=size_bytes,
    )


def _publish_file(
    *,
    client: S3Client,
    store: AssetStoreConfiguration,
    source: Path,
    logical_path: str,
    source_facts: AssetSourceFacts,
) -> AssetFile:
    if source.is_symlink():
        raise ValueError(f"ASSET_STORE_SYMLINK_FORBIDDEN:{source}")
    if not source.is_file():
        raise ValueError(f"ASSET_STORE_SOURCE_FILE_MISSING:{source}")
    digest = _sha256(source)
    storage_key = f"{store.storage_key_prefix}/sha256/{digest[:2]}/{digest}"
    size_bytes = source.stat().st_size
    media_type = mimetypes.guess_type(source.name)[0] or "application/octet-stream"
    _publish_content_addressed_file(
        client=client,
        bucket=store.bucket,
        storage_key=storage_key,
        path=source,
        digest=digest,
        size_bytes=size_bytes,
        media_type=media_type,
    )
    return AssetFile(
        logical_path=logical_path,
        storage_key=storage_key,
        sha256=digest,
        size_bytes=size_bytes,
        media_type=media_type,
        origin=source_facts,
    )


def _verify_head(
    response: Mapping[str, object], digest: str, size_bytes: int, storage_key: str
) -> None:
    metadata = cast(Mapping[str, object], response.get("Metadata", {}))
    if response.get("ContentLength") != size_bytes or metadata.get("sha256") != digest:
        raise ValueError(f"ASSET_STORE_REMOTE_METADATA_MISMATCH:{storage_key}")


def _validate_logical_path(value: str) -> str:
    path = PurePosixPath(value)
    if (
        not value
        or path.is_absolute()
        or value.endswith("/")
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise ValueError("ASSET_STORE_LOGICAL_PATH_INVALID")
    return path.as_posix()


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
