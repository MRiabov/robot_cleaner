"""Run focused local validation through the shared development job dispatcher."""

from __future__ import annotations

import argparse
import fcntl
import json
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

from robot_cleaner.runtime.telemetry.events import configure_logging
from scripts.development.compute.command_policy import (
    REMOTE_JUST_RECIPES,
)
from scripts.development.compute.command_policy import (
    validate_validation_command as _validate_validation_command,
)
from scripts.development.compute.salad_contracts import SaladJobResult
from scripts.development.compute.salad_source import source_tree_digest
from scripts.development.lightning_studio import (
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
    validate_relative_path,
)
from scripts.development.lightning_worktrees import (
    RemoteJobWorkspace,
    finish_remote_job,
    prepare_remote_job,
)

DEFAULT_LOCK_DIR = Path(tempfile.gettempdir()) / (
    f"robot-cleaner-development-dispatch-{os.getuid()}"
)
DEFAULT_RECORD_DIR = Path("artifacts/development/job-dispatch")
INVOCATION_LOG_NAME = "invocations.jsonl"
logger = structlog.get_logger(__name__)
T = TypeVar("T")
REMOTE_READY_ATTEMPTS = 4
REMOTE_READY_RETRY_DELAY_SECONDS = 2.0


class DispatchMode(StrEnum):
    """Supported development job routing policies."""

    AUTO = "auto"
    LOCAL = "local"
    REMOTE = "remote"


class RemoteProvider(StrEnum):
    """Remote execution provider selected by the repository policy."""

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
    source_ref: str | None = None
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
    provider: RemoteProvider = RemoteProvider.SALAD
    local_slots: int = Field(default=1, ge=1, le=2)
    lock_dir: Path = DEFAULT_LOCK_DIR
    record_dir: Path = DEFAULT_RECORD_DIR


class ValidationDispatchRecord(DispatchRecord):
    """Machine-readable evidence for one focused local validation command."""

    schema_version: str = "validation-dispatch-v1"
    command: list[str]
    artifact_path: str | None = None
    requested_mode: DispatchMode
    route: DispatchMode
    remote_provider: RemoteProvider = RemoteProvider.SALAD
    remote_job_id: str | None = None
    remote_slot_index: int | None = None
    studio_name: str | None = None
    studio_machine: str | None = None
    salad_result: SaladJobResult | None = None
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


def validate_validation_command(command: Sequence[str]) -> tuple[str, ...]:
    """Keep broad raw pytest targets out of the developer-facing wrapper."""
    checked = _validate_validation_command(command)
    if "pytest" in checked:
        pytest_index = checked.index("pytest")
        if any(
            value.rstrip("/")
            in {"tests", "tests/general", "tests/genesis", "tests/rendering"}
            for value in checked[pytest_index + 1 :]
        ):
            raise ValueError("complete pytest tiers require an allowlisted Just recipe")
    return checked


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


def ensure_remote_ready(
    studio: LightningStudioSettings,
    authentication: LightningAuthentication,
    timings: dict[str, float],
    lock_dir: Path,
    lifecycle_namespace: str = "remote-lifecycle",
) -> None:
    """Retain the explicit Lightning fallback's serialized readiness contract."""
    lifecycle_lease = measure(
        timings,
        "studio_lifecycle_wait",
        lambda: acquire_slot(lock_dir, lifecycle_namespace, 1, wait=True),
    )
    if lifecycle_lease is None:
        raise AssertionError("blocking Studio lifecycle lock returned no lease")
    with lifecycle_lease:
        ready_command = ssh_command(studio, remote_bootstrap_command(studio))
        ready_started = time.monotonic()
        ready = subprocess.run(ready_command, check=False)
        timings["studio_ready_check"] = round(time.monotonic() - ready_started, 6)
        if ready.returncode == 0:
            return
        start = measure(
            timings,
            "studio_start",
            lambda: subprocess.run(
                lightning_start_command(studio),
                check=False,
                env=lifecycle_environment(authentication),
            ),
        )
        bootstrap_started = time.monotonic()
        for attempt in range(REMOTE_READY_ATTEMPTS):
            if attempt:
                time.sleep(REMOTE_READY_RETRY_DELAY_SECONDS)
            ready = subprocess.run(ready_command, check=False)
            if ready.returncode == 0:
                timings["bootstrap_after_start"] = round(
                    time.monotonic() - bootstrap_started, 6
                )
                return
        timings["bootstrap_after_start"] = round(
            time.monotonic() - bootstrap_started, 6
        )
        failed = start if start.returncode != 0 else ready
        raise subprocess.CalledProcessError(failed.returncode, failed.args)


def stop_remote_when_idle(
    studio: LightningStudioSettings,
    authentication: LightningAuthentication,
    timings: dict[str, float],
    lock_dir: Path,
    lifecycle_namespace: str = "remote-lifecycle",
) -> None:
    """Stop an explicitly selected fallback Studio under its lifecycle lock."""
    lifecycle_lease = acquire_slot(lock_dir, lifecycle_namespace, 1, wait=True)
    if lifecycle_lease is None:
        raise AssertionError("blocking Studio lifecycle lock returned no lease")
    with lifecycle_lease:
        measure(
            timings,
            "studio_stop",
            lambda: subprocess.run(
                lightning_stop_command(studio),
                check=True,
                env=lifecycle_environment(authentication),
            ),
        )


