from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from scripts.developer_compute.contracts import (
    ExecutionProfile,
    JobOrigin,
    RemoteJobRequest,
)
from scripts.developer_compute.remote_dispatch import (
    _validate_remote_command,
    execute_remote_job,
    execution_profile,
)

REVISION = "1" * 40
DIGEST = "2" * 64


def request(command: tuple[str, ...], profile: ExecutionProfile) -> RemoteJobRequest:
    return RemoteJobRequest(
        request_id="dev-12345678",
        origin=JobOrigin.DEVELOPMENT,
        base_revision=REVISION,
        source_digest=DIGEST,
        profile=profile,
        command=command,
        artifact_prefix="development-results/dev-12345678",
        created_at=datetime.now(tz=UTC),
    )


def test_profile_routing_keeps_render_genesis_and_general_capabilities_separate() -> (
    None
):
    assert execution_profile(("just", "test-general")) is ExecutionProfile.GENERAL_TESTS
    assert execution_profile(("just", "test-genesis")) is ExecutionProfile.GENESIS
    assert execution_profile(("just", "render-example")) is ExecutionProfile.RENDER
    assert execution_profile(("just", "ml-cpu-smoke")) is ExecutionProfile.ML_CPU


def test_remote_worker_rejects_arbitrary_commands_before_process_creation() -> None:
    unsafe = request(("bash", "-c", "do-something"), ExecutionProfile.GENERAL_TESTS)

    with pytest.raises(ValueError, match="validation requires"):
        _validate_remote_command(unsafe)


def test_remote_render_requires_allowlisted_shell_free_just_prefix() -> None:
    valid = request(
        (
            "uv",
            "tool",
            "run",
            "--from",
            "rust-just==1.56.0",
            "just",
            "render-example",
            "argument",
        ),
        ExecutionProfile.RENDER,
    )
    invalid = request(("just", "render-example"), ExecutionProfile.RENDER)

    assert _validate_remote_command(valid) == valid.command
    with pytest.raises(ValueError, match="REMOTE_RENDER_COMMAND_INVALID"):
        _validate_remote_command(invalid)


def test_clean_remote_job_executes_argv_without_shell(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    job = request(("just", "check"), ExecutionProfile.LOCAL_CHECK)
    calls: list[tuple[str, ...]] = []

    def fake_run(
        command: tuple[str, ...], **fields: object
    ) -> subprocess.CompletedProcess[str]:
        assert fields["cwd"] == tmp_path
        assert fields["timeout"] == 1800
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)

    result = execute_remote_job(tmp_path, job)

    assert result.exit_code == 0
    assert calls == [("just", "check")]
