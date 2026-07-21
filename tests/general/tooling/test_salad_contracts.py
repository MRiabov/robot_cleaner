from datetime import UTC, datetime, timedelta

import pytest

from scripts.development.compute.contracts import (
    ExecutionProfile,
    JobOrigin,
    RemoteJobRequest,
)
from scripts.development.compute.salad_contracts import (
    SaladJobEnvelope,
    SaladJobResult,
    SaladJobStatus,
    SaladObjectDownload,
    SaladObjectRead,
    SaladObjectUpload,
)


def _request(origin: JobOrigin = JobOrigin.DEVELOPMENT) -> RemoteJobRequest:
    return RemoteJobRequest(
        request_id="salad-job-0001",
        origin=origin,
        base_revision="a" * 40,
        source_dirty=True,
        source_digest="b" * 64,
        profile=ExecutionProfile.GENERAL_TESTS,
        command=("just", "test-general"),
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


def _read(name: str) -> SaladObjectRead:
    return SaladObjectRead(
        object_key=f"developer-compute/{name}/a",
        download_url=f"https://objects.invalid/{name}?signature=secret",
        media_type="application/json",
    )


def test_salad_envelope_redacts_every_presigned_url() -> None:
    request = _request()
    envelope = SaladJobEnvelope(
        request=request,
        source=_download(),
        claim=_upload("claim", immutable=True),
        result=_upload("result", immutable=True),
        result_read=_read("result"),
        expires_at=request.created_at + timedelta(hours=8),
    )

    summary = envelope.redacted_summary()

    assert summary["request_id"] == request.request_id
    assert "signature" not in str(summary)
    assert "download_url" not in summary


def test_salad_request_allows_only_credential_free_github_https_remote() -> None:
    values = _request().model_dump()
    values["source_repository"] = "git@github.com:MRiabov/robot_cleaner.git"

    with pytest.raises(ValueError, match="source_repository"):
        RemoteJobRequest.model_validate(values)


def test_salad_envelope_rejects_mutable_claim() -> None:
    request = _request()
    with pytest.raises(ValueError, match="SALAD_JOB_CLAIM_MUST_BE_IMMUTABLE"):
        SaladJobEnvelope(
            request=request,
            source=_download(),
            claim=_upload("claim"),
            result=_upload("result", immutable=True),
            result_read=_read("result"),
            expires_at=request.created_at + timedelta(hours=8),
        )


def test_salad_envelope_rejects_mutable_or_mismatched_result_capability() -> None:
    request = _request()
    with pytest.raises(ValueError, match="SALAD_JOB_RESULT_MUST_BE_IMMUTABLE"):
        SaladJobEnvelope(
            request=request,
            source=_download(),
            claim=_upload("claim", immutable=True),
            result=_upload("result"),
            result_read=_read("result"),
            expires_at=request.created_at + timedelta(hours=8),
        )
    with pytest.raises(ValueError, match="SALAD_JOB_RESULT_CAPABILITY_MISMATCH"):
        SaladJobEnvelope(
            request=request,
            source=_download(),
            claim=_upload("claim", immutable=True),
            result=_upload("result", immutable=True),
            result_read=_read("other-result"),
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