def select_remote_studio(
    root: Path, slot_index: int, remote_slots: int
) -> LightningStudioSettings:
    """Map a manual-fallback slot to one configured Lightning Studio."""
    env_file = local_env_file(root)
    primary = LightningStudioSettings(_env_file=env_file)
    if remote_slots == 1 and slot_index == 0:
        return primary
    raw = ""
    if env_file is not None and env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, separator, value = line.partition("=")
            if separator and key.strip() == "LIGHTNING_CI_STUDIOS":
                raw = value.strip()
                break
    try:
        studios = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ValueError(
            "multiple remote slots require LIGHTNING_CI_STUDIOS with one "
            "independent Studio per slot"
        ) from error
    if not isinstance(studios, list) or remote_slots > len(studios):
        count = len(studios) if isinstance(studios, list) else 0
        raise ValueError(
            f"requested {remote_slots} remote slots but LIGHTNING_CI_STUDIOS "
            f"contains {count} Studios"
        )
    selected = studios[slot_index]
    if not isinstance(selected, dict):
        raise ValueError("LIGHTNING_CI_STUDIOS entry must be an object")
    name = str(selected.get("name", ""))
    ssh = LightningStudioSettings.require_ssh_target(str(selected.get("ssh", "")))
    if not name:
        raise ValueError("LIGHTNING_CI_STUDIOS name must not be blank")
    return primary.model_copy(update={"name": name, "ssh": ssh})


def prepare_consistent_remote_job(
    studio: LightningStudioSettings,
    root: Path,
    record: DispatchRecord,
    ttl_seconds: int,
) -> RemoteJobWorkspace:
    """Preserve the manual fallback's source-change capture invariant."""
    before = source_state(root)
    record.source_revision, record.source_dirty, record.source_digest = before[:3]
    workspace = prepare_remote_job(studio, root, record.run_id, ttl_seconds)
    after = source_state(root)
    if after != before:
        finish_remote_job(studio, workspace)
        raise RuntimeError("DEVELOPMENT_DISPATCH_SOURCE_CHANGED_DURING_CAPTURE")
    return workspace


def remote_validation_command(command: Sequence[str]) -> tuple[str, ...]:
    """Build the legacy fallback command without synchronizing dependencies."""
    checked = tuple(command)
    if checked[0] != "just":
        return checked
    recipes = {
        "ci": ("lint", "file-size", "test"),
        "ci-quality": ("lint", "file-size"),
    }.get(checked[1], (checked[1],))
    return (
        "uv",
        "tool",
        "run",
        "--from",
        "rust-just==1.56.0",
        "just",
        *recipes,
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
    """Describe a fetchable Git base plus an optional local-change overlay."""
    head = git_output(root, "rev-parse", "HEAD")
    upstream = subprocess.run(
        ("git", "rev-parse", "--verify", "@{upstream}"),
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if upstream.returncode == 0:
        revision = upstream.stdout.strip()
    else:
        remote_main = subprocess.run(
            ("git", "rev-parse", "--verify", "origin/main"),
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
        )
        if remote_main.returncode == 0:
            revision = git_output(root, "merge-base", "HEAD", "origin/main")
        else:
            revision = head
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
    dirty = head != revision or tracked_dirty == 1 or untracked_dirty
    return revision, dirty, source_tree_digest(root, revision)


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
    from scripts.development.compute.test_planner import collect_pytest_nodes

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
    """Execute through Salad's private native queue."""
    from scripts.development.compute.salad_dispatch import submit_salad_job

    _, job_id, result = submit_salad_job(
        root=root,
        command=command,
        source_revision=record.source_revision,
        source_dirty=record.source_dirty,
        source_digest=record.source_digest,
        source_ref=record.source_ref,
        artifact_paths=((record.artifact_path,) if record.artifact_path else ()),
    )
    record.remote_job_id = job_id
    if isinstance(result, SaladJobResult):
        record.salad_result = result


def dispatch_validation(
    root: Path,
    command: Sequence[str],
    settings: ValidationDispatchSettings,
    *,
    artifact_path: str | None = None,
) -> ValidationDispatchRecord:
    """Run one focused command through shared local capacity and telemetry."""
    checked_command = validate_validation_command(command)
    checked_artifact = (
        validate_relative_path(artifact_path).as_posix() if artifact_path else None
    )
    started_at = datetime.now(tz=UTC)
    revision, dirty, digest = source_state(root)
    source_ref = None
    record = ValidationDispatchRecord(
        run_id=f"{started_at.strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}",
        job_kind="validation",
        command=list(checked_command),
        artifact_path=checked_artifact,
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
        source_ref=source_ref,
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
    parser.add_argument(
        "--artifact-path",
        help="Safe repository-relative file or directory restored from a remote job.",
    )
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
        if arguments.mode is None and not arguments.local_only:
            overrides["mode"] = DispatchMode.REMOTE
    if arguments.local_only:
        overrides["mode"] = DispatchMode.LOCAL
        overrides["local_slots"] = 1
    if arguments.remote:
        overrides["mode"] = DispatchMode.REMOTE
    settings = ValidationDispatchSettings(_env_file=env_file, **overrides)
    dispatch_validation(
        root,
        shlex.split(arguments.arguments),
        settings,
        artifact_path=arguments.artifact_path,
    )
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
