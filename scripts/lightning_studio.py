"""Run repository development recipes on a persistent Lightning Studio."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shlex
import subprocess
import sys
import tarfile
import tempfile
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BOOTSTRAP_REVISION = "robot-cleaner-lightning-bootstrap-v4"
MAX_LIGHTNING_CI_RUNNERS = 3
REMOTE_TRANSFER_DIR = ".robot-cleaner-transfer"
SYNC_MANIFEST = ".lightning-source-manifest.json"
SYNC_EXCLUDED_ROOTS = frozenset({".git", ".venv", "artifacts", "logs"})
R2_CREDENTIAL_KEYS = (
    "CLOUDFLARE_S3_API_ENDPOINT",
    "CLOUDFLARE_R2_ACCESS_KEY_ID",
    "CLOUDFLARE_SECRET_ACCESS_KEY",
)


class LightningStudioSettings(BaseSettings):
    """Local, non-versioned configuration for one developer Studio."""

    model_config = SettingsConfigDict(
        env_prefix="LIGHTNING_STUDIO_",
        extra="ignore",
    )

    name: str | None = None
    teamspace: str | None = None
    ssh: str
    machine: str = "CPU"
    repo_dir: PurePosixPath = Field(
        default=PurePosixPath("/teamspace/studios/this_studio/robot_cleaner")
    )

    @field_validator("name", "teamspace", "ssh", "machine")
    @classmethod
    def reject_blank_values(cls, value: str | None) -> str | None:
        """Reject configuration that would make the provider prompt interactively."""
        if value is None:
            return None
        if not value.strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("teamspace")
    @classmethod
    def require_owner_and_teamspace(cls, value: str | None) -> str | None:
        """Require Lightning's documented OWNER/TEAMSPACE form."""
        if value is None:
            return None
        owner, separator, teamspace = value.partition("/")
        if separator != "/" or not owner or not teamspace or "/" in teamspace:
            raise ValueError("must use OWNER/TEAMSPACE format")
        return value

    @field_validator("ssh")
    @classmethod
    def require_ssh_target(cls, value: str) -> str:
        """Accept a plain OpenSSH user@host target without shell fragments."""
        if value.startswith("-") or value.count("@") != 1:
            raise ValueError("must use USER@HOST format")
        allowed = frozenset(
            "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-@"
        )
        if any(character not in allowed for character in value):
            raise ValueError("contains unsupported SSH target characters")
        return value

    @field_validator("repo_dir")
    @classmethod
    def require_absolute_remote_repo(cls, value: PurePosixPath) -> PurePosixPath:
        """Keep all remote mutations inside one explicit absolute workspace."""
        if not value.is_absolute() or ".." in value.parts:
            raise ValueError("must be an absolute normalized POSIX path")
        return value


class LightningAuthentication(BaseSettings):
    """Optional local-only credentials consumed by Lightning's lifecycle CLI."""

    model_config = SettingsConfigDict(
        env_prefix="LIGHTNING_",
        extra="ignore",
    )

    user_id: str | None = None
    api_key: SecretStr | None = None


class LightningCIStudio(BaseModel):
    """One independently billed Studio assigned one CI listener."""

    name: str
    ssh: str

    @field_validator("name")
    @classmethod
    def reject_blank_name(cls, value: str) -> str:
        """Reject an interactive or ambiguous Studio selection."""
        if not value.strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("ssh")
    @classmethod
    def require_ssh_target(cls, value: str) -> str:
        """Reuse the strict non-shell SSH target contract."""
        return LightningStudioSettings.require_ssh_target(value)


class LightningCIFleetSettings(BaseSettings):
    """Local-only coordinates for one to three independent CI Studios."""

    model_config = SettingsConfigDict(env_prefix="LIGHTNING_CI_", extra="ignore")

    studios: tuple[LightningCIStudio, ...]

    @field_validator("studios")
    @classmethod
    def require_independent_unique_studios(
        cls, value: tuple[LightningCIStudio, ...]
    ) -> tuple[LightningCIStudio, ...]:
        """Require one distinct Studio per requested listener."""
        if not 1 <= len(value) <= MAX_LIGHTNING_CI_RUNNERS:
            raise ValueError("must contain between 1 and 3 Studios")
        if len({studio.name for studio in value}) != len(value) or len(
            {studio.ssh for studio in value}
        ) != len(value):
            raise ValueError("must contain unique Studio names and SSH targets")
        return value


