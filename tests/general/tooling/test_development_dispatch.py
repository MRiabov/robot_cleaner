from __future__ import annotations

import json
import subprocess
import threading
import time
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import pytest
import structlog

from scripts.development import development_dispatch
from scripts.development.compute import salad_dispatch
from scripts.development.development_dispatch import (
    DispatchMode,
    DispatchRecord,
    ValidationDispatchSettings,
    command_requires_remote,
    dispatch_validation,
    ensure_remote_ready,
    prepare_consistent_remote_job,
    remote_validation_command,
    select_remote_studio,
    stop_remote_when_idle,
    validate_validation_command,
)
from scripts.development.lightning_studio import (
    LightningAuthentication,
    LightningStudioSettings,
)
from scripts.development.lightning_worktrees import RemoteJobWorkspace
from scripts.development.render_dispatch import RenderDispatchSettings


@pytest.fixture(autouse=True)
def reset_structlog_after_test() -> None:
    """Keep the process-global structured sink isolated between tests."""
    yield
    structlog.reset_defaults()


def settings(tmp_path: Path) -> ValidationDispatchSettings:
    return ValidationDispatchSettings(
        lock_dir=tmp_path / "locks",
        record_dir=tmp_path / "records",
    )


def test_render_and_validation_profiles_share_capacity_and_telemetry_roots() -> None:
    render = RenderDispatchSettings(_env_file=None)
    validation = ValidationDispatchSettings(_env_file=None)

    assert render.lock_dir == validation.lock_dir
    assert render.record_dir == validation.record_dir


@pytest.mark.parametrize(
    "command",
    [
        ("just", "check"),
        ("just", "lint"),
        ("just", "file-size"),
        ("just", "test-general"),
        ("just", "test-genesis"),
        ("just", "ci"),
        (
            "uv",
            "run",
            "--locked",
            "pytest",
            "-q",
            "tests/general/tooling/test_render_dispatch.py::test_slot_pool_exposes_exact_configured_capacity",
        ),
    ],
)
def test_validation_command_accepts_only_focused_local_checks(
    command: tuple[str, ...],
) -> None:
    assert validate_validation_command(command) == command


@pytest.mark.parametrize(
    "recipe",
    (
        "benchmark-m8-soft-ground-rigid-evidence",
        "benchmark-m8-soft-ground-localized-pbd-evidence",
    ),
)
def test_soft_ground_evidence_recipes_are_bounded_remote_commands(
    recipe: str,
) -> None:
    command = ("just", recipe)

    assert validate_validation_command(command) == command


@pytest.mark.parametrize(
    "command",
    [
        (),
        ("just", "setup"),
        ("just", "deploy"),
        ("uv", "run", "--locked", "pytest"),
        ("uv", "run", "--locked", "pytest", "tests/general"),
        ("uv", "run", "--locked", "pytest", "-k", "render"),
        ("bash", "-c", "pytest tests/general/tooling/test_render_dispatch.py"),
    ],
)
def test_validation_command_rejects_full_ci_and_arbitrary_commands(
    command: tuple[str, ...],
) -> None:
    with pytest.raises(ValueError):
        validate_validation_command(command)


def test_complete_ci_recipes_route_to_cloud_and_skip_redundant_setup() -> None:
    assert command_requires_remote(("just", "test-general")) is True
    assert command_requires_remote(("just", "check")) is False
    assert remote_validation_command(("just", "test-general"))[-2:] == (
        "just",
        "test-general",
    )
    assert remote_validation_command(("just", "ci"))[-4:] == (
        "just",
        "lint",
        "file-size",
        "test",
    )


def studio_settings() -> LightningStudioSettings:
    return LightningStudioSettings(
        name="studio",
        teamspace="owner/teamspace",
        ssh="s_studio@ssh.lightning.ai",
    )


