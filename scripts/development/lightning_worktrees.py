"""Prepare isolated Git worktrees for concurrent Lightning Studio requests."""

from __future__ import annotations

import io
import json
import os
import re
import shlex
import subprocess
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from scripts.development.lightning_studio import (
    REMOTE_TRANSFER_DIR,
    LightningStudioSettings,
    git_visible_paths,
    is_likely_credential_path,
    safe_extract,
    ssh_command,
    sync_r2_credentials,
    upload_archive,
    validate_relative_path,
)

OVERLAY_MANIFEST = ".render-overlay.json"
REMOTE_GIT_DIR = ".robot-cleaner-render-git"
REMOTE_JOBS_DIR = ".robot-cleaner-render-jobs"
REMOTE_ENVIRONMENTS_DIR = ".robot-cleaner-render-venvs"
JOB_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True)
class RemoteGitState:
    """Remote object-store state used to make the next bundle incremental."""

    head_exists: bool
    latest_revision: str | None


@dataclass(frozen=True)
class RemoteJobWorkspace:
    """Paths and identity for one isolated remote render request."""

    job_id: str
    path: PurePosixPath
    git_dir: PurePosixPath
    jobs_dir: PurePosixPath
    environments_dir: PurePosixPath


def validate_job_id(value: str) -> str:
    """Keep generated remote paths beneath their dedicated jobs root."""
    if not JOB_ID_PATTERN.fullmatch(value):
        raise ValueError(f"invalid render job id: {value!r}")
    return value


def remote_workspace(
    settings: LightningStudioSettings, job_id: str
) -> RemoteJobWorkspace:
    """Resolve persistent object storage and one job path from Studio settings."""
    checked_job_id = validate_job_id(job_id)
    parent = settings.repo_dir.parent
    jobs_dir = parent / REMOTE_JOBS_DIR
    return RemoteJobWorkspace(
        job_id=checked_job_id,
        path=jobs_dir / checked_job_id,
        git_dir=parent / REMOTE_GIT_DIR,
        jobs_dir=jobs_dir,
        environments_dir=parent / REMOTE_ENVIRONMENTS_DIR,
    )


def git_bytes(root: Path, *arguments: str) -> bytes:
    """Return one NUL-safe Git query from the local request worktree."""
    return subprocess.run(
        ("git", *arguments),
        cwd=root,
        check=True,
        capture_output=True,
    ).stdout


def split_paths(payload: bytes) -> tuple[Path, ...]:
    """Decode a sorted NUL-delimited Git path list."""
    return tuple(
        sorted(
            (
                Path(os.fsdecode(raw_path))
                for raw_path in payload.split(b"\0")
                if raw_path
            ),
            key=lambda path: path.as_posix(),
        )
    )


def dirty_overlay_paths(root: Path) -> tuple[tuple[Path, ...], tuple[Path, ...]]:
    """Return changed/untracked files to copy and tracked paths to delete."""
    changed = split_paths(
        git_bytes(
            root,
            "diff",
            "--name-only",
            "--no-renames",
            "--diff-filter=ACMRTUXB",
            "-z",
            "HEAD",
            "--",
        )
    )
    deleted = split_paths(
        git_bytes(
            root,
            "diff",
            "--name-only",
            "--no-renames",
            "--diff-filter=D",
            "-z",
            "HEAD",
            "--",
        )
    )
    untracked_raw = split_paths(
        git_bytes(root, "ls-files", "--others", "--exclude-standard", "-z")
    )
    visible = frozenset(git_visible_paths(root))
    untracked = tuple(path for path in untracked_raw if path in visible)
    copied = tuple(sorted({*changed, *untracked}, key=lambda path: path.as_posix()))
    credential_path = next(
        (
            path
            for path in copied
            if any(is_likely_credential_path(part) for part in path.parents)
            or is_likely_credential_path(path)
        ),
        None,
    )
    if credential_path is not None:
        raise ValueError(
            f"refusing to synchronize likely credential path: {credential_path}"
        )
    return copied, deleted


def add_bytes(archive: tarfile.TarFile, name: str, payload: bytes) -> None:
    """Add one generated regular file to an overlay archive."""
    info = tarfile.TarInfo(name)
    info.size = len(payload)
    info.mode = 0o600
    archive.addfile(info, io.BytesIO(payload))