def repository_root(start: Path | None = None) -> Path:
    """Return the current Git worktree root."""
    command = ["git", "rev-parse", "--show-toplevel"]
    result = subprocess.run(
        command,
        cwd=start,
        check=True,
        capture_output=True,
        text=True,
    )
    return Path(result.stdout.strip()).resolve()


def local_env_file(root: Path) -> Path | None:
    """Find an ignored .env in this worktree or its primary checkout."""
    worktree_env = root / ".env"
    if worktree_env.is_file():
        return worktree_env
    result = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    primary_env = Path(result.stdout.strip()).resolve().parent / ".env"
    return primary_env if primary_env.is_file() else None


def local_r2_env_file(root: Path) -> Path | None:
    """Find the ignored R2 credential file in this or the primary checkout."""
    worktree_env = root / ".env.r2"
    if worktree_env.is_file():
        return worktree_env
    result = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    primary_env = Path(result.stdout.strip()).resolve().parent / ".env.r2"
    return primary_env if primary_env.is_file() else None


def r2_credential_payload(path: Path) -> bytes:
    """Return only the S3 variables needed by remote asset fetches."""
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        if key in R2_CREDENTIAL_KEYS:
            values[key] = value
    missing = tuple(key for key in R2_CREDENTIAL_KEYS if not values.get(key))
    if missing:
        raise ValueError(f"R2 credential file is missing required keys: {missing}")
    return "".join(f"{key}={values[key]}\n" for key in R2_CREDENTIAL_KEYS).encode()


def lifecycle_environment(
    authentication: LightningAuthentication,
) -> dict[str, str]:
    """Copy optional local credentials into a child CLI process without argv leaks."""
    environment = dict(os.environ)
    if authentication.user_id is not None:
        environment["LIGHTNING_USER_ID"] = authentication.user_id
    if authentication.api_key is not None:
        environment["LIGHTNING_API_KEY"] = authentication.api_key.get_secret_value()
    return environment


def lightning_start_command(settings: LightningStudioSettings) -> tuple[str, ...]:
    """Build the non-interactive command that starts the configured CPU Studio."""
    name, teamspace = require_lifecycle_coordinates(settings)
    return (
        "lightning",
        "studio",
        "start",
        "--name",
        name,
        "--teamspace",
        teamspace,
        "--machine",
        settings.machine,
    )


def lightning_stop_command(settings: LightningStudioSettings) -> tuple[str, ...]:
    """Build the non-interactive command that stops the configured Studio."""
    name, teamspace = require_lifecycle_coordinates(settings)
    return (
        "lightning",
        "studio",
        "stop",
        "--name",
        name,
        "--teamspace",
        teamspace,
    )


def require_lifecycle_coordinates(
    settings: LightningStudioSettings,
) -> tuple[str, str]:
    """Require provider coordinates only for start/stop lifecycle operations."""
    if settings.name is None or settings.teamspace is None:
        raise ValueError(
            "LIGHTNING_STUDIO_NAME and LIGHTNING_STUDIO_TEAMSPACE are required "
            "for Studio lifecycle commands"
        )
    return settings.name, settings.teamspace


def ssh_command(
    settings: LightningStudioSettings, remote_command: str
) -> tuple[str, ...]:
    """Build an OpenSSH command using the locally configured Lightning profile."""
    return (
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=30",
        settings.ssh,
        remote_command,
    )


def validate_relative_path(value: str) -> PurePosixPath:
    """Validate a repository-relative path before local or remote file access."""
    path = PurePosixPath(value)
    if (
        not value
        or path.is_absolute()
        or ".." in path.parts
        or path == PurePosixPath(".")
    ):
        raise ValueError(
            f"path must be a non-empty repository-relative path: {value!r}"
        )
    return path


def validate_recipe(value: str) -> str:
    """Reject recipe values that could be interpreted as options."""
    if (
        not value
        or value.startswith("-")
        or any(character.isspace() for character in value)
    ):
        raise ValueError(f"invalid just recipe: {value!r}")
    return value