def test_remote_slots_map_to_independent_fleet_studios(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            (
                "LIGHTNING_STUDIO_NAME=primary",
                "LIGHTNING_STUDIO_TEAMSPACE=owner/teamspace",
                "LIGHTNING_STUDIO_SSH=s_primary@ssh.lightning.ai",
                "LIGHTNING_STUDIO_MACHINE=CPU",
                'LIGHTNING_CI_STUDIOS=[{"name":"first","ssh":"s_first@ssh.lightning.ai"},{"name":"second","ssh":"s_second@ssh.lightning.ai"},{"name":"third","ssh":"s_third@ssh.lightning.ai"}]',
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(development_dispatch, "local_env_file", lambda root: env_file)

    selected = select_remote_studio(tmp_path, slot_index=2, remote_slots=3)

    assert selected.name == "third"
    assert selected.ssh == "s_third@ssh.lightning.ai"
    assert selected.teamspace == "owner/teamspace"
    assert selected.machine == "CPU"


def test_remote_fleet_rejects_more_slots_than_studios(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            (
                "LIGHTNING_STUDIO_NAME=primary",
                "LIGHTNING_STUDIO_TEAMSPACE=owner/teamspace",
                "LIGHTNING_STUDIO_SSH=s_primary@ssh.lightning.ai",
                'LIGHTNING_CI_STUDIOS=[{"name":"only","ssh":"s_only@ssh.lightning.ai"}]',
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(development_dispatch, "local_env_file", lambda root: env_file)

    with pytest.raises(ValueError, match="requested 3 remote slots"):
        select_remote_studio(tmp_path, slot_index=0, remote_slots=3)


def test_concurrent_readiness_checks_start_sleeping_studio_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state_lock = threading.Lock()
    running = False
    start_calls = 0

    def fake_run(
        command: tuple[str, ...], **kwargs: object
    ) -> subprocess.CompletedProcess[object]:
        nonlocal running, start_calls
        del kwargs
        with state_lock:
            if command[0] == "ssh":
                return subprocess.CompletedProcess(command, 0 if running else 255)
            start_calls += 1
            running = True
        time.sleep(0.02)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(development_dispatch.subprocess, "run", fake_run)
    failures: list[BaseException] = []

    def ready() -> None:
        try:
            ensure_remote_ready(
                studio_settings(),
                LightningAuthentication(),
                {},
                tmp_path / "locks",
            )
        except BaseException as error:
            failures.append(error)

    threads = [threading.Thread(target=ready) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert failures == []
    assert start_calls == 1


def test_provider_start_error_succeeds_when_studio_becomes_ready(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    return_codes = iter((255, 1, 0))
    monkeypatch.setattr(
        development_dispatch.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command, next(return_codes)
        ),
    )

    ensure_remote_ready(
        studio_settings(),
        LightningAuthentication(),
        {},
        tmp_path / "locks",
    )


def test_provider_start_error_fails_after_bounded_readiness_checks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, ...]] = []

    def fail(
        command: tuple[str, ...], **kwargs: object
    ) -> subprocess.CompletedProcess[object]:
        del kwargs
        calls.append(command)
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(development_dispatch.subprocess, "run", fail)
    monkeypatch.setattr(development_dispatch, "REMOTE_READY_ATTEMPTS", 2)
    monkeypatch.setattr(development_dispatch, "REMOTE_READY_RETRY_DELAY_SECONDS", 0)

    with pytest.raises(subprocess.CalledProcessError):
        ensure_remote_ready(
            studio_settings(),
            LightningAuthentication(),
            {},
            tmp_path / "locks",
        )

    assert [command[0] for command in calls] == [
        "ssh",
        "lightning",
        "ssh",
        "ssh",
    ]


def test_stop_serializes_only_the_selected_studio_lifecycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stopped = threading.Event()
    monkeypatch.setattr(
        development_dispatch.subprocess,
        "run",
        lambda command, **kwargs: (
            stopped.set() or subprocess.CompletedProcess(command, 0)
        ),
    )

    thread = threading.Thread(
        target=lambda: stop_remote_when_idle(
            studio_settings(),
            LightningAuthentication(),
            {},
            tmp_path / "locks",
        )
    )
    thread.start()
    thread.join(timeout=1)

    assert thread.is_alive() is False
    assert stopped.is_set() is True


def test_remote_capture_rejects_source_change_and_finishes_workspace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = ("a" * 40, False, "b" * 64)
    after = ("a" * 40, True, "c" * 64)
    states = iter((before, after))
    workspace = RemoteJobWorkspace(
        job_id="job",
        path=PurePosixPath("/jobs/job"),
        git_dir=PurePosixPath("/git"),
        jobs_dir=PurePosixPath("/jobs"),
        environments_dir=PurePosixPath("/envs"),
    )
    finished: list[RemoteJobWorkspace] = []
    monkeypatch.setattr(development_dispatch, "source_state", lambda root: next(states))
    monkeypatch.setattr(
        development_dispatch,
        "prepare_remote_job",
        lambda *args: workspace,
    )
    monkeypatch.setattr(
        development_dispatch,
        "finish_remote_job",
        lambda studio, selected: finished.append(selected),
    )
    record = DispatchRecord(
        run_id="run",
        job_kind="render",
        worktree_path=str(tmp_path),
        source_revision="0" * 40,
        source_dirty=False,
        source_digest="0" * 64,
        started_at=datetime.now(tz=UTC),
    )

    with pytest.raises(RuntimeError, match="SOURCE_CHANGED_DURING_CAPTURE"):
        prepare_consistent_remote_job(
            studio_settings(), tmp_path, record, ttl_seconds=86_400
        )

    assert finished == [workspace]
    assert (record.source_revision, record.source_dirty, record.source_digest) == before


def test_validation_dispatch_uses_shared_source_without_uv_sync_and_logs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = (
        "uv",
        "run",
        "--locked",
        "pytest",
        "-q",
        "tests/general/test_example.py::test_focused",
    )
    calls: list[tuple[tuple[str, ...], Path, dict[str, str]]] = []

    def fake_run(
        arguments: tuple[str, ...],
        *,
        cwd: Path,
        env: dict[str, str],
        check: bool,
    ) -> subprocess.CompletedProcess[str]:
        assert check is True
        calls.append((arguments, cwd, env))
        return subprocess.CompletedProcess(arguments, 0)

    monkeypatch.setattr(
        development_dispatch,
        "source_state",
        lambda root: ("a" * 40, True, "b" * 64),
    )
    monkeypatch.setattr(development_dispatch.subprocess, "run", fake_run)

    record = dispatch_validation(tmp_path, command, settings(tmp_path))

    assert record.status == "succeeded"
    assert record.route is DispatchMode.LOCAL
    assert record.exit_code == 0
    assert calls[0][0] == command
    assert calls[0][1] == tmp_path
    assert calls[0][2]["UV_NO_SYNC"] == "1"
    assert calls[0][2]["PYTHONPATH"].split(":")[:2] == [
        str(tmp_path / "src"),
        str(tmp_path),
    ]
    saved = json.loads(next((tmp_path / "records").glob("*.json")).read_text())
    assert saved["job_kind"] == "validation"
    events = [
        json.loads(line)
        for line in (tmp_path / "records" / "invocations.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert [event["event"] for event in events] == [
        "development.validation_dispatch.started",
        "development.validation_dispatch.finished",
    ]


def test_test_general_auto_mode_starts_remote_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        development_dispatch,
        "source_state",
        lambda root: ("a" * 40, False, "b" * 64),
    )

    def fake_remote(
        root: Path,
        command: tuple[str, ...],
        configured: ValidationDispatchSettings,
        record: development_dispatch.ValidationDispatchRecord,
    ) -> None:
        del root, configured
        calls.append(command)
        record.remote_job_id = "remote-job"
        record.remote_slot_index = 0

    monkeypatch.setattr(development_dispatch, "run_remote_validation", fake_remote)

    record = dispatch_validation(
        tmp_path,
        ("just", "test-general"),
        settings(tmp_path),
    )

    assert record.status == "succeeded"
    assert record.route is DispatchMode.REMOTE
    assert calls == [("just", "test-general")]


def test_remote_validation_restores_one_checked_artifact_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, object] = {}

    def submit(**kwargs: object) -> tuple[object, str, object]:
        seen.update(kwargs)
        return object(), "job-id", object()

    monkeypatch.setattr(salad_dispatch, "submit_salad_job", submit)
    configured = settings(tmp_path).model_copy(update={"mode": DispatchMode.REMOTE})
    monkeypatch.setattr(
        development_dispatch,
        "source_state",
        lambda root: ("a" * 40, False, "b" * 64),
    )

    record = dispatch_validation(
        tmp_path,
        ("just", "benchmark-m8-soft-ground-rigid-evidence"),
        configured,
        artifact_path="artifacts/performance/m8-soft-ground",
    )

    assert record.artifact_path == "artifacts/performance/m8-soft-ground"
    assert seen["artifact_paths"] == ("artifacts/performance/m8-soft-ground",)


def test_failed_validation_preserves_exit_code_and_finished_event(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = ("just", "check")
    monkeypatch.setattr(
        development_dispatch,
        "source_state",
        lambda root: ("a" * 40, False, "b" * 64),
    )

    def fail_run(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise subprocess.CalledProcessError(7, command)

    monkeypatch.setattr(development_dispatch.subprocess, "run", fail_run)

    with pytest.raises(subprocess.CalledProcessError):
        dispatch_validation(tmp_path, command, settings(tmp_path))

    saved = json.loads(next((tmp_path / "records").glob("*.json")).read_text())
    assert saved["status"] == "failed"
    assert saved["exit_code"] == 7
    events = [
        json.loads(line)
        for line in (tmp_path / "records" / "invocations.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert [event["status"] for event in events] == ["running", "failed"]