def build_dirty_overlay(root: Path, destination: Path) -> tuple[Path, ...]:
    """Archive only uncommitted source changes and record tracked deletions."""
    copied, deleted = dirty_overlay_paths(root)
    manifest = json.dumps(
        {"version": 1, "deleted": [path.as_posix() for path in deleted]},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    with tarfile.open(destination, mode="w:gz") as archive:
        for relative_path in copied:
            archive.add(
                root / relative_path,
                arcname=relative_path.as_posix(),
                recursive=False,
            )
        add_bytes(archive, OVERLAY_MANIFEST, manifest)
    return copied


def local_revision(root: Path) -> str:
    """Return the exact commit used as the remote worktree base."""
    return subprocess.run(
        ("git", "rev-parse", "HEAD"),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def remote_git_state_command(workspace: RemoteJobWorkspace, revision: str) -> str:
    """Build a read-only query for object existence and the latest imported ref."""
    script = """
import json
import subprocess
from pathlib import Path

git_dir = Path({git_dir_literal})
revision = {revision_literal}
if not git_dir.is_dir():
    print(json.dumps({{"head_exists": False, "latest_revision": None}}))
    raise SystemExit(0)
head_exists = subprocess.run(
    ["git", f"--git-dir={{git_dir}}", "cat-file", "-e", f"{{revision}}^{{{{commit}}}}"],
    check=False,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
).returncode == 0
latest = subprocess.run(
    ["git", f"--git-dir={{git_dir}}", "rev-parse", "--verify", "refs/render-dispatch/latest"],
    check=False,
    capture_output=True,
    text=True,
)
print(json.dumps({{
    "head_exists": head_exists,
    "latest_revision": latest.stdout.strip() if latest.returncode == 0 else None,
}}))
""".format(
        git_dir_literal=repr(str(workspace.git_dir)),
        revision_literal=repr(revision),
    )
    return "\n".join(("set -euo pipefail", "python3 - <<'PY'", script.strip(), "PY"))


def read_remote_git_state(
    settings: LightningStudioSettings,
    workspace: RemoteJobWorkspace,
    revision: str,
) -> RemoteGitState:
    """Read the remote object-store state without mutating it."""
    result = subprocess.run(
        ssh_command(settings, remote_git_state_command(workspace, revision)),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    return RemoteGitState(
        head_exists=bool(payload["head_exists"]),
        latest_revision=payload["latest_revision"],
    )


def local_has_revision(root: Path, revision: str) -> bool:
    """Return whether a remote prerequisite is available in the local object store."""
    return (
        subprocess.run(
            ("git", "cat-file", "-e", f"{revision}^{{commit}}"),
            cwd=root,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode
        == 0
    )


def build_commit_bundle(
    root: Path,
    destination: Path,
    revision: str,
    prerequisite: str | None,
) -> None:
    """Bundle one commit, excluding objects already retained by the Studio."""
    command = ["git", "bundle", "create", str(destination), "HEAD"]
    if prerequisite is not None and local_has_revision(root, prerequisite):
        command.append(f"^{prerequisite}")
    subprocess.run(command, cwd=root, check=True)


def remote_cleanup_script(workspace: RemoteJobWorkspace, ttl_seconds: int) -> str:
    """Return a bounded cleanup program for expired generated job worktrees."""
    return """
import shutil
import subprocess
import time
from pathlib import Path

git_dir = Path({git_dir_literal})
jobs_dir = Path({jobs_dir_literal})
environments_dir = Path({environments_dir_literal})
transfer_dir = Path({transfer_dir_literal})
cutoff = time.time() - {ttl_seconds}
if jobs_dir.is_dir():
    for candidate in jobs_dir.iterdir():
        if not candidate.is_dir() or candidate.is_symlink():
            continue
        markers = [candidate / ".render-job-active", candidate / ".render-job-finished"]
        activity = max((marker.stat().st_mtime for marker in markers if marker.exists()), default=candidate.stat().st_mtime)
        if activity >= cutoff:
            continue
        if git_dir.is_dir():
            subprocess.run(
                ["git", f"--git-dir={{git_dir}}", "worktree", "remove", "--force", str(candidate)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        if candidate.exists():
            shutil.rmtree(candidate)
if git_dir.is_dir():
    subprocess.run(
        ["git", f"--git-dir={{git_dir}}", "worktree", "prune", "--expire", "now"],
        check=True,
    )
if environments_dir.is_dir():
    for candidate in environments_dir.iterdir():
        if candidate.is_dir() and not candidate.is_symlink() and candidate.stat().st_mtime < cutoff:
            shutil.rmtree(candidate)
if transfer_dir.is_dir():
    for candidate in transfer_dir.iterdir():
        if (
            candidate.is_file()
            and candidate.name.startswith(("overlay-", "snapshot-"))
            and candidate.stat().st_mtime < cutoff
        ):
            candidate.unlink()
""".format(
        git_dir_literal=repr(str(workspace.git_dir)),
        jobs_dir_literal=repr(str(workspace.jobs_dir)),
        environments_dir_literal=repr(str(workspace.environments_dir)),
        transfer_dir_literal=repr(str(workspace.jobs_dir.parent / REMOTE_TRANSFER_DIR)),
        ttl_seconds=ttl_seconds,
    )


def remote_prepare_job_command(
    workspace: RemoteJobWorkspace,
    revision: str,
    remote_bundle: PurePosixPath | None,
    remote_overlay: PurePosixPath,
    ttl_seconds: int,
) -> str:
    """Build the locked object import, cleanup, worktree, and overlay operation."""
    git_dir = shlex.quote(str(workspace.git_dir))
    jobs_dir = shlex.quote(str(workspace.jobs_dir))
    job_path = shlex.quote(str(workspace.path))
    revision_value = shlex.quote(revision)
    repository_lock = shlex.quote(str(workspace.jobs_dir / ".repository.lock"))
    overlay = shlex.quote(str(remote_overlay))
    cleanup = remote_cleanup_script(workspace, ttl_seconds)
    import_lines: tuple[str, ...] = ()
    if remote_bundle is not None:
        bundle = shlex.quote(str(remote_bundle))
        import_lines = (
            f"git --git-dir={git_dir} fetch {bundle} +HEAD:refs/render-dispatch/latest",
            f"python3 -c {shlex.quote(f'from pathlib import Path; Path({str(remote_bundle)!r}).unlink()')}",
        )
    else:
        import_lines = (
            f"git --git-dir={git_dir} update-ref refs/render-dispatch/latest {revision_value}",
        )
    deletion_script = """
import json
from pathlib import Path

root = Path({job_path_literal})
manifest = root / {manifest_literal}
payload = json.loads(manifest.read_text(encoding="utf-8"))
for relative in payload["deleted"]:
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"unsafe overlay deletion: {{relative}}")
    candidate = root / path
    if candidate.is_file() or candidate.is_symlink():
        candidate.unlink()
manifest.unlink()
""".format(
        job_path_literal=repr(str(workspace.path)),
        manifest_literal=repr(OVERLAY_MANIFEST),
    )
    locked_script = "\n".join(
        (
            "set -euo pipefail",
            f"mkdir -p {jobs_dir}",
            f"if [ ! -d {git_dir} ]; then git init --bare {git_dir}; fi",
            "python3 - <<'PY'",
            cleanup.strip(),
            "PY",
            *import_lines,
            f"test ! -e {job_path}",
            f"git --git-dir={git_dir} worktree add --detach {job_path} {revision_value}",
            f"touch {job_path}/.render-job-active",
            f"tar -xzf {overlay} -C {job_path}",
            "python3 - <<'PY'",
            deletion_script.strip(),
            "PY",
            f"python3 -c {shlex.quote(f'from pathlib import Path; Path({str(remote_overlay)!r}).unlink()')}",
        )
    )
    return "\n".join(
        (
            "set -euo pipefail",
            f"mkdir -p {jobs_dir}",
            f"flock {repository_lock} bash -c {shlex.quote(locked_script)}",
        )
    )


def prepare_remote_job(
    settings: LightningStudioSettings,
    root: Path,
    job_id: str,
    ttl_seconds: int,
) -> RemoteJobWorkspace:
    """Materialize one exact committed snapshot plus dirty overlay in the Studio."""
    sync_r2_credentials(settings, root)
    workspace = remote_workspace(settings, job_id)
    revision = local_revision(root)
    state = read_remote_git_state(settings, workspace, revision)
    with tempfile.TemporaryDirectory(prefix="robot-cleaner-render-job-") as directory:
        temporary = Path(directory)
        overlay = temporary / "overlay.tar.gz"
        build_dirty_overlay(root, overlay)
        remote_transfer = settings.repo_dir.parent / REMOTE_TRANSFER_DIR
        remote_overlay = remote_transfer / f"overlay-{job_id}.tar.gz"
        upload_archive(settings, overlay, remote_overlay)

        remote_bundle: PurePosixPath | None = None
        if not state.head_exists:
            bundle = temporary / "snapshot.bundle"
            build_commit_bundle(root, bundle, revision, state.latest_revision)
            remote_bundle = remote_transfer / f"snapshot-{job_id}.bundle"
            upload_archive(settings, bundle, remote_bundle)
        subprocess.run(
            ssh_command(
                settings,
                remote_prepare_job_command(
                    workspace,
                    revision,
                    remote_bundle,
                    remote_overlay,
                    ttl_seconds,
                ),
            ),
            check=True,
        )
    return workspace


def remote_job_command(
    workspace: RemoteJobWorkspace,
    command_arguments: tuple[str, ...],
    slot_index: int,
) -> str:
    """Run one command with shared dependencies and slot-isolated caches."""
    command = shlex.join(command_arguments)
    parent = workspace.jobs_dir.parent
    exports = {
        "PYOPENGL_PLATFORM": "egl",
        "GS_CACHE_FILE_PATH": str(
            parent / f".robot-cleaner-genesis-cpu-cache-{slot_index}"
        ),
        "QD_OFFLINE_CACHE": "1",
        "QD_OFFLINE_CACHE_CLEANING_POLICY": "never",
        "QD_OFFLINE_CACHE_FILE_PATH": str(
            parent / f".robot-cleaner-quadrants-cpu-cache-{slot_index}"
        ),
        "GENESIS_SCENE_CACHE_MAX_BYTES": "2147483648",
    }
    export_lines = tuple(
        f"export {name}={shlex.quote(value)}" for name, value in exports.items()
    )
    environment_root = shlex.quote(str(workspace.environments_dir))
    dependency_lock_root = shlex.quote(str(workspace.jobs_dir))
    wrapper_script = """
import os
from pathlib import Path

destination = Path({environment_literal}) / "bin" / "robot-cleaner"
temporary = destination.with_name(f".robot-cleaner.{{os.getpid()}}.tmp")
temporary.write_text(
    "#!/usr/bin/env python3\\n"
    "from robot_cleaner.orchestration.cli.main import main\\n"
    "raise SystemExit(main())\\n",
    encoding="utf-8",
)
temporary.chmod(0o755)
temporary.replace(destination)
"""
    return "\n".join(
        (
            "set -euo pipefail",
            'export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"',
            *export_lines,
            f"cd {shlex.quote(str(workspace.path))}",
            "lock_digest=$(sha256sum uv.lock | cut -c1-16)",
            f"export UV_PROJECT_ENVIRONMENT={environment_root}/$lock_digest",
            f"dependency_lock={dependency_lock_root}/.dependencies-$lock_digest.lock",
            "flock \"$dependency_lock\" bash -c 'uv sync --locked --all-groups --no-install-project'",
            'touch "$UV_PROJECT_ENVIRONMENT"',
            "python3 - <<PY",
            wrapper_script.format(
                environment_literal='"$UV_PROJECT_ENVIRONMENT"'
            ).strip(),
            "PY",
            f"export PYTHONPATH={shlex.quote(str(workspace.path / 'src'))}:{shlex.quote(str(workspace.path))}",
            "export UV_NO_SYNC=1",
            command,
        )
    )


def remote_job_recipe_command(
    workspace: RemoteJobWorkspace,
    recipe: str,
    recipe_arguments: tuple[str, ...],
    slot_index: int,
) -> str:
    """Run one Just recipe through the generic isolated remote command."""
    return remote_job_command(
        workspace,
        (
            "uv",
            "tool",
            "run",
            "--from",
            "rust-just==1.56.0",
            "just",
            recipe,
            *recipe_arguments,
        ),
        slot_index,
    )


def remote_job_pull_command(
    workspace: RemoteJobWorkspace, relative_path: PurePosixPath
) -> str:
    """Archive one artifact path from its isolated job worktree."""
    job_path = shlex.quote(str(workspace.path))
    relative = shlex.quote(relative_path.as_posix())
    return "\n".join(
        (
            "set -euo pipefail",
            f"cd {job_path}",
            f"test -e {relative}",
            f"tar -czf - -- {relative}",
        )
    )


def remote_finish_job_command(workspace: RemoteJobWorkspace) -> str:
    """Mark a completed or failed job inactive without deleting diagnostics early."""
    path = shlex.quote(str(workspace.path))
    return "\n".join(
        (
            "set -euo pipefail",
            f"test -d {path}",
            f"rm -f {path}/.render-job-active",
            f"touch {path}/.render-job-finished",
        )
    )


def pull_remote_job_artifact(
    settings: LightningStudioSettings,
    workspace: RemoteJobWorkspace,
    root: Path,
    relative_value: str,
) -> None:
    """Download one artifact tree from an isolated remote job worktree."""
    relative_path = validate_relative_path(relative_value)
    with tempfile.TemporaryDirectory(prefix="robot-cleaner-render-pull-") as directory:
        archive_path = Path(directory) / "artifacts.tar.gz"
        with archive_path.open("wb") as destination:
            subprocess.run(
                ssh_command(
                    settings, remote_job_pull_command(workspace, relative_path)
                ),
                check=True,
                stdout=destination,
            )
        safe_extract(archive_path, root)
    print(f"Downloaded {relative_path} from remote job {workspace.job_id}")


def finish_remote_job(
    settings: LightningStudioSettings, workspace: RemoteJobWorkspace
) -> None:
    """Mark one remote job inactive so its 24-hour expiry clock begins."""
    subprocess.run(
        ssh_command(settings, remote_finish_job_command(workspace)),
        check=True,
    )
