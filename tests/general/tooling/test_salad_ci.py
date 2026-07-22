"""Salad-specific CI fan-out and routing tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from pytest import MonkeyPatch

from scripts.development.compute.contracts import (
    ExecutionProfile,
    JobOrigin,
    RemoteJobRequest,
)
from scripts.development.compute.salad_ci import job_specs, run
from scripts.development.compute.salad_contracts import SaladJobResult, SaladJobStatus


def _request(command: tuple[str, ...]) -> RemoteJobRequest:
    return RemoteJobRequest(
        request_id="salad-ci-request",
        origin=JobOrigin.PULL_REQUEST,
        base_revision="a" * 40,
        source_digest="b" * 64,
        profile=ExecutionProfile.GENERAL_TESTS,
        command=command,
        created_at=datetime.now(tz=UTC),
    )


def _result(request_id: str, exit_code: int = 0) -> SaladJobResult:
    now = datetime.now(tz=UTC)
    return SaladJobResult(
        request_id=request_id,
        status=(SaladJobStatus.SUCCEEDED if exit_code == 0 else SaladJobStatus.FAILED),
        exit_code=exit_code,
        failure_code=None if exit_code == 0 else "SALAD_COMMAND_FAILED",
        started_at=now,
        finished_at=now,
        salad_instance_id="instance",
        salad_machine_id="machine",
        cpu_model="cpu",
        cpu_features=(),
    )


def test_full_general_ci_requests_four_independent_queue_jobs() -> None:
    specs = job_specs("general", full=True, shard_count=4, force_failure=False)

    assert len(specs) == 4
    assert [spec.command for spec in specs] == [
        ("just", "salad-ci-general-shard", str(index), "4") for index in range(4)
    ]
    assert all(spec.requested_shards == 4 for spec in specs)


def test_genesis_ci_is_always_one_sequential_job() -> None:
    specs = job_specs("genesis", full=True, shard_count=4, force_failure=False)

    assert len(specs) == 1
    assert specs[0].command == ("just", "salad-ci-genesis-full")
    assert specs[0].requested_shards == 1


def test_environment_generation_is_one_four_worker_recipe() -> None:
    specs = job_specs(
        "environment-generation", full=True, shard_count=4, force_failure=False
    )

    assert len(specs) == 1
    assert specs[0].command == ("just", "salad-ci-environment-generation")


def test_ci_returns_red_if_any_terminal_command_failed(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "scripts.development.compute.salad_ci.subprocess.run",
        lambda *args, **kwargs: type("Completed", (), {"stdout": "a" * 40})(),
    )

    def submit(
        **values: object,
    ) -> tuple[tuple[RemoteJobRequest, str, SaladJobResult], ...]:
        specs = values["specs"]
        return tuple(
            (
                _request(spec.command),
                f"job-{index}",
                _result("salad-ci-request", 1 if index == 1 else 0),
            )
            for index, spec in enumerate(specs)
        )

    monkeypatch.setattr(
        "scripts.development.compute.salad_ci.submit_salad_batch", submit
    )

    assert (
        run(
            tmp_path,
            tier="general",
            full=True,
            shard_count=4,
            origin=JobOrigin.PULL_REQUEST,
        )
        == 1
    )
