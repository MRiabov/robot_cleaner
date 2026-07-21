"""Salad-specific render routing without modifying inherited render tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from pytest import MonkeyPatch

from scripts.development.compute.command_policy import validate_validation_command
from scripts.development.compute.salad_contracts import SaladJobResult, SaladJobStatus
from scripts.development.development_dispatch import RemoteProvider
from scripts.development.render_dispatch import RenderDispatchRecord, run_remote


def _result() -> SaladJobResult:
    now = datetime.now(tz=UTC)
    return SaladJobResult(
        request_id="salad-render-1234",
        status=SaladJobStatus.SUCCEEDED,
        exit_code=0,
        started_at=now,
        finished_at=now,
        salad_instance_id="instance",
        salad_machine_id="machine",
        cpu_model="cpu",
        cpu_features=(),
    )


def test_worker_allows_shell_free_render_recipe_command() -> None:
    command = (
        "just",
        "render-m8-model-review",
        "model",
        "artifacts/review",
    )

    assert validate_validation_command(command) == command


def test_worker_rejects_host_bootstrap_wrapper_for_render_recipe() -> None:
    command = (
        "uv",
        "tool",
        "run",
        "--from",
        "rust-just==1.56.0",
        "just",
        "render-m8-model-review",
    )

    with pytest.raises(ValueError, match="validation requires"):
        validate_validation_command(command)


def test_explicit_salad_render_restores_artifact(
    monkeypatch: MonkeyPatch, tmp_path: Path
) -> None:
    seen: dict[str, object] = {}

    def submit_salad_job(**kwargs: object) -> tuple[object, str, SaladJobResult]:
        seen.update(kwargs)
        return object(), "queue-job", _result()

    monkeypatch.setattr(
        "scripts.development.compute.salad_dispatch.submit_salad_job", submit_salad_job
    )
    now = datetime.now(tz=UTC)
    record = RenderDispatchRecord(
        run_id="run",
        job_kind="render",
        worktree_path=str(tmp_path),
        source_revision="a" * 40,
        source_dirty=False,
        source_digest="b" * 64,
        started_at=now,
        requested_mode="remote",
        route="remote",
        remote_provider=RemoteProvider.SALAD,
        recipe="render-m8-model-review",
        recipe_arguments=["model", "artifacts/review"],
        artifact_path="artifacts/review",
    )

    run_remote(
        tmp_path,
        record.recipe,
        record.recipe_arguments,
        record.artifact_path,
        record,
        RemoteProvider.SALAD,
    )

    assert record.remote_job_id == "queue-job"
    assert record.salad_result is not None
    assert record.salad_result.status is SaladJobStatus.SUCCEEDED
    assert seen["artifact_paths"] == ("artifacts/review",)
    assert seen["command"] == (
        "just",
        "render-m8-model-review",
        "model",
        "artifacts/review",
    )
