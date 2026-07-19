"""Dispatch development render recipes between bounded local and remote CPU workers."""

from __future__ import annotations

import argparse
import hashlib
import shlex
import subprocess
import sys
import time
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import Field, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from scripts.development_dispatch import (
    DEFAULT_LOCK_DIR,
    DEFAULT_RECORD_DIR,
    DispatchMode,
    DispatchRecord,
    RemoteBackend,
    SlotLease,
    acquire_slot,
    configure_dispatch_logging,
    ensure_remote_ready,
    git_output,
    log_dispatch_event,
    measure,
    prepare_consistent_remote_job,
    record_directory,
    select_remote_studio,
    source_state,
    stop_remote_when_idle,
    write_record,
)
from scripts.lightning_studio import (
    LightningAuthentication,
    local_env_file,
    repository_root,
    ssh_command,
    validate_recipe,
    validate_relative_path,
)
from scripts.lightning_worktrees import (
    RemoteJobWorkspace,
    finish_remote_job,
    pull_remote_job_artifact,
    remote_job_recipe_command,
)


class RenderDispatchSettings(BaseSettings):
    """Local-only controls for render concurrency and Studio lifecycle."""

    model_config = SettingsConfigDict(
        env_prefix="RENDER_DISPATCH_",
        extra="ignore",
    )

    mode: DispatchMode = DispatchMode.AUTO
    local_slots: int = Field(default=1, ge=1, le=2)
    remote_slots: int = Field(default=4, ge=1, le=4)
    remote_job_ttl_seconds: int = Field(default=86_400, ge=3_600, le=604_800)
    lock_dir: Path = DEFAULT_LOCK_DIR
    record_dir: Path = DEFAULT_RECORD_DIR
    start_remote: bool = True
    stop_remote_after: bool = False
    remote_backend: RemoteBackend = RemoteBackend.SHARED

    @model_validator(mode="after")
    def require_exclusive_remote_stop(self) -> RenderDispatchSettings:
        """Prevent one concurrent request from stopping another request's Studio."""
        if self.stop_remote_after and self.remote_slots != 1:
            raise ValueError("stop_remote_after requires remote_slots=1")
        return self


class RenderDispatchRecord(DispatchRecord):
    """Machine-readable evidence for one development render dispatch."""

    schema_version: str = "render-dispatch-v1"
    requested_mode: DispatchMode
    route: DispatchMode
    recipe: str
    recipe_arguments: list[str]
    artifact_path: str
    studio_name: str | None = None
    studio_machine: str | None = None
    remote_job_id: str | None = None
    remote_slot_index: int | None = None
    artifact_bytes: int | None = None
    remote_backend: RemoteBackend | None = None
    github_run_id: int | None = None


def validate_render_recipe(value: str) -> str:
    """Restrict the dispatcher to side-effect-bounded development renders."""
    recipe = validate_recipe(value)
    if not recipe.startswith("render-"):
        raise ValueError(f"render dispatcher requires a render-* recipe: {value!r}")
    return recipe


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


def artifact_lock_namespace(root: Path, relative_path: str) -> str:
    """Return a stable lock namespace for one checkout-local artifact target."""
    identity = f"{root.resolve()}\0{relative_path}".encode()
    return f"artifact-{hashlib.sha256(identity).hexdigest()[:16]}"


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


def run_remote(
    root: Path,
    recipe: str,
    arguments: Sequence[str],
    artifact_path: str,
    dispatch_settings: RenderDispatchSettings,
    record: RenderDispatchRecord,
    lease: SlotLease | None = None,
) -> None:
    """Execute in the shared pool or explicit Lightning fallback."""
    record.remote_backend = dispatch_settings.remote_backend
    if dispatch_settings.remote_backend is RemoteBackend.SHARED:
        from scripts.developer_compute.remote_dispatch import submit_remote_job

        branch = git_output(root, "branch", "--show-current") or record.source_revision
        _, run_id, _ = submit_remote_job(
            root=root,
            command=local_recipe_command(recipe, arguments),
            source_revision=record.source_revision,
            source_dirty=record.source_dirty,
            source_digest=record.source_digest,
            workflow_ref=branch,
            artifact_paths=(artifact_path,),
        )
        record.github_run_id = run_id
        record.remote_job_id = str(run_id)
        return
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
        slot_index = int(remote_lease.path.stem.rsplit("-", maxsplit=1)[1])
        studio = select_remote_studio(root, slot_index, dispatch_settings.remote_slots)
        authentication = LightningAuthentication(_env_file=env_file)
        record.studio_name = studio.name
        record.studio_machine = studio.machine
        record.remote_slot_index = slot_index
        if dispatch_settings.start_remote:
            ensure_remote_ready(
                studio,
                authentication,
                record.timings_seconds,
                dispatch_settings.lock_dir,
                f"remote-lifecycle-{slot_index}",
            )
        workspace: RemoteJobWorkspace | None = None
        try:
            repository_lease = acquire_slot(
                dispatch_settings.lock_dir,
                f"remote-repository-{slot_index}",
                1,
                wait=True,
            )
            if repository_lease is None:
                raise AssertionError(
                    "blocking remote repository lock returned no lease"
                )
            with repository_lease:
                workspace = measure(
                    record.timings_seconds,
                    "workspace_prepare",
                    lambda: prepare_consistent_remote_job(
                        studio,
                        root,
                        record,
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
                            workspace, recipe, tuple(arguments), 0
                        ),
                    ),
                    check=True,
                ),
            )
            artifact_lease = acquire_slot(
                dispatch_settings.lock_dir,
                artifact_lock_namespace(root, artifact_path),
                1,
                wait=True,
            )
            if artifact_lease is None:
                raise AssertionError("blocking artifact lock returned no lease")
            with artifact_lease:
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
                stop_remote_when_idle(
                    studio,
                    authentication,
                    record.timings_seconds,
                    dispatch_settings.lock_dir,
                    f"remote-lifecycle-{slot_index}",
                )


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
        job_kind="render",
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
    configure_dispatch_logging(directory)
    log_dispatch_event(settings, record, "development.render_dispatch.started")

    worker_lease: SlotLease | None = None
    if settings.mode is DispatchMode.LOCAL:
        worker_lease = acquire_slot(
            settings.lock_dir, "local", settings.local_slots, wait=True
        )
        record.route = DispatchMode.LOCAL
    elif settings.mode is DispatchMode.AUTO:
        record.route = DispatchMode.REMOTE

    try:
        if record.route is DispatchMode.LOCAL:
            if worker_lease is None:
                raise AssertionError("local route selected without a slot lease")
            with worker_lease:
                artifact_lease = acquire_slot(
                    settings.lock_dir,
                    artifact_lock_namespace(root, checked_artifact),
                    1,
                    wait=True,
                )
                if artifact_lease is None:
                    raise AssertionError("blocking artifact lock returned no lease")
                with artifact_lease:
                    run_local(
                        root,
                        checked_recipe,
                        arguments,
                        record.timings_seconds,
                    )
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
    parser.add_argument("--remote-slots", type=int, choices=(1, 2, 3, 4), default=None)
    parser.add_argument("--remote-backend", choices=tuple(RemoteBackend), default=None)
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
    if arguments.remote_backend is not None:
        overrides["remote_backend"] = arguments.remote_backend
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