def git_visible_paths(root: Path) -> tuple[Path, ...]:
    """Return tracked and non-ignored untracked files for a source sync."""
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    relative_paths = []
    for raw_path in result.stdout.split(b"\0"):
        if not raw_path:
            continue
        relative_path = Path(os.fsdecode(raw_path))
        if relative_path.parts[0] in SYNC_EXCLUDED_ROOTS:
            continue
        candidate = root / relative_path
        if candidate.is_file() or candidate.is_symlink():
            relative_paths.append(relative_path)
    return tuple(sorted(relative_paths, key=lambda path: path.as_posix()))


def is_likely_credential_path(path: Path) -> bool:
    """Return whether a path uses a repository-forbidden credential shape."""
    return (
        path.name == ".env"
        or path.name.startswith(".env.")
        or path.name in {".git", ".venv"}
        or path.suffix.lower() in {".key", ".pem"}
    )


def add_bytes(archive: tarfile.TarFile, name: str, payload: bytes) -> None:
    """Add an in-memory regular file to a tar archive."""
    info = tarfile.TarInfo(name)
    info.size = len(payload)
    info.mode = 0o600
    archive.addfile(info, io.BytesIO(payload))


def hash_source_path(path: Path) -> str:
    """Hash one regular file or symbolic-link target for incremental sync."""
    digest = hashlib.sha256()
    if path.is_symlink():
        digest.update(os.readlink(path).encode())
        return digest.hexdigest()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_manifest(root: Path, paths: Sequence[Path]) -> dict[str, str]:
    """Return content hashes for every Git-visible source path."""
    return {path.as_posix(): hash_source_path(root / path) for path in paths}


