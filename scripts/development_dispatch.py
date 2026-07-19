"""Run focused local validation through the shared development job dispatcher."""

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
from typing import IO, Any, Protocol, TypeVar

import structlog
from pydantic import BaseModel, Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from robot_cleaner.telemetry.logger import configure_logging
from scripts.lightning_studio import (
    git_visible_paths,
    local_env_file,
    repository_root,
)

DEFAULT_LOCK_DIR = Path(tempfile.gettempdir()) / (
    f"robot-cleaner-development-dispatch-{os.getuid()}"
)
DEFAULT_RECORD_DIR = Path("artifacts/development/job-dispatch")
INVOCATION_LOG_NAME = "invocations.jsonl"
LOCAL_JUST_RECIPES = frozenset({"check", "lint", "file-size"})
REMOTE_JUST_RECIPES = frozenset(
    {
        "ci",
        "ci-quality",
        "test",
        "test-general",
        "test-genesis",
        "test-genesis-qualification",
        "test-rendering",
    }
)
BROAD_PYTEST_TARGETS = frozenset(
    {"tests", "tests/general", "tests/genesis", "tests/rendering"}
)
logger = structlog.get_logger(__name__)
T = TypeVar("T")


class DispatchMode(StrEnum):
    """Supported development job routing policies."""

    AUTO = "auto"
    LOCAL = "local"
    REMOTE = "remote"


class RemoteProvider(StrEnum):
    """Explicit remote providers; Salad never becomes an implicit default."""

    GITHUB = "github"
    SALAD = "salad"


class DispatchStorageSettings(Protocol):
    """Storage and capacity fields shared by every dispatch profile."""

    lock_dir: Path
    record_dir: Path


class DispatchRecord(BaseModel):
    """Provenance and lifecycle fields shared by every development job."""

    run_id: str
    job_kind: str
    worktree_path: str
    source_revision: str
    source_dirty: bool
    source_digest: str
    started_at: datetime
    finished_at: datetime | None = None
    timings_seconds: dict[str, float] = Field(default_factory=dict)
    status: str = "running"
    failure: str | None = None


class ValidationDispatchSettings(BaseSettings):
    """Local capacity and persistence controls for focused validation."""

    model_config = SettingsConfigDict(
        env_prefix="DEVELOPMENT_DISPATCH_",
        extra="ignore",
    )

    mode: DispatchMode = DispatchMode.AUTO
    provider: RemoteProvider = RemoteProvider.GITHUB
    local_slots: int = Field(default=1, ge=1, le=2)
    lock_dir: Path = DEFAULT_LOCK_DIR
    record_dir: Path = DEFAULT_RECORD_DIR


class ValidationDispatchRecord(DispatchRecord):
    """Machine-readable evidence for one focused local validation command."""

    schema_version: str = "validation-dispatch-v1"
    command: list[str]
    requested_mode: DispatchMode
    route: DispatchMode
    remote_provider: RemoteProvider = RemoteProvider.GITHUB
    remote_job_id: str | None = None
    github_run_id: int | None = None
    exit_code: int | None = None


class SlotLease(AbstractContextManager["SlotLease"]):
    """Hold one advisory file-lock slot until a development job completes."""

    def __init__(self, path: Path, stream: IO[str]) -> None:
        self.path = path
        self._stream = stream

    def __enter__(self) -> SlotLease:
        return self

    def __exit__(self, *exc_info: object) -> None:
        fcntl.flock(self._stream.fileno(), fcntl.LOCK_UN)
        self._stream.close()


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


def measure(timings: dict[str, float], name: str, operation: Callable[[], T]) -> T:
    """Measure one dispatch stage even when it raises."""
    started = time.monotonic()
    try:
        return operation()
    finally:
        timings[name] = round(time.monotonic() - started, 6)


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
    """Describe the exact Git-visible source selected for a development job."""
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


def repository_common_root(root: Path) -> Path:
    """Resolve the primary checkout root shared by every linked worktree."""
    common_git_directory = git_output(
        root, "rev-parse", "--path-format=absolute", "--git-common-dir"
    )
    return Path(common_git_directory).resolve().parent


def record_directory(root: Path, settings: DispatchStorageSettings) -> Path:
    """Resolve one common record directory unless explicitly overridden."""
    directory = settings.record_dir
    if not directory.is_absolute():
        directory = repository_common_root(root) / directory
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def configure_dispatch_logging(directory: Path) -> None:
    """Configure the common append-only structured invocation sink."""
    configure_logging(directory / INVOCATION_LOG_NAME)


