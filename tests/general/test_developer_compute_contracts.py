from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from scripts.developer_compute.contracts import (
    ExecutionProfile,
    JobOrigin,
    MainHealthResult,
    MainHealthStatus,
    RemoteJobRequest,
)
from scripts.developer_compute.contracts import (
    TestNode as PlannedTestNode,
)
from scripts.developer_compute.contracts import (
    TestPlan as DeveloperTestPlan,
)
from scripts.developer_compute.contracts import (
    TestSelectionReason as SelectionReason,
)

REVISION = "1" * 40
DIGEST = "2" * 64


def test_remote_job_requires_dirty_source_bundle_and_matching_plan() -> None:
    plan = DeveloperTestPlan(
        base_revision=REVISION,
        source_digest=DIGEST,
        profile=ExecutionProfile.GENERAL_TESTS,
        nodes=(
            PlannedTestNode(
                node_id="tests/general/test_example.py::test_example",
                reasons=(SelectionReason.CHANGED,),
            ),
        ),
    )

    request = RemoteJobRequest(
        request_id="job-12345678",
        origin=JobOrigin.DEVELOPMENT,
        base_revision=REVISION,
        source_dirty=True,
        source_digest=DIGEST,
        bundle_key="development-bundles/sha256/ab",
        bundle_sha256="a" * 64,
        profile=ExecutionProfile.GENERAL_TESTS,
        command=("uv", "run", "pytest"),
        test_plan=plan,
        artifact_prefix="jobs/job-12345678",
        created_at=datetime.now(tz=UTC),
    )

    assert request.test_plan == plan
    with pytest.raises(ValidationError, match="REMOTE_JOB_DIRTY_BUNDLE_MISMATCH"):
        request.model_copy(
            update={"bundle_key": None, "bundle_sha256": None}
        ).model_validate(
            request.model_copy(
                update={"bundle_key": None, "bundle_sha256": None}
            ).model_dump()
        )


def test_genesis_rejects_fan_out_and_gpu_is_reserved() -> None:
    common = {
        "request_id": "job-12345678",
        "origin": JobOrigin.PULL_REQUEST,
        "base_revision": REVISION,
        "source_digest": DIGEST,
        "command": ("just", "test-genesis"),
        "artifact_prefix": "jobs/job-12345678",
        "created_at": datetime.now(tz=UTC),
    }

    with pytest.raises(ValidationError, match="REMOTE_JOB_GENESIS_MUST_BE_SEQUENTIAL"):
        RemoteJobRequest(
            **common,
            profile=ExecutionProfile.GENESIS,
            requested_shards=2,
        )
    with pytest.raises(ValidationError, match="REMOTE_JOB_GPU_PROFILE_NOT_IMPLEMENTED"):
        RemoteJobRequest(**common, profile=ExecutionProfile.ML_GPU)


def test_green_main_health_requires_every_expected_tier() -> None:
    now = datetime.now(tz=UTC)

    with pytest.raises(ValidationError, match="MAIN_HEALTH_GREEN_EVIDENCE_INCOMPLETE"):
        MainHealthResult(
            schedule_window="2026-07-19T16:17+01:00",
            main_revision=REVISION,
            workflow_run_id=42,
            workflow_run_url="https://github.com/example/repo/actions/runs/42",
            expected_tiers=("general", "genesis"),
            received_tiers=("general",),
            started_at=now,
            finished_at=now,
            status=MainHealthStatus.SUCCESS,
        )