def build_source_archive(
    root: Path,
    destination: Path,
    previous_manifest: dict[str, str] | None = None,
) -> tuple[tuple[Path, ...], tuple[Path, ...]]:
    """Archive changed Git-visible source without secrets, caches, or artifacts."""
    paths = git_visible_paths(root)
    credential_path = next(
        (
            path
            for path in paths
            if any(is_likely_credential_path(part) for part in path.parents)
            or is_likely_credential_path(path)
        ),
        None,
    )
    if credential_path is not None:
        raise ValueError(
            f"refusing to synchronize likely credential path: {credential_path}"
        )
    manifest = source_manifest(root, paths)
    previous = previous_manifest or {}
    changed_paths = tuple(
        path
        for path in paths
        if previous.get(path.as_posix()) != manifest[path.as_posix()]
    )
    manifest_payload = json.dumps(
        {"version": 2, "files": manifest}, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")
    with tarfile.open(destination, mode="w:gz") as archive:
        for relative_path in changed_paths:
            archive.add(
                root / relative_path,
                arcname=relative_path.as_posix(),
                recursive=False,
            )
        add_bytes(archive, SYNC_MANIFEST, manifest_payload)
    return paths, changed_paths


def remote_source_manifest_command(settings: LightningStudioSettings) -> str:
    """Build a read-only query for hashes of the Studio's current source files."""
    script = """
import hashlib
import json
import os
from pathlib import Path

root = Path({repo_literal})
manifest_path = root / {manifest_literal}
if not manifest_path.is_file():
    print("{{}}")
    raise SystemExit(0)
raw = json.loads(manifest_path.read_text(encoding="utf-8"))
paths = raw.get("files", {{}}).keys() if isinstance(raw, dict) else raw
hashes = {{}}
for relative in paths:
    path = root / relative
    if path.is_symlink():
        hashes[relative] = hashlib.sha256(os.readlink(path).encode()).hexdigest()
    elif path.is_file():
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        hashes[relative] = digest.hexdigest()
print(json.dumps(hashes, separators=(",", ":"), sort_keys=True))
""".format(
        repo_literal=repr(str(settings.repo_dir)),
        manifest_literal=repr(SYNC_MANIFEST),
    )
    return "\n".join(("set -euo pipefail", "python3 - <<'PY'", script.strip(), "PY"))


def read_remote_source_manifest(settings: LightningStudioSettings) -> dict[str, str]:
    """Read content hashes from the persistent Studio source tree."""
    result = subprocess.run(
        ssh_command(settings, remote_source_manifest_command(settings)),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict) or not all(
        isinstance(path, str) and isinstance(digest, str)
        for path, digest in payload.items()
    ):
        raise ValueError("remote source manifest must map paths to hashes")
    return payload


def remote_bootstrap_command(settings: LightningStudioSettings) -> str:
    """Return the idempotent remote dependency and cache bootstrap command."""
    repo = shlex.quote(str(settings.repo_dir))
    transfer_dir = settings.repo_dir / REMOTE_TRANSFER_DIR
    marker = shlex.quote(str(transfer_dir / BOOTSTRAP_REVISION))
    return "\n".join(
        (
            "set -euo pipefail",
            f"mkdir -p {shlex.quote(str(transfer_dir))} {repo}",
            f"if [ ! -f {marker} ]; then",
            "  apt_with_retry() {",
            "    attempt=1",
            '    until sudo apt-get "$@"; do',
            '      if [ "$attempt" -ge 30 ]; then return 1; fi',
            "      attempt=$((attempt + 1))",
            "      sleep 2",
            "    done",
            "  }",
            "  apt_with_retry update",
            "  apt_with_retry install --yes --no-install-recommends "
            "libegl1 libopengl0 curl git util-linux p7zip-full",
            "  if ! command -v uv >/dev/null 2>&1; then",
            "    curl -LsSf https://astral.sh/uv/0.9.8/install.sh | sh",
            "  fi",
            f"  touch {marker}",
            "fi",
            'export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"',
            "if ! command -v python3.12 >/dev/null 2>&1; then",
            "  uv python install 3.12",
            "fi",
        )
    )


def remote_ci_provision_command(
    settings: LightningStudioSettings,
    repository_url: str,
    runner_version: str,
    runner_sha256: str,
    runner_name: str,
) -> str:
    """Build the remote command without embedding its registration token."""
    if not repository_url.startswith("https://github.com/"):
        raise ValueError("repository URL must use https://github.com/OWNER/REPOSITORY")
    repository_path = repository_url.removeprefix("https://github.com/")
    if repository_path.count("/") != 1 or not all(repository_path.split("/")):
        raise ValueError("repository URL must use https://github.com/OWNER/REPOSITORY")
    version_parts = runner_version.split(".")
    if len(version_parts) != 3 or not all(part.isdigit() for part in version_parts):
        raise ValueError("runner version must contain a semantic version")
    if len(runner_sha256) != 64 or any(
        character not in "0123456789abcdef" for character in runner_sha256
    ):
        raise ValueError(
            "runner SHA-256 must contain 64 lowercase hexadecimal characters"
        )
    if runner_name not in {"lightning-ci-1", "lightning-ci-2", "lightning-ci-3"}:
        raise ValueError("invalid Lightning CI runner name")
    script = settings.repo_dir / "scripts/provision_lightning_github_runners.sh"
    return shlex.join(
        (
            "bash",
            str(script),
            "--repository-url",
            repository_url,
            "--runner-version",
            runner_version,
            "--runner-sha256",
            runner_sha256,
            "--runner-name",
            runner_name,
        )
    )


def remote_apply_archive_command(
    settings: LightningStudioSettings, remote_archive: PurePosixPath
) -> str:
    """Replace the previous source manifest while preserving remote caches/artifacts."""
    repo = shlex.quote(str(settings.repo_dir))
    archive = shlex.quote(str(remote_archive))
    pending_manifest = (
        settings.repo_dir / REMOTE_TRANSFER_DIR / f"{remote_archive.name}.manifest.json"
    )
    pending = shlex.quote(str(pending_manifest))
    cleanup_script = """
import json
from pathlib import Path

root = Path({repo_literal})
old_manifest = root / {manifest_literal}
new_manifest = Path({pending_literal})
old_raw = json.loads(old_manifest.read_text(encoding="utf-8")) if old_manifest.is_file() else []
new_raw = json.loads(new_manifest.read_text(encoding="utf-8"))
old_paths = set(old_raw.get("files", {{}}) if isinstance(old_raw, dict) else old_raw)
new_paths = set(new_raw["files"])
for relative in old_paths - new_paths:
    path = Path(relative)
    if not path.is_absolute() and ".." not in path.parts:
        candidate = root / relative
        if candidate.is_file() or candidate.is_symlink():
            candidate.unlink()
""".format(
        repo_literal=repr(str(settings.repo_dir)),
        manifest_literal=repr(SYNC_MANIFEST),
        pending_literal=repr(str(pending_manifest)),
    )
    return "\n".join(
        (
            "set -euo pipefail",
            f"mkdir -p {repo}",
            f"tar -xOf {archive} {shlex.quote(SYNC_MANIFEST)} > {pending}",
            "python3 - <<'PY'",
            cleanup_script.strip(),
            "PY",
            f"tar -xzf {archive} -C {repo}",
            f"python3 -c {shlex.quote(f'from pathlib import Path; Path({str(remote_archive)!r}).unlink(); Path({str(pending_manifest)!r}).unlink()')}",
        )
    )


def remote_recipe_command(
    settings: LightningStudioSettings,
    recipe: str,
    recipe_arguments: Sequence[str],
) -> str:
    """Build the remote environment setup and existing Just recipe invocation."""
    checked_recipe = validate_recipe(recipe)
    repo = str(settings.repo_dir)
    command = shlex.join(
        (
            "uv",
            "tool",
            "run",
            "--from",
            "rust-just==1.56.0",
            "just",
            checked_recipe,
            *recipe_arguments,
        )
    )
    exports = {
        "PYOPENGL_PLATFORM": "egl",
        "GS_CACHE_FILE_PATH": f"{repo}/.robot-cleaner-genesis-cpu-cache",
        "QD_OFFLINE_CACHE": "1",
        "QD_OFFLINE_CACHE_CLEANING_POLICY": "never",
        "QD_OFFLINE_CACHE_FILE_PATH": (f"{repo}/.robot-cleaner-quadrants-cpu-cache"),
        "GENESIS_SCENE_CACHE_MAX_BYTES": "2147483648",
    }
    export_lines = tuple(
        f"export {name}={shlex.quote(value)}" for name, value in exports.items()
    )
    return "\n".join(
        (
            "set -euo pipefail",
            'export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"',
            *export_lines,
            f"cd {shlex.quote(repo)}",
            "uv sync --locked --all-groups",
            command,
        )
    )


def upload_archive(
    settings: LightningStudioSettings,
    local_archive: Path,
    remote_archive: PurePosixPath,
) -> None:
    """Stream a source archive to the Studio over the configured SSH profile."""
    remote_parent = shlex.quote(str(remote_archive.parent))
    remote_path = shlex.quote(str(remote_archive))
    command = f"set -euo pipefail; mkdir -p {remote_parent}; cat > {remote_path}"
    with local_archive.open("rb") as source:
        subprocess.run(
            ssh_command(settings, command),
            check=True,
            stdin=source,
        )


def sync_r2_credentials(settings: LightningStudioSettings, root: Path) -> bool:
    """Provision only R2 S3 credentials when the persistent remote copy changed."""
    local_path = local_r2_env_file(root)
    if local_path is None:
        return False
    payload = r2_credential_payload(local_path)
    local_digest = hashlib.sha256(payload).hexdigest()
    remote_paths = (
        settings.repo_dir / ".env.r2",
        settings.repo_dir.parent / ".env.r2",
    )
    quoted_paths = tuple(shlex.quote(str(path)) for path in remote_paths)
    digest_command = "\n".join(
        (
            "set -euo pipefail",
            *(
                f"if [ -f {path} ]; then sha256sum {path} | cut -d' ' -f1; fi"
                for path in quoted_paths
            ),
        )
    )
    result = subprocess.run(
        ssh_command(settings, digest_command),
        check=True,
        capture_output=True,
        text=True,
    )
    remote_digests = result.stdout.splitlines()
    if remote_digests == [local_digest, local_digest]:
        return False
    repo = shlex.quote(str(settings.repo_dir))
    parent = shlex.quote(str(settings.repo_dir.parent))
    install_command = "\n".join(
        (
            "set -euo pipefail",
            f"mkdir -p {repo} {parent}",
            "umask 077",
            f"tee {' '.join(quoted_paths)} >/dev/null",
            f"chmod 600 {' '.join(quoted_paths)}",
        )
    )
    subprocess.run(
        ssh_command(settings, install_command),
        check=True,
        input=payload,
    )
    print("Provisioned narrowed R2 S3 credentials to the persistent Studio")
    return True


def sync_source(settings: LightningStudioSettings, root: Path) -> int:
    """Synchronize the current Git-visible worktree to the persistent Studio."""
    with tempfile.TemporaryDirectory(prefix="robot-cleaner-lightning-") as directory:
        archive = Path(directory) / "source.tar.gz"
        previous_manifest = read_remote_source_manifest(settings)
        paths, changed_paths = build_source_archive(root, archive, previous_manifest)
        remote_archive = PurePosixPath(
            settings.repo_dir / REMOTE_TRANSFER_DIR / f"source-{os.getpid()}.tar.gz"
        )
        upload_archive(settings, archive, remote_archive)
        subprocess.run(
            ssh_command(
                settings,
                remote_apply_archive_command(settings, remote_archive),
            ),
            check=True,
        )
    sync_r2_credentials(settings, root)
    print(
        f"Synchronized {len(changed_paths)} changed of {len(paths)} Git-visible "
        f"files to {settings.repo_dir}"
    )
    return len(changed_paths)


def push_path(
    settings: LightningStudioSettings, root: Path, relative_value: str
) -> None:
    """Explicitly upload one ignored asset/data path without making it implicit."""
    relative_path = validate_relative_path(relative_value)
    source = root / Path(relative_path.as_posix())
    if not source.exists():
        raise FileNotFoundError(source)
    if relative_path.parts[0] in {".git", ".venv", "logs", "artifacts"}:
        raise ValueError(f"refusing to push local-only path: {relative_path}")
    candidates = (source, *tuple(source.rglob("*"))) if source.is_dir() else (source,)
    unsafe_paths = (path for path in candidates if is_likely_credential_path(path))
    if next(unsafe_paths, None) is not None:
        raise ValueError(f"refusing to push likely credential path: {relative_path}")

    with tempfile.TemporaryDirectory(prefix="robot-cleaner-lightning-") as directory:
        archive = Path(directory) / "explicit.tar.gz"
        with tarfile.open(archive, mode="w:gz") as tar:
            tar.add(source, arcname=relative_path.as_posix())
        remote_archive = PurePosixPath(
            settings.repo_dir / REMOTE_TRANSFER_DIR / f"explicit-{os.getpid()}.tar.gz"
        )
        upload_archive(settings, archive, remote_archive)
        repo = shlex.quote(str(settings.repo_dir))
        remote = shlex.quote(str(remote_archive))
        command = "\n".join(
            (
                "set -euo pipefail",
                f"mkdir -p {repo}",
                f"tar -xzf {remote} -C {repo}",
                f"python3 -c {shlex.quote(f'from pathlib import Path; Path({str(remote_archive)!r}).unlink()')}",
            )
        )
        subprocess.run(ssh_command(settings, command), check=True)
    print(f"Uploaded {relative_path} to {settings.repo_dir}")


def safe_extract(archive_path: Path, destination: Path) -> None:
    """Extract a Studio-produced archive without permitting path traversal."""
    with tarfile.open(archive_path, mode="r:gz") as archive:
        archive.extractall(destination, filter="data")


def pull_path(
    settings: LightningStudioSettings, root: Path, relative_value: str
) -> None:
    """Download one repository-relative artifact tree from the Studio."""
    relative_path = validate_relative_path(relative_value)
    remote_repo = shlex.quote(str(settings.repo_dir))
    remote_relative = shlex.quote(relative_path.as_posix())
    command = "\n".join(
        (
            "set -euo pipefail",
            f"cd {remote_repo}",
            f"test -e {remote_relative}",
            f"tar -czf - -- {remote_relative}",
        )
    )
    with tempfile.TemporaryDirectory(prefix="robot-cleaner-lightning-") as directory:
        archive_path = Path(directory) / "artifacts.tar.gz"
        with archive_path.open("wb") as destination:
            subprocess.run(
                ssh_command(settings, command),
                check=True,
                stdout=destination,
            )
        safe_extract(archive_path, root)
    print(f"Downloaded {relative_path} into {root}")


def build_parser() -> argparse.ArgumentParser:
    """Build the scriptable, non-interactive developer CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    subparsers.add_parser("up", help="start and bootstrap the configured Studio")
    subparsers.add_parser("stop", help="stop the configured Studio")
    subparsers.add_parser("bootstrap", help="install remote system prerequisites")
    subparsers.add_parser("sync", help="sync Git-visible worktree files")

    push = subparsers.add_parser("push", help="explicitly upload an ignored data path")
    push.add_argument("path")

    run = subparsers.add_parser("run", help="sync and run an existing Just recipe")
    run.add_argument("recipe")
    run.add_argument(
        "--arguments",
        default="",
        help="Shell-style argument string passed to the selected Just recipe.",
    )

    pull = subparsers.add_parser("pull", help="download one artifact path")
    pull.add_argument("path")

    provision_ci = subparsers.add_parser(
        "provision-ci", help="install persistent ordinary GitHub runners"
    )
    provision_ci.add_argument("--repository-url", required=True)
    provision_ci.add_argument("--runner-version", required=True)
    provision_ci.add_argument("--runner-sha256", required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run one Lightning Studio lifecycle, sync, recipe, or artifact action."""
    arguments = build_parser().parse_args(argv)
    root = repository_root()
    env_file = local_env_file(root)
    settings = LightningStudioSettings(_env_file=env_file)
    authentication = LightningAuthentication(_env_file=env_file)

    if arguments.action == "up":
        subprocess.run(
            lightning_start_command(settings),
            check=True,
            env=lifecycle_environment(authentication),
        )
        subprocess.run(
            ssh_command(settings, remote_bootstrap_command(settings)), check=True
        )
        return 0
    if arguments.action == "stop":
        subprocess.run(
            lightning_stop_command(settings),
            check=True,
            env=lifecycle_environment(authentication),
        )
        return 0
    if arguments.action == "bootstrap":
        subprocess.run(
            ssh_command(settings, remote_bootstrap_command(settings)), check=True
        )
        return 0
    if arguments.action == "sync":
        sync_source(settings, root)
        return 0
    if arguments.action == "push":
        push_path(settings, root, arguments.path)
        return 0
    if arguments.action == "run":
        sync_source(settings, root)
        subprocess.run(
            ssh_command(
                settings,
                remote_recipe_command(
                    settings,
                    arguments.recipe,
                    shlex.split(arguments.arguments),
                ),
            ),
            check=True,
        )
        return 0
    if arguments.action == "pull":
        pull_path(settings, root, arguments.path)
        return 0
    if arguments.action == "provision-ci":
        fleet = LightningCIFleetSettings(_env_file=env_file)
        registration_token = sys.stdin.readline().strip()
        if not registration_token:
            raise ValueError("a GitHub runner registration token is required on stdin")
        for runner_number, studio in enumerate(fleet.studios, start=1):
            studio_settings = settings.model_copy(
                update={"name": studio.name, "ssh": studio.ssh}
            )
            subprocess.run(
                lightning_start_command(studio_settings),
                check=True,
                env=lifecycle_environment(authentication),
            )
            subprocess.run(
                ssh_command(studio_settings, remote_bootstrap_command(studio_settings)),
                check=True,
            )
            sync_source(studio_settings, root)
            subprocess.run(
                ssh_command(
                    studio_settings,
                    remote_ci_provision_command(
                        studio_settings,
                        arguments.repository_url,
                        arguments.runner_version,
                        arguments.runner_sha256,
                        f"lightning-ci-{runner_number}",
                    ),
                ),
                check=True,
                input=f"{registration_token}\n",
                text=True,
            )
        return 0
    raise AssertionError(f"unsupported action: {arguments.action}")


def entrypoint(argv: Sequence[str] | None = None) -> int:
    """Translate configuration, path, and provider failures into stable CLI errors."""
    try:
        return main(argv)
    except ValidationError as error:
        print(f"LIGHTNING_CONFIG_INVALID: {error}", file=sys.stderr)
        return 2
    except (FileNotFoundError, ValueError) as error:
        print(f"LIGHTNING_INPUT_INVALID: {error}", file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as error:
        command = error.cmd[0] if isinstance(error.cmd, (list, tuple)) else error.cmd
        print(
            "LIGHTNING_REMOTE_COMMAND_FAILED: "
            f"command={command!s} exit_code={error.returncode}",
            file=sys.stderr,
        )
        return error.returncode if error.returncode > 0 else 1


if __name__ == "__main__":
    raise SystemExit(entrypoint())