def log_dispatch_event(
    settings: DispatchStorageSettings,
    record: DispatchRecord,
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


def write_record(directory: Path, record: DispatchRecord) -> Path:
    """Atomically persist one result in the common record directory."""
    destination = directory / f"{record.run_id}.json"
    temporary = destination.with_suffix(".json.tmp")
    temporary.write_text(record.model_dump_json(indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)
    return destination


def validate_validation_command(command: Sequence[str]) -> tuple[str, ...]:
    """Allow known validation recipes and shell-free focused pytest commands."""
    checked = tuple(command)
    if not checked:
        raise ValueError("provide a validation command")
    if checked[0] == "just":
        if len(checked) == 2 and (
            checked[1] in (LOCAL_JUST_RECIPES | REMOTE_JUST_RECIPES)
            or checked[1].startswith("ml-cpu-")
        ):
            return checked
        raise ValueError(
            "validation command is not an allowlisted Just check or test recipe"
        )
    if checked[:2] == ("uv", "run") and "pytest" in checked:
        pytest_index = checked.index("pytest")
        if any(
            value not in {"--locked", "--no-sync"} for value in checked[2:pytest_index]
        ):
            raise ValueError("focused pytest validation uses only locked uv run")
        arguments = checked[pytest_index + 1 :]
        broad_target = next(
            (value for value in arguments if value.rstrip("/") in BROAD_PYTEST_TARGETS),
            None,
        )
        if broad_target is not None and broad_target.rstrip("/") == "tests":
            raise ValueError(
                "the cross-tier tests root is ambiguous; select general or Genesis"
            )
        if broad_target is not None:
            return checked
        targets = tuple(
            value
            for value in arguments
            if value.split("::", maxsplit=1)[0].startswith("tests/")
            and value.split("::", maxsplit=1)[0].endswith(".py")
        )
        if not targets:
            raise ValueError(
                "focused pytest validation requires an explicit test file or node"
            )
        return checked
    raise ValueError(
        "validation requires an allowlisted Just recipe or focused uv pytest command"
    )


def command_requires_remote(command: Sequence[str]) -> bool:
    """Return whether repository policy assigns this complete tier to cloud CPU."""
    if len(command) == 2 and command[0] == "just":
        return command[1] in REMOTE_JUST_RECIPES or command[1].startswith("ml-cpu-")
    return (
        any(
            value.rstrip("/") in {"tests/general", "tests/genesis", "tests/rendering"}
            or value.startswith(("tests/genesis/", "tests/rendering/"))
            for value in command
        )
        or sum(value.startswith("tests/") for value in command) > 100
    )


def selection_requires_remote(root: Path, command: Sequence[str]) -> bool:
    """Route selections over 100 collected neutral nodes off the laptop."""
    if command_requires_remote(command):
        return True
    checked = tuple(command)
    if "pytest" not in checked:
        return False
    targets = tuple(
        value
        for value in checked[checked.index("pytest") + 1 :]
        if value.startswith("tests/general/")
        and value.endswith(".py")
        and "::" not in value
    )
    if not targets:
        return False
    from scripts.developer_compute.test_planner import collect_pytest_nodes

    return len(collect_pytest_nodes(root, targets)) > 100


def validation_environment(root: Path) -> dict[str, str]:
    """Select this worktree's source without mutating the shared environment."""
    environment = os.environ.copy()
    existing_pythonpath = environment.get("PYTHONPATH")
    source_paths = os.pathsep.join((str(root / "src"), str(root)))
    environment["PYTHONPATH"] = (
        os.pathsep.join((source_paths, existing_pythonpath))
        if existing_pythonpath
        else source_paths
    )
    environment["UV_NO_SYNC"] = "1"
    return environment


def run_remote_validation(
    root: Path,
    command: Sequence[str],
    settings: ValidationDispatchSettings,
    record: ValidationDispatchRecord,
) -> None:
    """Execute through the explicitly selected remote provider."""
    if settings.provider is RemoteProvider.SALAD:
        from scripts.developer_compute.salad_dispatch import submit_salad_job

        _, job_id, _ = submit_salad_job(
            root=root,
            command=command,
            source_revision=record.source_revision,
            source_dirty=record.source_dirty,
            source_digest=record.source_digest,
        )
        record.remote_job_id = job_id
        return
    from scripts.developer_compute.remote_dispatch import submit_remote_job

    branch = git_output(root, "branch", "--show-current") or record.source_revision
    _, run_id, _ = submit_remote_job(
        root=root,
        command=command,
        source_revision=record.source_revision,
        source_dirty=record.source_dirty,
        source_digest=record.source_digest,
        workflow_ref=branch,
    )
    record.github_run_id = run_id
    record.remote_job_id = str(run_id)


def dispatch_validation(
    root: Path,
    command: Sequence[str],
    settings: ValidationDispatchSettings,
) -> ValidationDispatchRecord:
    """Run one focused command through shared local capacity and telemetry."""
    checked_command = validate_validation_command(command)
    started_at = datetime.now(tz=UTC)
    revision, dirty, digest = source_state(root)
    record = ValidationDispatchRecord(
        run_id=f"{started_at.strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}",
        job_kind="validation",
        command=list(checked_command),
        requested_mode=settings.mode,
        remote_provider=settings.provider,
        route=(
            DispatchMode.REMOTE
            if settings.mode is not DispatchMode.LOCAL
            and (
                settings.mode is DispatchMode.REMOTE
                or selection_requires_remote(root, checked_command)
            )
            else DispatchMode.LOCAL
        ),
        worktree_path=str(root.resolve()),
        source_revision=revision,
        source_dirty=dirty,
        source_digest=digest,
        started_at=started_at,
    )
    directory = record_directory(root, settings)
    configure_dispatch_logging(directory)
    log_dispatch_event(settings, record, "development.validation_dispatch.started")
    try:
        if record.route is DispatchMode.REMOTE:
            run_remote_validation(root, checked_command, settings, record)
        else:
            lease = acquire_slot(
                settings.lock_dir, "local", settings.local_slots, wait=True
            )
            if lease is None:
                raise AssertionError(
                    "blocking local slot acquisition returned no lease"
                )
            with lease:
                measure(
                    record.timings_seconds,
                    "command",
                    lambda: subprocess.run(
                        checked_command,
                        cwd=root,
                        env=validation_environment(root),
                        check=True,
                    ),
                )
        record.exit_code = 0
        record.status = "succeeded"
    except Exception as error:
        if isinstance(error, subprocess.CalledProcessError):
            record.exit_code = error.returncode
        record.status = "failed"
        record.failure = f"{type(error).__name__}: {error}"
        raise
    finally:
        record.finished_at = datetime.now(tz=UTC)
        record.timings_seconds["total"] = round(
            (record.finished_at - record.started_at).total_seconds(), 6
        )
        path = write_record(directory, record)
        log_dispatch_event(settings, record, "development.validation_dispatch.finished")
        print(f"Development dispatch record: {path}")
    return record


def build_parser() -> argparse.ArgumentParser:
    """Build the non-interactive local validation CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--arguments",
        required=True,
        help="Shell-style focused command parsed without invoking a shell.",
    )
    parser.add_argument("--local-slots", type=int, choices=(1, 2), default=None)
    parser.add_argument("--mode", choices=tuple(DispatchMode), default=None)
    parser.add_argument("--provider", choices=tuple(RemoteProvider), default=None)
    routing = parser.add_mutually_exclusive_group()
    routing.add_argument("--local-only", action="store_true")
    routing.add_argument("--remote", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Load configuration and dispatch one focused local validation."""
    arguments = build_parser().parse_args(argv)
    root = repository_root()
    env_file = local_env_file(root)
    overrides: dict[str, Any] = {}
    if arguments.local_slots is not None:
        overrides["local_slots"] = arguments.local_slots
    if arguments.mode is not None:
        overrides["mode"] = arguments.mode
    if arguments.provider is not None:
        overrides["provider"] = arguments.provider
    if arguments.local_only:
        overrides["mode"] = DispatchMode.LOCAL
        overrides["local_slots"] = 1
    if arguments.remote:
        overrides["mode"] = DispatchMode.REMOTE
    settings = ValidationDispatchSettings(_env_file=env_file, **overrides)
    dispatch_validation(root, shlex.split(arguments.arguments), settings)
    return 0


def entrypoint(argv: Sequence[str] | None = None) -> int:
    """Translate invalid or failed validations into stable exit codes."""
    try:
        return main(argv)
    except (ValidationError, FileNotFoundError, ValueError) as error:
        print(f"DEVELOPMENT_DISPATCH_INVALID: {error}", file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as error:
        command = error.cmd[0] if isinstance(error.cmd, (list, tuple)) else error.cmd
        print(
            f"DEVELOPMENT_DISPATCH_FAILED: command={command!s} "
            f"exit_code={error.returncode}",
            file=sys.stderr,
        )
        return error.returncode if error.returncode > 0 else 1


if __name__ == "__main__":
    raise SystemExit(entrypoint())
