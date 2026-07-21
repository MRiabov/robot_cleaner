from __future__ import annotations

import json
import subprocess
import threading
import time
from pathlib import Path

import pytest
import structlog
from pydantic import ValidationError

from scripts.development import render_dispatch
from scripts.development.development_dispatch import (
    acquire_slot,
    record_directory,
    repository_common_root,
    source_state,
)
from scripts.development.lightning_studio import (
    LightningAuthentication,
    LightningStudioSettings,
)
from scripts.development.render_dispatch import (
    DispatchMode,
    RenderDispatchSettings,
    acquire_auto_slot,
    artifact_lock_namespace,
    dispatch_render,
    ensure_remote_ready,
    local_recipe_command,
    local_render_environment,
    validate_render_recipe,
)


@pytest.fixture(autouse=True)
def reset_structlog_after_test() -> None:
    """Keep the dispatcher's process-global sink isolated between tests."""
    yield
    structlog.reset_defaults()


def settings(tmp_path: Path, **overrides: object) -> RenderDispatchSettings:
    return RenderDispatchSettings(
        lock_dir=tmp_path / "locks",
        record_dir=tmp_path / "records",
        **overrides,
    )


def initialize_repository(root: Path) -> None:
    subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
    subprocess.run(
        ["git", "config", "user.email", "render-dispatch@example.test"],
        cwd=root,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Render Dispatch Test"],
        cwd=root,
        check=True,
    )
    (root / "tracked.py").write_text("value = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "tracked.py"], cwd=root, check=True)
    subprocess.run(
        ["git", "commit", "--quiet", "-m", "test fixture"], cwd=root, check=True
    )


def test_relative_records_converge_on_primary_checkout_from_linked_worktree(
    tmp_path: Path,
) -> None:
    primary = tmp_path / "primary"
    primary.mkdir()
    initialize_repository(primary)
    linked = tmp_path / "linked"
    subprocess.run(
        ["git", "worktree", "add", "--detach", str(linked), "HEAD"],
        cwd=primary,
        check=True,
        capture_output=True,
    )
    configured = RenderDispatchSettings(
        lock_dir=tmp_path / "locks",
        record_dir=Path("artifacts/development/job-dispatch"),
    )

    assert repository_common_root(linked) == primary
    assert record_directory(linked, configured) == (
        primary / "artifacts/development/job-dispatch"
    )


def test_settings_bound_local_render_capacity_to_one_or_two_slots() -> None:
    assert RenderDispatchSettings(local_slots=1).local_slots == 1
    assert RenderDispatchSettings(local_slots=2).local_slots == 2

    with pytest.raises(ValidationError, match="less than or equal to 2"):
        RenderDispatchSettings(local_slots=3)


def test_settings_bound_remote_capacity_and_prevent_concurrent_stop() -> None:
    assert RenderDispatchSettings(remote_slots=1).remote_slots == 1
    assert RenderDispatchSettings(remote_slots=2).remote_slots == 2
    assert RenderDispatchSettings(remote_slots=3).remote_slots == 3
    assert RenderDispatchSettings(remote_slots=4).remote_slots == 4

    with pytest.raises(ValidationError, match="less than or equal to 4"):
        RenderDispatchSettings(remote_slots=5)
    with pytest.raises(ValidationError, match="stop_remote_after requires"):
        RenderDispatchSettings(remote_slots=2, stop_remote_after=True)


@pytest.mark.parametrize("recipe", ["ci", "test-general", "deploy"])
def test_dispatcher_rejects_non_render_recipes(recipe: str) -> None:
    with pytest.raises(ValueError, match=r"render-\*"):
        validate_render_recipe(recipe)


def test_local_command_uses_locked_just_tool_without_shell_parsing() -> None:
    command = local_recipe_command(
        "render-m8-p1-fixture", ("path with spaces", "$(touch /tmp/not-run)")
    )

    assert command == (
        "uv",
        "tool",
        "run",
        "--from",
        "rust-just==1.56.0",
        "just",
        "render-m8-p1-fixture",
        "path with spaces",
        "$(touch /tmp/not-run)",
    )


def test_local_render_environment_recovers_missing_desktop_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    authority = tmp_path / "xauthority"
    authority.touch()

    def fake_run(
        command: tuple[str, ...], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        assert command == ("systemctl", "--user", "show-environment")
        query_environment = kwargs["env"]
        assert isinstance(query_environment, dict)
        assert query_environment["DBUS_SESSION_BUS_ADDRESS"] == (
            f"unix:path={tmp_path}/bus"
        )
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=(
                f"XDG_RUNTIME_DIR={tmp_path}\n"
                "DISPLAY=:0\n"
                f"XAUTHORITY={authority}\n"
                "WAYLAND_DISPLAY=wayland-0\n"
            ),
        )

    monkeypatch.setattr(render_dispatch.subprocess, "run", fake_run)

    environment = local_render_environment({"XDG_RUNTIME_DIR": str(tmp_path)})

    assert environment["DISPLAY"] == ":0"
    assert environment["XAUTHORITY"] == str(authority)
    assert environment["WAYLAND_DISPLAY"] == "wayland-0"
    assert environment["DBUS_SESSION_BUS_ADDRESS"] == f"unix:path={tmp_path}/bus"


def test_local_render_environment_preserves_explicit_display_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        render_dispatch.subprocess,
        "run",
        lambda *args, **kwargs: pytest.fail("discovery must not run"),
    )

    environment = local_render_environment(
        {"DISPLAY": ":7", "XAUTHORITY": "/custom/auth"}
    )

    assert environment == {"DISPLAY": ":7", "XAUTHORITY": "/custom/auth"}


