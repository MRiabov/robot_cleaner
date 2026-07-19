from datetime import UTC, datetime, timedelta

import pytest

from scripts.developer_compute.contracts import (
    ExecutionProfile,
    JobOrigin,
    RemoteJobRequest,
)
from scripts.developer_compute.salad_contracts import (
    SaladJobEnvelope,
    SaladJobResult,
    SaladJobStatus,
    SaladObjectDownload,
    SaladObjectUpload,
)


def _request(origin: JobOrigin = JobOrigin.DEVELOPMENT) -> RemoteJobRequest:
    return RemoteJobRequest(
        request_id="salad-job-0001",
        origin=origin,
        base_revision="a" * 40,
        source_dirty=True,
        source_digest="b" * 64,
        bundle_key="developer-compute/overlay/a",
        bundle_sha256="c" * 64,
        profile=ExecutionProfile.GENERAL_TESTS,
        command=("just", "test-general"),
        artifact_prefix="salad/results/salad-job-0001",
        created_at=datetime(2026, 7, 19, tzinfo=UTC),
    )


def _download() -> SaladObjectDownload:
    return SaladObjectDownload(
        object_key="developer-compute/source/a",
        sha256="c" * 64,
        size_bytes=10,
        download_url="https://objects.invalid/source?signature=secret",
    )


def _upload(name: str, *, immutable: bool = False) -> SaladObjectUpload:
    return SaladObjectUpload(
        object_key=f"developer-compute/{name}/a",
        upload_url=f"https://objects.invalid/{name}?signature=secret",
        media_type="application/json",
        if_none_match=immutable,
    )


def test_salad_envelope_redacts_every_presigned_url() -> None:
    request = _request()
    envelope = SaladJobEnvelope(
        request=request,
        source=_download(),
        claim=_upload("claim", immutable=True),
        result=_upload("result"),
        expires_at=request.created_at + timedelta(hours=8),
    )

    summary = envelope.redacted_summary()

    assert summary["request_id"] == request.request_id
    assert "signature" not in str(summary)
    assert "download_url" not in summary


def test_salad_envelope_rejects_mutable_claim() -> None:
    request = _request()
    with pytest.raises(ValueError, match="SALAD_JOB_CLAIM_MUST_BE_IMMUTABLE"):
        SaladJobEnvelope(
            request=request,
            source=_download(),
            claim=_upload("claim"),
            result=_upload("result"),
            expires_at=request.created_at + timedelta(hours=8),
        )


def test_salad_result_requires_failure_code_for_nonzero_result() -> None:
    started = datetime(2026, 7, 19, tzinfo=UTC)
    with pytest.raises(ValueError, match="SALAD_JOB_FAILURE_CODE_MISSING"):
        SaladJobResult(
            request_id="salad-job-0001",
            status=SaladJobStatus.FAILED,
            exit_code=1,
            started_at=started,
            finished_at=started + timedelta(seconds=1),
            salad_instance_id="instance-1",
            salad_machine_id="machine-1",
            cpu_model="Test CPU",
            cpu_features=("avx2",),
        )


def test_salad_result_accepts_complete_success() -> None:
    started = datetime(2026, 7, 19, tzinfo=UTC)
    result = SaladJobResult(
        request_id="salad-job-0001",
        status=SaladJobStatus.SUCCEEDED,
        exit_code=0,
        started_at=started,
        finished_at=started + timedelta(seconds=1),
        salad_instance_id="instance-1",
        salad_machine_id="machine-1",
        cpu_model="Test CPU",
        cpu_features=("avx2", "sse4_2"),
    )

    assert result.failure_code is None
