"""Dispatch development render recipes between bounded local and remote CPU workers."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import os
import shlex
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import IO, Any, TypeVar

import structlog
from pydantic import BaseModel, Field, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from robot_cleaner.telemetry.logger import configure_logging
from scripts.lightning_studio import (
    LightningAuthentication,
    LightningStudioSettings,
    git_visible_paths,
    lifecycle_environment,
    lightning_start_command,
    lightning_stop_command,
    local_env_file,
    remote_bootstrap_command,
    repository_root,
    ssh_command,
    validate_recipe,
    validate_relative_path,
)
from scripts.lightning_worktrees import (
    RemoteJobWorkspace,
    finish_remote_job,
    prepare_remote_job,
    pull_remote_job_artifact,
    remote_job_recipe_command,
)

T = TypeVar("T")
logger = structlog.get_logger(__name__)
INVOCATION_LOG_NAME = "invocations.jsonl"


class DispatchMode(StrEnum):
    """Supported render routing policies."""

    AUTO = "auto"
    LOCAL = "local"
    REMOTE = "remote"


class RenderDispatchSettings(BaseSettings):
    """Local-only controls for render concurrency and Studio lifecycle."""

    model_config = SettingsConfigDict(
        env_prefix="RENDER_DISPATCH_",
        extra="ignore",
    )

    mode: DispatchMode = DispatchMode.AUTO
    local_slots: int = Field(default=1, ge=1, le=2)
    remote_slots: int = Field(default=2, ge=1, le=2)
    remote_job_ttl_seconds: int = Field(default=86_400, ge=3_600, le=604_800)
    lock_dir: Path = Field(
        default_factory=lambda: (
            Path(tempfile.gettempdir()) / f"robot-cleaner-render-dispatch-{os.getuid()}"
        )
    )
    record_dir: Path = Path("artifacts/development/render-dispatch")
    start_remote: bool = True
    stop_remote_after: bool = False

    @model_validator(mode="after")
    def require_exclusive_remote_stop(self) -> RenderDispatchSettings:
        """Prevent one concurrent request from stopping another request's Studio."""
        if self.stop_remote_after and self.remote_slots != 1:
            raise ValueError("stop_remote_after requires remote_slots=1")
        return self


class RenderDispatchRecord(BaseModel):
    """Machine-readable evidence for one development render dispatch."""

    schema_version: str = "render-dispatch-v1"
    run_id: str
    requested_mode: DispatchMode
    route: DispatchMode
    recipe: str
    recipe_arguments: list[str]
    artifact_path: str
    worktree_path: str
    source_revision: str
    source_dirty: bool
    source_digest: str
    studio_name: str | None = None
    studio_machine: str | None = None
    remote_job_id: str | None = None
    remote_slot_index: int | None = None
    started_at: datetime
    finished_at: datetime | None = None
    timings_seconds: dict[str, float] = Field(default_factory=dict)
    artifact_bytes: int | None = None
    status: str = "running"
    failure: str | None = None


class SlotLease(AbstractContextManager["SlotLease"]):
    """Hold one advisory file-lock slot until the render completes."""

    def __init__(self, path: Path, stream: IO[str]) -> None:
        self.path = path
        self._stream = stream

    def __enter__(self) -> SlotLease:
        return self

    def __exit__(self, *exc_info: object) -> None:
        fcntl.flock(self._stream.fileno(), fcntl.LOCK_UN)
        self._stream.close()


def validate_render_recipe(value: str) -> str:
    """Restrict the dispatcher to side-effect-bounded development renders."""
    recipe = validate_recipe(value)
    if not recipe.startswith("render-"):
        raise ValueError(f"render dispatcher requires a render-* recipe: {value!r}")
    return recipe


def acquire_slot(
    lock_dir: Path,
    namespace: str,
    count: int,
    *,
    wait: bool,
) -> SlotLease | None:
    """Acquire one process-shared worker slot, optionally waiting for capacity."""
    lock_dir.mkdir(parents=True, exist_ok=True)
    while True:
        for index in range(count):
            path = lock_dir / f"{namespace}-{index}.lock"
            stream = path.open("a+", encoding="utf-8")
            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                stream.close()
                continue
            stream.seek(0)
            stream.truncate()
            stream.write(f"pid={os.getpid()}\n")
            stream.flush()
            return SlotLease(path, stream)
        if not wait:
            return None
        time.sleep(0.25)