def test_slot_pool_exposes_exact_configured_capacity(tmp_path: Path) -> None:
    first = acquire_slot(tmp_path, "local", 2, wait=False)
    second = acquire_slot(tmp_path, "local", 2, wait=False)
    overflow = acquire_slot(tmp_path, "local", 2, wait=False)

    assert first is not None
    assert second is not None
    assert overflow is None
    first.__exit__()
    replacement = acquire_slot(tmp_path, "local", 2, wait=False)
    assert replacement is not None
    replacement.__exit__()
    second.__exit__()


def test_running_studio_skips_redundant_provider_start(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commands: list[tuple[str, ...]] = []

    def fake_run(
        command: tuple[str, ...], **kwargs: object
    ) -> subprocess.CompletedProcess[object]:
        del kwargs
        commands.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(render_dispatch.subprocess, "run", fake_run)
    timings: dict[str, float] = {}

    ensure_remote_ready(
        LightningStudioSettings(
            name="studio",
            teamspace="owner/teamspace",
            ssh="s_studio@ssh.lightning.ai",
        ),
        LightningAuthentication(),
        timings,
        tmp_path / "locks",
    )

    assert len(commands) == 1
    assert commands[0][0] == "ssh"
    assert "studio_start" not in timings


def test_stopped_studio_is_started_and_bootstrapped(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commands: list[tuple[str, ...]] = []

    def fake_run(
        command: tuple[str, ...], **kwargs: object
    ) -> subprocess.CompletedProcess[object]:
        del kwargs
        commands.append(command)
        return subprocess.CompletedProcess(command, 255 if len(commands) == 1 else 0)

    monkeypatch.setattr(render_dispatch.subprocess, "run", fake_run)
    timings: dict[str, float] = {}

    ensure_remote_ready(
        LightningStudioSettings(
            name="studio",
            teamspace="owner/teamspace",
            ssh="s_studio@ssh.lightning.ai",
        ),
        LightningAuthentication(),
        timings,
        tmp_path / "locks",
    )

    assert [command[0] for command in commands] == ["ssh", "lightning", "ssh"]
    assert "studio_start" in timings
    assert "bootstrap_after_start" in timings


def test_artifact_locks_match_only_the_same_checkout_target(tmp_path: Path) -> None:
    target = artifact_lock_namespace(tmp_path, "artifacts/render")

    assert target == artifact_lock_namespace(tmp_path, "artifacts/render")
    assert target != artifact_lock_namespace(tmp_path, "artifacts/other")
    assert target != artifact_lock_namespace(tmp_path / "other", "artifacts/render")


def test_auto_mode_uses_local_capacity_before_cloud(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    initialize_repository(tmp_path)
    artifact = tmp_path / "artifacts" / "render.png"

    def fake_local(
        root: Path,
        recipe: str,
        arguments: tuple[str, ...],
        timings: dict[str, float],
    ) -> None:
        assert root == tmp_path
        assert recipe == "render-example"
        assert arguments == ("argument",)
        artifact.parent.mkdir(parents=True)
        artifact.write_bytes(b"png")
        timings["recipe"] = 1.25

    monkeypatch.setattr(render_dispatch, "run_local", fake_local)
    monkeypatch.setattr(
        render_dispatch,
        "run_remote",
        lambda *args, **kwargs: pytest.fail("remote route should not run"),
    )

    record = dispatch_render(
        tmp_path,
        "render-example",
        ("argument",),
        "artifacts/render.png",
        settings(tmp_path, mode=DispatchMode.AUTO),
    )

    assert record.route is DispatchMode.LOCAL
    assert record.status == "succeeded"
    assert record.artifact_bytes == 3
    saved = json.loads(next((tmp_path / "records").glob("*.json")).read_text())
    assert saved["route"] == "local"
    events = [
        json.loads(line)
        for line in (tmp_path / "records" / "invocations.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert [event["event"] for event in events] == [
        "development.render_dispatch.started",
        "development.render_dispatch.finished",
    ]
    assert events[0]["status"] == "running"
    assert events[1]["status"] == "succeeded"
    assert events[1]["run_id"] == record.run_id


def test_auto_mode_sends_overflow_to_available_cloud_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    initialize_repository(tmp_path)
    occupied = acquire_slot(tmp_path / "locks", "local", 1, wait=False)
    assert occupied is not None
    remote_calls: list[str] = []

    def fake_remote(
        root: Path,
        recipe: str,
        arguments: tuple[str, ...],
        artifact_path: str,
        dispatch_settings: RenderDispatchSettings,
        record: render_dispatch.RenderDispatchRecord,
        lease: render_dispatch.SlotLease | None,
    ) -> None:
        del root, arguments, dispatch_settings
        assert lease is not None
        lease.__exit__()
        remote_calls.append(f"{recipe}:{artifact_path}")
        record.timings_seconds["source_sync"] = 0.5
        record.timings_seconds["recipe"] = 2.0
        record.timings_seconds["artifact_pull"] = 0.25

    monkeypatch.setattr(render_dispatch, "run_remote", fake_remote)
    try:
        record = dispatch_render(
            tmp_path,
            "render-example",
            (),
            "artifacts/render",
            settings(tmp_path, mode=DispatchMode.AUTO),
        )
    finally:
        occupied.__exit__()

    assert record.route is DispatchMode.REMOTE
    assert remote_calls == ["render-example:artifacts/render"]


def test_auto_queue_reuses_local_capacity_instead_of_piling_onto_cloud(
    tmp_path: Path,
) -> None:
    configured = settings(tmp_path, mode=DispatchMode.AUTO, local_slots=1)
    local = acquire_slot(configured.lock_dir, "local", 1, wait=False)
    remote_first = acquire_slot(configured.lock_dir, "remote", 2, wait=False)
    remote_second = acquire_slot(configured.lock_dir, "remote", 2, wait=False)
    remote_third = acquire_slot(configured.lock_dir, "remote", 3, wait=False)
    remote_fourth = acquire_slot(configured.lock_dir, "remote", 4, wait=False)
    assert local is not None
    assert remote_first is not None
    assert remote_second is not None
    assert remote_third is not None
    assert remote_fourth is not None

    releaser = threading.Thread(target=lambda: (time.sleep(0.05), local.__exit__()))
    releaser.start()
    try:
        route, acquired = acquire_auto_slot(configured)
    finally:
        releaser.join()
        remote_first.__exit__()
        remote_second.__exit__()
        remote_third.__exit__()
        remote_fourth.__exit__()

    assert route is DispatchMode.LOCAL
    acquired.__exit__()


def test_failed_render_still_writes_timing_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    initialize_repository(tmp_path)

    def fail_local(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise subprocess.CalledProcessError(7, ("just", "render-example"))

    monkeypatch.setattr(render_dispatch, "run_local", fail_local)

    with pytest.raises(subprocess.CalledProcessError):
        dispatch_render(
            tmp_path,
            "render-example",
            (),
            "artifacts/render",
            settings(tmp_path, mode=DispatchMode.LOCAL),
        )

    saved = json.loads(next((tmp_path / "records").glob("*.json")).read_text())
    assert saved["status"] == "failed"
    assert "CalledProcessError" in saved["failure"]
    assert saved["finished_at"] is not None
    events = [
        json.loads(line)
        for line in (tmp_path / "records" / "invocations.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert [event["status"] for event in events] == ["running", "failed"]
    assert "CalledProcessError" in events[1]["failure"]


def test_source_digest_changes_with_uncommitted_content(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    clean_revision, clean_dirty, clean_digest = source_state(tmp_path)

    (tmp_path / "tracked.py").write_text("value = 2\n", encoding="utf-8")
    dirty_revision, dirty, dirty_digest = source_state(tmp_path)

    assert clean_revision == dirty_revision
    assert clean_dirty is False
    assert dirty is True
    assert clean_digest != dirty_digest


def test_source_digest_ignores_downloaded_artifacts(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    _, clean_dirty, clean_digest = source_state(tmp_path)
    (tmp_path / "artifacts").mkdir()
    (tmp_path / "artifacts" / "render.png").write_bytes(b"png")

    _, artifact_dirty, artifact_digest = source_state(tmp_path)

    assert clean_dirty is False
    assert artifact_dirty is False
    assert artifact_digest == clean_digest
