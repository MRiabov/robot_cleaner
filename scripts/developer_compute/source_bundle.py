"""Deterministic, credential-safe bundles for dirty development worktrees."""

from __future__ import annotations

import gzip
import io
import os
import subprocess
import tarfile
from hashlib import sha256
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict, Field

from scripts.lightning_studio import is_likely_credential_path

_DENIED_FILE_NAMES = {
    "ovh.conf",
    "credentials",
    "credentials.json",
    "token",
    "token.txt",
}
_DENIED_DIRECTORY_NAMES = {"secrets", ".secrets", "credentials"}


class SourceBundleManifest(BaseModel):
    """Identity and contents of one development overlay."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: str = Field(
        default="source-bundle-v1", pattern=r"^source-bundle-v1$"
    )
    base_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    patch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    untracked_paths: tuple[str, ...]


class SourceBundle(BaseModel):
    """Local artifact returned after deterministic capture."""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)

    path: Path
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    manifest: SourceBundleManifest


def create_source_bundle(
    root: Path,
    destination: Path,
    *,
    maximum_bytes: int = 100 * 1024 * 1024,
) -> SourceBundle:
    """Capture tracked changes plus permitted untracked files without secrets."""
    repository = root.resolve(strict=True)
    base_revision = _git_text(repository, "rev-parse", "HEAD")
    patch = subprocess.run(
        ("git", "diff", "--binary", "--full-index", "HEAD", "--"),
        cwd=repository,
        check=True,
        capture_output=True,
    ).stdout
    changed_paths = tuple(
        os.fsdecode(value)
        for value in subprocess.run(
            ("git", "diff", "--name-only", "-z", "HEAD", "--"),
            cwd=repository,
            check=True,
            capture_output=True,
        ).stdout.split(b"\0")
        if value
    )
    for value in changed_paths:
        if _unsafe_path(Path(value)):
            raise ValueError(f"SOURCE_BUNDLE_CREDENTIAL_PATH:{value}")
    untracked = tuple(
        sorted(
            os.fsdecode(value)
            for value in subprocess.run(
                ("git", "ls-files", "--others", "--exclude-standard", "-z"),
                cwd=repository,
                check=True,
                capture_output=True,
            ).stdout.split(b"\0")
            if value
        )
    )
    for value in untracked:
        relative = Path(value)
        if _unsafe_path(relative):
            raise ValueError(f"SOURCE_BUNDLE_CREDENTIAL_PATH:{value}")
        source = repository / relative
        if source.is_symlink() or not source.is_file():
            raise ValueError(f"SOURCE_BUNDLE_UNTRACKED_FILE_INVALID:{value}")
    manifest = SourceBundleManifest(
        base_revision=base_revision,
        patch_sha256=sha256(patch).hexdigest(),
        untracked_paths=untracked,
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                _add_bytes(
                    archive,
                    "manifest.json",
                    (manifest.model_dump_json(indent=2) + "\n").encode("utf-8"),
                )
                _add_bytes(archive, "tracked.patch", patch)
                for value in untracked:
                    source = repository / value
                    _add_bytes(
                        archive,
                        f"untracked/{PurePosixPath(value).as_posix()}",
                        source.read_bytes(),
                        executable=bool(source.stat().st_mode & 0o111),
                    )
    size = destination.stat().st_size
    if size > maximum_bytes:
        destination.unlink()
        raise ValueError("SOURCE_BUNDLE_TOO_LARGE")
    digest = _file_sha256(destination)
    return SourceBundle(
        path=destination,
        sha256=digest,
        size_bytes=size,
        manifest=manifest,
    )


def extract_source_bundle(bundle: Path, destination: Path) -> SourceBundleManifest:
    """Extract a verified-format overlay without path traversal."""
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(bundle, mode="r:gz") as archive:
        for member in archive.getmembers():
            path = PurePosixPath(member.name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or member.issym()
                or member.islnk()
            ):
                raise ValueError("SOURCE_BUNDLE_ARCHIVE_PATH_INVALID")
        archive.extractall(destination, filter="data")
    manifest_path = destination / "manifest.json"
    manifest = SourceBundleManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    patch = (destination / "tracked.patch").read_bytes()
    if sha256(patch).hexdigest() != manifest.patch_sha256:
        raise ValueError("SOURCE_BUNDLE_PATCH_HASH_MISMATCH")
    extracted = (
        tuple(
            sorted(
                path.relative_to(destination / "untracked").as_posix()
                for path in (destination / "untracked").rglob("*")
                if path.is_file()
            )
        )
        if (destination / "untracked").exists()
        else ()
    )
    if extracted != manifest.untracked_paths:
        raise ValueError("SOURCE_BUNDLE_UNTRACKED_MANIFEST_MISMATCH")
    return manifest


def _unsafe_path(path: Path) -> bool:
    components = {part.casefold() for part in path.parts}
    return (
        path.name.casefold() in _DENIED_FILE_NAMES
        or bool(components & _DENIED_DIRECTORY_NAMES)
        or any(is_likely_credential_path(parent) for parent in (path, *path.parents))
    )


def _git_text(root: Path, *arguments: str) -> str:
    return subprocess.run(
        ("git", *arguments),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _add_bytes(
    archive: tarfile.TarFile,
    name: str,
    payload: bytes,
    *,
    executable: bool = False,
) -> None:
    info = tarfile.TarInfo(name)
    info.size = len(payload)
    info.mode = 0o700 if executable else 0o600
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    archive.addfile(info, io.BytesIO(payload))


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
