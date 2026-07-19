"""Deterministic full-source archives for credential-free Salad workers."""

from __future__ import annotations

import gzip
import io
import os
import subprocess
import tarfile
from hashlib import sha256
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, model_validator

from scripts.source_safety import is_likely_credential_path

_DENIED_NAMES = {
    "ovh.conf",
    "credentials",
    "credentials.json",
    "token",
    "token.txt",
}
_DENIED_DIRS = {
    ".cache",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".secrets",
    ".venv",
    "artifacts",
    "credentials",
    "node_modules",
    "secrets",
    "venv",
}
_DENIED_SUFFIXES = {".ckpt", ".onnx", ".pt", ".pth", ".safetensors"}


class SaladSourceFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    path: str = Field(pattern=r"^[^/][^\n]*$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    executable: bool = False


class SaladSourceManifest(BaseModel):
    """Exact source tree transported without repository credentials."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: str = Field(default="salad-source-v1", pattern=r"^salad-source-v1$")
    base_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    source_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    files: tuple[SaladSourceFile, ...]

    @model_validator(mode="after")
    def validate_files(self) -> SaladSourceManifest:
        paths = tuple(item.path for item in self.files)
        if not paths or paths != tuple(sorted(set(paths))):
            raise ValueError("SALAD_SOURCE_PATHS_INVALID")
        return self


class SaladSourceArchive(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)

    path: Path
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    manifest: SaladSourceManifest


def create_salad_source_archive(
    root: Path,
    destination: Path,
    *,
    maximum_bytes: int = 250 * 1024 * 1024,
) -> SaladSourceArchive:
    """Archive the current Git-visible tree with deterministic metadata."""
    repository = root.resolve(strict=True)
    base_revision = _git_text(repository, "rev-parse", "HEAD")
    paths = _git_paths(repository)
    files: list[SaladSourceFile] = []
    payloads: list[tuple[str, bytes, bool]] = []
    digest = sha256()
    for value, tracked in paths:
        relative = Path(value)
        if _unsafe_path(relative):
            if tracked:
                raise ValueError(f"SALAD_SOURCE_CREDENTIAL_PATH:{value}")
            continue
        source = repository / relative
        if not source.exists():
            continue
        if source.is_symlink() or not source.is_file():
            raise ValueError(f"SALAD_SOURCE_FILE_INVALID:{value}")
        payload = source.read_bytes()
        executable = bool(source.stat().st_mode & 0o111)
        file_digest = sha256(payload).hexdigest()
        normalized = PurePosixPath(value).as_posix()
        files.append(
            SaladSourceFile(
                path=normalized,
                sha256=file_digest,
                size_bytes=len(payload),
                executable=executable,
            )
        )
        payloads.append((normalized, payload, executable))
        digest.update(normalized.encode("utf-8"))
        digest.update(b"\0")
        digest.update(payload)
        digest.update(b"\0")
    manifest = SaladSourceManifest(
        base_revision=base_revision,
        source_digest=digest.hexdigest(),
        files=tuple(files),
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
                for name, payload, executable in payloads:
                    _add_bytes(
                        archive,
                        f"source/{name}",
                        payload,
                        executable=executable,
                    )
    size = destination.stat().st_size
    if size > maximum_bytes:
        destination.unlink()
        raise ValueError("SALAD_SOURCE_ARCHIVE_TOO_LARGE")
    return SaladSourceArchive(
        path=destination,
        sha256=_file_sha256(destination),
        size_bytes=size,
        manifest=manifest,
    )


def extract_salad_source_archive(
    archive_path: Path, destination: Path
) -> SaladSourceManifest:
    """Extract and content-verify a full-source archive without traversal."""
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, mode="r:gz") as archive:
        for member in archive.getmembers():
            path = PurePosixPath(member.name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or member.issym()
                or member.islnk()
            ):
                raise ValueError("SALAD_SOURCE_ARCHIVE_PATH_INVALID")
        archive.extractall(destination, filter="data")
    manifest = SaladSourceManifest.model_validate_json(
        (destination / "manifest.json").read_text(encoding="utf-8")
    )
    source_root = destination / "source"
    extracted = tuple(
        sorted(
            path.relative_to(source_root).as_posix()
            for path in source_root.rglob("*")
            if path.is_file()
        )
    )
    if extracted != tuple(item.path for item in manifest.files):
        raise ValueError("SALAD_SOURCE_MANIFEST_MISMATCH")
    digest = sha256()
    for item in manifest.files:
        path = source_root / item.path
        payload = path.read_bytes()
        if (
            len(payload) != item.size_bytes
            or sha256(payload).hexdigest() != item.sha256
        ):
            raise ValueError(f"SALAD_SOURCE_FILE_HASH_MISMATCH:{item.path}")
        digest.update(item.path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(payload)
        digest.update(b"\0")
    if digest.hexdigest() != manifest.source_digest:
        raise ValueError("SALAD_SOURCE_DIGEST_MISMATCH")
    return manifest


def _git_paths(root: Path) -> tuple[tuple[str, bool], ...]:
    tracked = _git_path_set(root, "--cached")
    untracked = _git_path_set(root, "--others", "--exclude-standard")
    return tuple(
        sorted(
            [(value, True) for value in tracked]
            + [(value, False) for value in untracked]
        )
    )


def _git_path_set(root: Path, *arguments: str) -> tuple[str, ...]:
    result = subprocess.run(
        ("git", "ls-files", *arguments, "-z"),
        cwd=root,
        check=True,
        capture_output=True,
    )
    return tuple(os.fsdecode(value) for value in result.stdout.split(b"\0") if value)


def _unsafe_path(path: Path) -> bool:
    parts = {part.casefold() for part in path.parts}
    name = path.name.casefold()
    return (
        name in _DENIED_NAMES
        or name == ".env"
        or name.startswith(".env.")
        or path.suffix.casefold() in _DENIED_SUFFIXES
        or bool(parts & _DENIED_DIRS)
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
