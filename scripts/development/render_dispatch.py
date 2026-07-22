"""Dispatch development render recipes between bounded local and remote CPU workers."""

from __future__ import annotations

import argparse
import hashlib
import os
import shlex
import subprocess
import sys
import time
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import Field, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from scripts.development.compute.salad_contracts import SaladJobResult
from scripts.development.development_dispatch import (
    DEFAULT_LOCK_DIR,
    DEFAULT_RECORD_DIR,
    DispatchMode,
    DispatchRecord,
    RemoteProvider,
    SlotLease,
    acquire_slot,
    configure_dispatch_logging,
    ensure_remote_ready,
    log_dispatch_event,
    measure,
    record_directory,
    source_state,
    write_record,
)
from scripts.development.lightning_studio import (
    local_env_file,
    repository_root,
    validate_recipe,
    validate_relative_path,
)

__all__ = ("ensure_remote_ready",)


class RenderDispatchSettings(BaseSettings):
    """Local-only controls for render concurrency and Studio lifecycle."""

    model_config = SettingsConfigDict(
        env_prefix="RENDER_DISPATCH_",
        extra="ignore",
    )

    mode: DispatchMode = DispatchMode.AUTO
    provider: RemoteProvider = RemoteProvider.SALAD
    local_slots: int = Field(default=1, ge=1, le=2)
    remote_slots: int = Field(default=4, ge=1, le=4)
    stop_remote_after: bool = False
    lock_dir: Path = DEFAULT_LOCK_DIR
    record_dir: Path = DEFAULT_RECORD_DIR

    @model_validator(mode="after")
    def require_exclusive_remote_stop(self) -> RenderDispatchSettings:
        """Retain safe bounds for the documented manual fallback."""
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
    remote_job_id: str | None = None
    artifact_bytes: int | None = None
    remote_provider: RemoteProvider = RemoteProvider.SALAD
    salad_result: SaladJobResult | None = None


def validate_render_recipe(value: str) -> str:
    """Restrict the dispatcher to side-effect-bounded development renders."""
    recipe = validate_recipe(value)
    if not recipe.startswith("render-"):
        raise ValueError(f"render dispatcher requires a render-* recipe: {value!r}")
    return recipe


def acquire_auto_slot(
    settings: RenderDispatchSettings,
) -> tuple[DispatchMode, SlotLease]:
    """Retain the bounded local/fallback capacity arbitration contract."""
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


def remote_recipe_command(recipe: str, arguments: Sequence[str]) -> tuple[str, ...]:
    """Use the baked Just binary on Salad rather than installing a tool per job."""
    return ("just", validate_render_recipe(recipe), *arguments)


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


_DESKTOP_SESSION_VARIABLES = (
    "DISPLAY",
    "XAUTHORITY",
    "WAYLAND_DISPLAY",
    "XDG_RUNTIME_DIR",
)


def local_render_environment(
    base_environment: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Recover a graphical user session omitted from the agent environment.

    Desktop launchers can start Codex without exporting the nested compositor's
    Xwayland variables. The user systemd manager retains the canonical session
    environment, so fill only missing values from it. Explicit caller values
    always win, and failure to discover a desktop remains a valid headless
    configuration.
    """
    environment = dict(os.environ if base_environment is None else base_environment)
    if environment.get("DISPLAY") and environment.get("XAUTHORITY"):
        return environment

    runtime_dir = environment.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    query_environment = dict(environment)
    query_environment.setdefault("XDG_RUNTIME_DIR", runtime_dir)
    query_environment.setdefault(
        "DBUS_SESSION_BUS_ADDRESS", f"unix:path={runtime_dir}/bus"
    )
    try:
        result = subprocess.run(
            ("systemctl", "--user", "show-environment"),
            check=True,
            capture_output=True,
            text=True,
            timeout=2.0,
            env=query_environment,
        )
    except (
        FileNotFoundError,
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
    ):
        return environment

    discovered = dict(
        line.split("=", maxsplit=1)
        for line in result.stdout.splitlines()
        if "=" in line
    )
    for name in _DESKTOP_SESSION_VARIABLES:
        value = discovered.get(name)
        if value and not environment.get(name):
            environment[name] = value
    if not environment.get("DBUS_SESSION_BUS_ADDRESS"):
        environment["DBUS_SESSION_BUS_ADDRESS"] = query_environment[
            "DBUS_SESSION_BUS_ADDRESS"
        ]
    return environment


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
            local_recipe_command(recipe, arguments),
            cwd=root,
            check=True,
            env=local_render_environment(),
        ),
    )


def run_remote(
    root: Path,
    recipe: str,
    arguments: Sequence[str],
    artifact_path: str,
    settings: RenderDispatchSettings | RenderDispatchRecord,
    record: RenderDispatchRecord | RemoteProvider,
    lease: SlotLease | None = None,
) -> None:
    """Execute through Salad and restore the requested artifact."""
    command = remote_recipe_command(recipe, arguments)
    if isinstance(settings, RenderDispatchRecord):
        selected_record = settings
        provider = record
    else:
        selected_record = record
        provider = settings.provider
    if not isinstance(selected_record, RenderDispatchRecord):
        raise TypeError("RENDER_DISPATCH_RECORD_REQUIRED")
    if provider is not RemoteProvider.SALAD:
        raise ValueError("RENDER_PROVIDER_UNSUPPORTED")
    from scripts.development.compute.github_dispatch import dispatch

    try:
        job_id = dispatch(
            root=root,
            request_id=selected_record.run_id,
            command=command,
            source_revision=selected_record.source_revision,
            source_dirty=selected_record.source_dirty,
            source_digest=selected_record.source_digest,
            artifact_path=artifact_path,
        )
        selected_record.remote_job_id = str(job_id)
    finally:
        if lease is not None:
            lease.__exit__()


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
    source_ref = None
    record = RenderDispatchRecord(
        run_id=f"{datetime.now(tz=UTC).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}",
        job_kind="render",
        requested_mode=settings.mode,
        remote_provider=settings.provider,
        route=settings.mode,
        recipe=checked_recipe,
        recipe_arguments=list(arguments),
        artifact_path=checked_artifact,
        worktree_path=str(root.resolve()),
        source_revision=revision,
        source_ref=source_ref,
        source_dirty=dirty,
        source_digest=digest,
        started_at=dispatch_started,
    )
    directory = record_directory(root, settings)
    configure_dispatch_logging(directory)
    log_dispatch_event(settings, record, "development.render_dispatch.started")

    worker_lease = None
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
    parser.add_argument("--provider", choices=tuple(RemoteProvider), default=None)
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
    if arguments.provider is not None:
        overrides["provider"] = arguments.provider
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
