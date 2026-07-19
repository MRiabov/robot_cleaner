from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import structlog

from scripts import development_dispatch
from scripts.development_dispatch import (
    DispatchMode,
    ValidationDispatchSettings,
    command_requires_remote,
    dispatch_validation,
    selection_requires_remote,
    validate_validation_command,
)
from scripts.render_dispatch import RenderDispatchSettings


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
        ("uv", "run", "--locked", "pytest", "tests/general"),
        (
            "uv",
            "run",
            "--locked",
            "pytest",
            "-q",
            "tests/general/test_render_dispatch.py::test_slot_pool_exposes_exact_configured_capacity",
        ),
    ],
)
def test_validation_command_accepts_only_focused_local_checks(
    command: tuple[str, ...],
) -> None:
    assert validate_validation_command(command) == command


@pytest.mark.parametrize(
    "command",
    [
        (),
        ("just", "setup"),
        ("just", "deploy"),
        ("uv", "run", "--locked", "pytest"),
        ("uv", "run", "--locked", "pytest", "-k", "render"),
        ("bash", "-c", "pytest tests/general/test_render_dispatch.py"),
    ],
)
def test_validation_command_rejects_full_ci_and_arbitrary_commands(
    command: tuple[str, ...],
) -> None:
    with pytest.raises(ValueError):
        validate_validation_command(command)


def test_complete_ci_recipes_route_to_cloud() -> None:
    assert command_requires_remote(("just", "test-general")) is True
    assert command_requires_remote(("just", "check")) is False


def test_auto_route_counts_nodes_in_one_general_test_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts.developer_compute import test_planner

    command = ("uv", "run", "--locked", "pytest", "tests/general/test_large.py")
    monkeypatch.setattr(
        test_planner,
        "collect_pytest_nodes",
        lambda root, targets: tuple(
            f"tests/general/test_large.py::test_{index}" for index in range(101)
        ),
    )

    assert selection_requires_remote(tmp_path, command) is True

    monkeypatch.setattr(
        test_planner,
        "collect_pytest_nodes",
        lambda root, targets: ("tests/general/test_large.py::test_one",),
    )
    assert selection_requires_remote(tmp_path, command) is False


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

    monkeypatch.setattr(development_dispatch, "run_remote_validation", fake_remote)

    record = dispatch_validation(
        tmp_path,
        ("just", "test-general"),
        settings(tmp_path),
    )

    assert record.status == "succeeded"
    assert record.route is DispatchMode.REMOTE
    assert calls == [("just", "test-general")]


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