def acquire_auto_slot(
    settings: RenderDispatchSettings,
) -> tuple[DispatchMode, SlotLease]:
    """Wait for whichever bounded local or remote worker becomes available first."""
    while True:
        local = acquire_slot(
            settings.lock_dir, "local", settings.local_slots, wait=False
        )
        if local is not None:
            return DispatchMode.LOCAL, local
        remote = acquire_slot(
            settings.lock_dir, "remote", settings.remote_slots, wait=False
        )
        if remote is not None:
            return DispatchMode.REMOTE, remote
        time.sleep(0.25)


def local_recipe_command(recipe: str, arguments: Sequence[str]) -> tuple[str, ...]:
    """Build the same locked Just invocation used by the remote runner."""
    return (
        "uv",
        "tool",
        "run",
        "--from",
        "rust-just==1.56.0",
        "just",
        validate_render_recipe(recipe),
        *arguments,
    )


def git_output(root: Path, *arguments: str) -> str:
    """Return one stable Git query without shell interpretation."""
    result = subprocess.run(
        ("git", *arguments),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def source_state(root: Path) -> tuple[str, bool, str]:
    """Describe the exact Git-visible source selected for local or remote use."""
    revision = git_output(root, "rev-parse", "HEAD")
    tracked_dirty = subprocess.run(
        ("git", "diff-index", "--quiet", "HEAD", "--"),
        cwd=root,
        check=False,
    ).returncode
    if tracked_dirty not in {0, 1}:
        raise subprocess.CalledProcessError(
            tracked_dirty, ("git", "diff-index", "--quiet", "HEAD", "--")
        )
    untracked = subprocess.run(
        ("git", "ls-files", "--others", "--exclude-standard", "-z"),
        cwd=root,
        check=True,
        capture_output=True,
    ).stdout.split(b"\0")
    visible_paths = git_visible_paths(root)
    visible_names = {path.as_posix() for path in visible_paths}
    untracked_dirty = any(
        os.fsdecode(path) in visible_names for path in untracked if path
    )
    digest = hashlib.sha256()
    digest.update(revision.encode("ascii"))
    digest.update(b"\0")
    for relative_path in visible_paths:
        path = root / relative_path
        digest.update(relative_path.as_posix().encode())
        digest.update(b"\0")
        if path.is_symlink():
            digest.update(os.readlink(path).encode())
        else:
            with path.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
        digest.update(b"\0")
    return revision, tracked_dirty == 1 or untracked_dirty, digest.hexdigest()


def measure(timings: dict[str, float], name: str, operation: Callable[[], T]) -> T:
    """Measure one dispatch stage even when it raises."""
    started = time.monotonic()
    try:
        return operation()
    finally:
        timings[name] = round(time.monotonic() - started, 6)


def artifact_size(root: Path, relative_path: str) -> int | None:
    """Return total local bytes for a produced artifact path."""
    path = root / Path(relative_path)
    if path.is_file():
        return path.stat().st_size
    if path.is_dir():
        return sum(
            candidate.stat().st_size
            for candidate in path.rglob("*")
            if candidate.is_file()
        )
    return None


def run_local(
    root: Path,
    recipe: str,
    arguments: Sequence[str],
    timings: dict[str, float],
) -> None:
    """Execute a render in the selected local worker slot."""
    measure(
        timings,
        "recipe",
        lambda: subprocess.run(
            local_recipe_command(recipe, arguments), cwd=root, check=True
        ),
    )


def ensure_remote_ready(
    studio: LightningStudioSettings,
    authentication: LightningAuthentication,
    timings: dict[str, float],
) -> None:
    """Reuse a running Studio, starting it only when its bootstrap probe fails."""
    ready_command = ssh_command(studio, remote_bootstrap_command(studio))
    ready_started = time.monotonic()
    ready = subprocess.run(ready_command, check=False)
    timings["studio_ready_check"] = round(time.monotonic() - ready_started, 6)
    if ready.returncode == 0:
        return
    measure(
        timings,
        "studio_start",
        lambda: subprocess.run(
            lightning_start_command(studio),
            check=True,
            env=lifecycle_environment(authentication),
        ),
    )
    measure(
        timings,
        "bootstrap_after_start",
        lambda: subprocess.run(ready_command, check=True),
    )


def run_remote(
    root: Path,
    recipe: str,
    arguments: Sequence[str],
    artifact_path: str,
    dispatch_settings: RenderDispatchSettings,
    record: RenderDispatchRecord,
    lease: SlotLease | None = None,
) -> None:
    """Execute and retrieve one isolated render from a bounded CPU Studio slot."""
    remote_lease = lease or acquire_slot(
        dispatch_settings.lock_dir,
        "remote",
        dispatch_settings.remote_slots,
        wait=True,
    )
    if remote_lease is None:
        raise AssertionError("blocking remote slot acquisition returned no lease")
    with remote_lease:
        env_file = local_env_file(root)
        studio = LightningStudioSettings(_env_file=env_file)
        authentication = LightningAuthentication(_env_file=env_file)
        record.studio_name = studio.name
        record.studio_machine = studio.machine
        slot_index = int(remote_lease.path.stem.rsplit("-", maxsplit=1)[1])
        record.remote_slot_index = slot_index
        if dispatch_settings.start_remote:
            ensure_remote_ready(studio, authentication, record.timings_seconds)
        workspace: RemoteJobWorkspace | None = None
        try:
            repository_lease = acquire_slot(
                dispatch_settings.lock_dir, "remote-repository", 1, wait=True
            )
            if repository_lease is None:
                raise AssertionError(
                    "blocking remote repository lock returned no lease"
                )
            with repository_lease:
                workspace = measure(
                    record.timings_seconds,
                    "workspace_prepare",
                    lambda: prepare_remote_job(
                        studio,
                        root,
                        record.run_id,
                        dispatch_settings.remote_job_ttl_seconds,
                    ),
                )
            record.remote_job_id = workspace.job_id
            measure(
                record.timings_seconds,
                "recipe",
                lambda: subprocess.run(
                    ssh_command(
                        studio,
                        remote_job_recipe_command(
                            workspace, recipe, tuple(arguments), slot_index
                        ),
                    ),
                    check=True,
                ),
            )
            measure(
                record.timings_seconds,
                "artifact_pull",
                lambda: pull_remote_job_artifact(
                    studio, workspace, root, artifact_path
                ),
            )
        finally:
            if workspace is not None:
                measure(
                    record.timings_seconds,
                    "workspace_finish",
                    lambda: finish_remote_job(studio, workspace),
                )
            if dispatch_settings.stop_remote_after:
                measure(
                    record.timings_seconds,
                    "studio_stop",
                    lambda: subprocess.run(
                        lightning_stop_command(studio),
                        check=True,
                        env=lifecycle_environment(authentication),
                    ),
                )


def repository_common_root(root: Path) -> Path:
    """Resolve the primary checkout root shared by every linked worktree."""
    common_git_directory = subprocess.run(
        ("git", "rev-parse", "--path-format=absolute", "--git-common-dir"),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return Path(common_git_directory).resolve().parent


def record_directory(root: Path, settings: RenderDispatchSettings) -> Path:
    """Resolve one common record directory unless explicitly overridden."""
    directory = settings.record_dir
    if not directory.is_absolute():
        directory = repository_common_root(root) / directory
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def log_dispatch_event(
    settings: RenderDispatchSettings,
    record: RenderDispatchRecord,
    event_name: str,
) -> None:
    """Append one invocation event without interleaving concurrent writers."""
    lease = acquire_slot(settings.lock_dir, "invocation-log", 1, wait=True)
    if lease is None:
        raise AssertionError(
            "blocking invocation-log lock acquisition returned no lease"
        )
    with lease:
        logger.info(
            event_name,
            **record.model_dump(mode="json", exclude_none=True),
        )


def write_record(directory: Path, record: RenderDispatchRecord) -> Path:
    """Atomically persist one dispatch result in the common record directory."""
    destination = directory / f"{record.run_id}.json"
    temporary = destination.with_suffix(".json.tmp")
    temporary.write_text(record.model_dump_json(indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)
    return destination


def dispatch_render(
    root: Path,
    recipe: str,
    arguments: Sequence[str],
    artifact_path: str,
    settings: RenderDispatchSettings,
) -> RenderDispatchRecord:
    """Route one render to bounded local capacity or serialized cloud overflow."""
    dispatch_started = datetime.now(tz=UTC)
    checked_recipe = validate_render_recipe(recipe)
    checked_artifact = validate_relative_path(artifact_path).as_posix()
    revision, dirty, digest = source_state(root)
    record = RenderDispatchRecord(
        run_id=f"{datetime.now(tz=UTC).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}",
        requested_mode=settings.mode,
        route=settings.mode,
        recipe=checked_recipe,
        recipe_arguments=list(arguments),
        artifact_path=checked_artifact,
        worktree_path=str(root.resolve()),
        source_revision=revision,
        source_dirty=dirty,
        source_digest=digest,
        started_at=dispatch_started,
    )
    directory = record_directory(root, settings)
    configure_logging(directory / INVOCATION_LOG_NAME)
    log_dispatch_event(settings, record, "development.render_dispatch.started")

    worker_lease: SlotLease | None = None
    if settings.mode is DispatchMode.LOCAL:
        worker_lease = acquire_slot(
            settings.lock_dir, "local", settings.local_slots, wait=True
        )
        record.route = DispatchMode.LOCAL
    elif settings.mode is DispatchMode.AUTO:
        record.route, worker_lease = acquire_auto_slot(settings)

    try:
        if record.route is DispatchMode.LOCAL:
            if worker_lease is None:
                raise AssertionError("local route selected without a slot lease")
            with worker_lease:
                run_local(root, checked_recipe, arguments, record.timings_seconds)
        else:
            run_remote(
                root,
                checked_recipe,
                arguments,
                checked_artifact,
                settings,
                record,
                worker_lease,
            )
        record.status = "succeeded"
    except Exception as error:
        record.status = "failed"
        record.failure = f"{type(error).__name__}: {error}"
        raise
    finally:
        record.finished_at = datetime.now(tz=UTC)
        record.timings_seconds["total"] = round(
            (record.finished_at - record.started_at).total_seconds(), 6
        )
        record.artifact_bytes = artifact_size(root, checked_artifact)
        path = write_record(directory, record)
        log_dispatch_event(settings, record, "development.render_dispatch.finished")
        print(f"Render dispatch record: {path}")
    return record


def build_parser() -> argparse.ArgumentParser:
    """Build the non-interactive render dispatch CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe")
    parser.add_argument("--artifact-path", required=True)
    parser.add_argument(
        "--arguments",
        default="",
        help="Shell-style argument string passed to the selected Just recipe.",
    )
    parser.add_argument("--mode", choices=tuple(DispatchMode), default=None)
    parser.add_argument("--local-slots", type=int, choices=(1, 2), default=None)
    parser.add_argument("--remote-slots", type=int, choices=(1, 2), default=None)
    parser.add_argument("--stop-remote-after", action="store_true", default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Load configuration and dispatch one development render."""
    arguments = build_parser().parse_args(argv)
    root = repository_root()
    env_file = local_env_file(root)
    overrides: dict[str, Any] = {}
    if arguments.mode is not None:
        overrides["mode"] = arguments.mode
    if arguments.local_slots is not None:
        overrides["local_slots"] = arguments.local_slots
    if arguments.remote_slots is not None:
        overrides["remote_slots"] = arguments.remote_slots
    if arguments.stop_remote_after is not None:
        overrides["stop_remote_after"] = arguments.stop_remote_after
    settings = RenderDispatchSettings(_env_file=env_file, **overrides)
    dispatch_render(
        root,
        arguments.recipe,
        shlex.split(arguments.arguments),
        arguments.artifact_path,
        settings,
    )
    return 0


def entrypoint(argv: Sequence[str] | None = None) -> int:
    """Translate configuration and execution failures into stable exit codes."""
    try:
        return main(argv)
    except (ValidationError, FileNotFoundError, ValueError) as error:
        print(f"RENDER_DISPATCH_INVALID: {error}", file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as error:
        command = error.cmd[0] if isinstance(error.cmd, (list, tuple)) else error.cmd
        print(
            f"RENDER_DISPATCH_FAILED: command={command!s} exit_code={error.returncode}",
            file=sys.stderr,
        )
        return error.returncode if error.returncode > 0 else 1


if __name__ == "__main__":
    raise SystemExit(entrypoint())
