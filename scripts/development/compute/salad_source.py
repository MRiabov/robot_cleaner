"""Small deterministic overlays for Git-fetched Salad worker sources."""

from __future__ import annotations

import gzip
import io
import os
import subprocess
import tarfile
import tempfile
from hashlib import sha256
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, model_validator

from scripts.development.source_safety import is_likely_credential_path

_DENIED_NAMES = {"ovh.conf", "credentials", "credentials.json", "token", "token.txt"}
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


class SaladOverlayFile(BaseModel):
    """One safe untracked file included in a development overlay."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    path: str = Field(pattern=r"^[^/][^\n]*$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    executable: bool = False


class SaladOverlayManifest(BaseModel):
    """Tracked binary patch plus safe untracked files over one remote commit."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: str = Field(
        default="salad-overlay-v1", pattern=r"^salad-overlay-v1$"
    )
    base_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    source_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    patch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    patch_size_bytes: int = Field(ge=0)
    files: tuple[SaladOverlayFile, ...]

    @model_validator(mode="after")
    def validate_files(self) -> SaladOverlayManifest:
        paths = tuple(item.path for item in self.files)
        if paths != tuple(sorted(set(paths))):
            raise ValueError("SALAD_OVERLAY_PATHS_INVALID")
        if self.patch_size_bytes == 0 and not self.files:
            raise ValueError("SALAD_OVERLAY_EMPTY")
        return self


class SaladSourceOverlay(BaseModel):
    """Digest-addressed overlay archive ready for short-lived R2 transport."""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)

    path: Path
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    manifest: SaladOverlayManifest


