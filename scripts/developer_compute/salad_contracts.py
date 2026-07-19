"""Versioned contracts for authoritative SaladCloud execution."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from scripts.developer_compute.contracts import (
    CacheManifest,
    JobOrigin,
    RemoteJobRequest,
    StrictContract,
)


class SaladJobStatus(StrEnum):
    """Terminal states returned by the native Salad queue worker."""

    SUCCEEDED = "succeeded"
    FAILED = "failed"
    INTERRUPTED = "interrupted"
    TIMED_OUT = "timed-out"


class SaladObjectDownload(StrictContract):
    """One immutable object exposed through a short-lived HTTPS URL."""

    object_key: str = Field(pattern=r"^[a-z0-9/_.-]+$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    download_url: str = Field(pattern=r"^https://")


class SaladObjectUpload(StrictContract):
    """One predetermined object target exposed through a pre-signed PUT."""

    object_key: str = Field(pattern=r"^[a-z0-9/_.-]+$")
    upload_url: str = Field(pattern=r"^https://")
    media_type: str = Field(min_length=1)
    if_none_match: bool = False


class SaladCacheInput(StrictContract):
    """Compatible immutable L2 cache archive offered to one worker."""

    manifest: CacheManifest
    archive: SaladObjectDownload
    destination: str = Field(pattern=r"^[a-z0-9][a-z0-9/_.-]+$")
    native: bool = False


class SaladCacheOutput(StrictContract):
    """Predetermined L2 upload available only to trusted builders."""

    namespace: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]+$")
    source: str = Field(pattern=r"^[a-z0-9][a-z0-9/_.-]+$")
    target: SaladObjectUpload


class SaladJobEnvelope(StrictContract):
    """Credential-minimized native-queue request consumed by Salad workers."""

    schema_version: str = Field(default="salad-job-v1", pattern=r"^salad-job-v1$")
    request: RemoteJobRequest
    source: SaladObjectDownload | None = None
    claim: SaladObjectUpload
    result: SaladObjectUpload
    artifacts: SaladObjectUpload | None = None
    cache_inputs: tuple[SaladCacheInput, ...] = ()
    cache_outputs: tuple[SaladCacheOutput, ...] = ()
    trusted_cache_builder: bool = False
    expires_at: datetime

    @model_validator(mode="after")
    def validate_security_policy(self) -> Self:
        """Restrict claims, trusted writes, and URL lifetime semantics."""
        if not self.claim.if_none_match:
            raise ValueError("SALAD_JOB_CLAIM_MUST_BE_IMMUTABLE")
        if self.request.source_dirty != (self.source is not None):
            raise ValueError("SALAD_JOB_OVERLAY_MISMATCH")
        if self.expires_at <= self.request.created_at:
            raise ValueError("SALAD_JOB_URLS_EXPIRE_TOO_EARLY")
        if self.cache_outputs and not self.trusted_cache_builder:
            raise ValueError("SALAD_JOB_UNTRUSTED_CACHE_OUTPUT")
        if self.trusted_cache_builder and self.request.origin not in {
            JobOrigin.MAIN,
            JobOrigin.SCHEDULED,
        }:
            raise ValueError("SALAD_JOB_CACHE_BUILDER_ORIGIN_INVALID")
        return self

    def redacted_summary(self) -> dict[str, object]:
        """Return safe telemetry without serializing credential-bearing URLs."""
        return {
            "schema_version": self.schema_version,
            "request_id": self.request.request_id,
            "origin": self.request.origin,
            "profile": self.request.profile,
            "overlay_sha256": self.source.sha256 if self.source is not None else None,
            "cache_inputs": len(self.cache_inputs),
            "cache_outputs": len(self.cache_outputs),
            "expires_at": self.expires_at.isoformat(),
        }


class SaladCacheObservation(StrictContract):
    """Measured restore or publish event for one cache namespace."""

    namespace: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]+$")
    outcome: str = Field(pattern=r"^(hit|miss|published|rejected)$")
    reason: str = Field(min_length=1)
    bytes: int = Field(default=0, ge=0)
    duration_seconds: float = Field(default=0.0, ge=0.0)


class SaladArtifact(StrictContract):
    """Uploaded result archive identity without its credential-bearing URL."""

    object_key: str = Field(pattern=r"^[a-z0-9/_.-]+$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)


class SaladJobResult(StrictContract):
    """Complete queue response; failures are data and always use HTTP 200."""

    schema_version: str = Field(
        default="salad-job-result-v1", pattern=r"^salad-job-result-v1$"
    )
    request_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{7,63}$")
    status: SaladJobStatus
    exit_code: int = Field(ge=0, le=255)
    failure_code: str | None = Field(default=None, pattern=r"^[A-Z0-9_]+$")
    started_at: datetime
    finished_at: datetime
    salad_instance_id: str = Field(min_length=1)
    salad_machine_id: str = Field(min_length=1)
    cpu_model: str = Field(min_length=1)
    cpu_features: tuple[str, ...]
    peak_rss_bytes: int = Field(default=0, ge=0)
    timings_seconds: dict[str, float] = Field(default_factory=dict)
    attempt_evidence: dict[str, str | int] = Field(default_factory=dict)
    caches: tuple[SaladCacheObservation, ...] = ()
    artifact: SaladArtifact | None = None

    @model_validator(mode="after")
    def validate_terminal_result(self) -> Self:
        """Require canonical CPU evidence and consistent success fields."""
        if self.cpu_features != tuple(sorted(set(self.cpu_features))):
            raise ValueError("SALAD_JOB_CPU_FEATURES_NOT_CANONICAL")
        if self.finished_at < self.started_at:
            raise ValueError("SALAD_JOB_TIME_ORDER_INVALID")
        if self.status is SaladJobStatus.SUCCEEDED:
            if self.exit_code != 0 or self.failure_code is not None:
                raise ValueError("SALAD_JOB_SUCCESS_EVIDENCE_INVALID")
        elif self.failure_code is None:
            raise ValueError("SALAD_JOB_FAILURE_CODE_MISSING")
        return self


class SaladInstanceEpoch(StrictContract):
    """Observed billable lifetime for one ephemeral Salad instance."""

    instance_id: str = Field(min_length=1)
    running_since: datetime
    machine_id: str = Field(default="unknown", min_length=1)
    ready_at: datetime | None = None


class SaladSessionState(StrictContract):
    """Persisted session, utilization, and spend evidence."""

    schema_version: str = Field(
        default="salad-session-v1", pattern=r"^salad-session-v1$"
    )
    billing_month: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}$")
    desired_replicas: int = Field(default=0, ge=0, le=4)
    ready_replicas: int = Field(default=0, ge=0, le=4)
    active_jobs: int = Field(default=0, ge=0)
    completed_jobs: int = Field(default=0, ge=0)
    running_instance_seconds: float = Field(default=0.0, ge=0.0)
    compute_seconds: float = Field(default=0.0, ge=0.0)
    last_activity_at: datetime
    epochs: tuple[SaladInstanceEpoch, ...] = ()
    accounted_job_ids: tuple[str, ...] = ()
    start_requested_at: datetime | None = None
    allocation_seconds: dict[str, float] = Field(default_factory=dict)
    stopped_reason: str | None = None
    available_batch_nodes: int | None = Field(default=None, ge=0)
    available_on_call_nodes: int | None = Field(default=None, ge=0)
