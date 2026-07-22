"""Salad-specific render routing without modifying inherited render tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from pytest import MonkeyPatch

from scripts.development.compute.command_policy import validate_validation_command
from scripts.development.development_dispatch import RemoteProvider
from scripts.development.render_dispatch import RenderDispatchRecord, run_remote


def test_worker_allows_shell_free_render_recipe_command() -> None:
    command = ("just", "render-m8-model-review", "model", "artifacts/review")

    assert validate_validation_command(command) == command


def test_explicit_salad_render_restores_artifact(
    monkeypatch: MonkeyPatch, tmp_path: Path
) -> None:
    seen: dict[str, object] = {}

    def dispatch(**kwargs: object) -> int:
        seen.update(kwargs)
        return 8123

    monkeypatch.setattr(
        "scripts.development.compute.github_dispatch.dispatch", dispatch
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

    assert record.remote_job_id == "8123"
    assert record.salad_result is None
    assert seen["artifact_path"] == "artifacts/review"
    assert seen["command"] == (
        "just",
        "render-m8-model-review",
        "model",
        "artifacts/review",
    )