def create_salad_source_overlay(
    root: Path,
    base_revision: str,
    destination: Path,
    *,
    maximum_bytes: int = 64 * 1024 * 1024,
) -> SaladSourceOverlay:
    """Create only the changes needed on top of a fetchable Git commit."""
    repository = root.resolve(strict=True)
    _require_commit(repository, base_revision)
    _reject_forbidden_tracked_paths(repository)
    patch = subprocess.run(
        (
            "git",
            "diff",
            "--binary",
            "--full-index",
            "--no-ext-diff",
            base_revision,
            "--",
        ),
        cwd=repository,
        check=True,
        capture_output=True,
    ).stdout
    files: list[SaladOverlayFile] = []
    sources: list[tuple[str, Path, bool]] = []
    for value in _git_path_set(repository, "--others", "--exclude-standard"):
        relative = Path(value)
        if _unsafe_path(relative):
            continue
        source = repository / relative
        if source.is_symlink() or not source.is_file():
            raise ValueError(f"SALAD_OVERLAY_FILE_INVALID:{value}")
        executable = bool(source.stat().st_mode & 0o111)
        normalized = PurePosixPath(value).as_posix()
        files.append(
            SaladOverlayFile(
                path=normalized,
                sha256=_file_sha256(source),
                size_bytes=source.stat().st_size,
                executable=executable,
            )
        )
        sources.append((normalized, source, executable))
    manifest = SaladOverlayManifest(
        base_revision=base_revision,
        source_digest=source_tree_digest(repository, base_revision),
        patch_sha256=sha256(patch).hexdigest(),
        patch_size_bytes=len(patch),
        files=tuple(files),
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                _add_bytes(
                    archive,
                    "manifest.json",
                    (manifest.model_dump_json(indent=2) + "\n").encode(),
                )
                _add_bytes(archive, "changes.patch", patch)
                for name, source, executable in sources:
                    _add_file(
                        archive,
                        f"untracked/{name}",
                        source,
                        executable=executable,
                    )
    size = destination.stat().st_size
    if size > maximum_bytes:
        destination.unlink()
        raise ValueError("SALAD_OVERLAY_TOO_LARGE")
    return SaladSourceOverlay(
        path=destination,
        sha256=_file_sha256(destination),
        size_bytes=size,
        manifest=manifest,
    )


def apply_salad_source_overlay(
    archive_path: Path, checkout: Path
) -> SaladOverlayManifest:
    """Validate and apply an overlay to an exact detached Git worktree."""
    with tempfile.TemporaryDirectory(
        prefix="salad-overlay-", dir=checkout.parent
    ) as directory:
        extracted = Path(directory)
        with tarfile.open(archive_path, mode="r:gz") as archive:
            for member in archive.getmembers():
                path = PurePosixPath(member.name)
                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or member.issym()
                    or member.islnk()
                ):
                    raise ValueError("SALAD_OVERLAY_ARCHIVE_PATH_INVALID")
            archive.extractall(extracted, filter="data")
        manifest = SaladOverlayManifest.model_validate_json(
            (extracted / "manifest.json").read_text(encoding="utf-8")
        )
        if _git_text(checkout, "rev-parse", "HEAD") != manifest.base_revision:
            raise ValueError("SALAD_OVERLAY_BASE_MISMATCH")
        patch = (extracted / "changes.patch").read_bytes()
        if (
            len(patch) != manifest.patch_size_bytes
            or sha256(patch).hexdigest() != manifest.patch_sha256
        ):
            raise ValueError("SALAD_OVERLAY_PATCH_MISMATCH")
        if patch:
            subprocess.run(
                ("git", "apply", "--binary", "--whitespace=nowarn"),
                cwd=checkout,
                input=patch,
                check=True,
            )
        source_root = extracted / "untracked"
        extracted_paths = (
            tuple(
                sorted(
                    path.relative_to(source_root).as_posix()
                    for path in source_root.rglob("*")
                    if path.is_file()
                )
            )
            if source_root.exists()
            else ()
        )
        if extracted_paths != tuple(item.path for item in manifest.files):
            raise ValueError("SALAD_OVERLAY_MANIFEST_MISMATCH")
        for item in manifest.files:
            source = source_root / item.path
            payload = source.read_bytes()
            if (
                len(payload) != item.size_bytes
                or sha256(payload).hexdigest() != item.sha256
            ):
                raise ValueError(f"SALAD_OVERLAY_FILE_HASH_MISMATCH:{item.path}")
            target = checkout / item.path
            if target.exists() or target.is_symlink():
                raise ValueError(f"SALAD_OVERLAY_UNTRACKED_COLLISION:{item.path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            target.chmod(0o700 if item.executable else 0o600)
    if source_tree_digest(checkout, manifest.base_revision) != manifest.source_digest:
        raise ValueError("SALAD_OVERLAY_SOURCE_DIGEST_MISMATCH")
    return manifest


def source_tree_digest(root: Path, base_revision: str) -> str:
    """Hash the exact safe Git-visible tree while omitting ignored runtime data."""
    repository = root.resolve(strict=True)
    digest = sha256()
    digest.update(base_revision.encode("ascii"))
    digest.update(b"\0")
    for value, tracked in _git_paths(repository):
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
        digest.update(PurePosixPath(value).as_posix().encode())
        digest.update(b"\0")
        with source.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        digest.update(b"\0")
    return digest.hexdigest()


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


def _reject_forbidden_tracked_paths(root: Path) -> None:
    for value in _git_path_set(root, "--cached"):
        if _unsafe_path(Path(value)):
            raise ValueError(f"SALAD_SOURCE_CREDENTIAL_PATH:{value}")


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


def _require_commit(root: Path, revision: str) -> None:
    subprocess.run(
        ("git", "cat-file", "-e", f"{revision}^{{commit}}"),
        cwd=root,
        check=True,
        capture_output=True,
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
    archive: tarfile.TarFile, name: str, payload: bytes, *, executable: bool = False
) -> None:
    info = tarfile.TarInfo(name)
    info.size = len(payload)
    info.mode = 0o700 if executable else 0o600
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    info.mtime = 0
    archive.addfile(info, io.BytesIO(payload))


def _add_file(
    archive: tarfile.TarFile, name: str, source: Path, *, executable: bool = False
) -> None:
    info = tarfile.TarInfo(name)
    info.size = source.stat().st_size
    info.mode = 0o700 if executable else 0o600
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    info.mtime = 0
    with source.open("rb") as stream:
        archive.addfile(info, stream)


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
