"""Versioned contracts for remote development compute and CI health."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictContract(BaseModel):
    """Reject unknown fields and mutation at every persisted boundary."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class JobOrigin(StrEnum):
    """Sources allowed to submit work to the shared execution queue."""

    DEVELOPMENT = "development"
    PULL_REQUEST = "pull-request"
    MAIN = "main"
    SCHEDULED = "scheduled"


class ExecutionProfile(StrEnum):
    """Resource and isolation profiles understood by the worker pool."""

    LOCAL_CHECK = "local-check"
    GENERAL_TESTS = "general-tests"
    GENESIS = "genesis"
    RENDER = "render"
    ML_CPU = "ml-cpu"
    ML_GPU = "ml-gpu"


class TestSelectionReason(StrEnum):
    """Auditable reasons for including a pytest node in a run."""

    CHANGED = "changed"
    DEPENDENCY = "dependency"
    SAFETY_CANARY = "safety-canary"
    KNOWN_FAILURE = "known-failure"
    FULL_TIER = "full-tier"


class TestNode(StrictContract):
    """One explicit pytest node and its expected execution cost."""

    node_id: str = Field(min_length=1, pattern=r"^tests/[^\n]+")
    reasons: tuple[TestSelectionReason, ...]
    estimated_seconds: float = Field(default=1.0, gt=0.0, le=3600.0)
    shard: int = Field(default=0, ge=0, le=3)

    @model_validator(mode="after")
    def require_unique_reasons(self) -> Self:
        """Keep selection evidence deterministic and unambiguous."""
        if not self.reasons or len(self.reasons) != len(set(self.reasons)):
            raise ValueError("TEST_PLAN_REASONS_INVALID")
        return self


class TestPlan(StrictContract):
    """Immutable, reviewable execution plan for one pytest tier."""

    schema_version: str = Field(default="test-plan-v1", pattern=r"^test-plan-v1$")
    base_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    source_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    profile: ExecutionProfile
    requested_shards: int = Field(default=1, ge=1, le=4)
    nodes: tuple[TestNode, ...]

    @model_validator(mode="after")
    def validate_nodes(self) -> Self:
        """Reject empty, duplicated, or out-of-range shard assignments."""
        node_ids = tuple(node.node_id for node in self.nodes)
        if not node_ids:
            raise ValueError("TEST_PLAN_EMPTY")
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("TEST_PLAN_DUPLICATE_NODE")
        if any(node.shard >= self.requested_shards for node in self.nodes):
            raise ValueError("TEST_PLAN_SHARD_OUT_OF_RANGE")
        return self


class RemoteJobRequest(StrictContract):
    """One authenticated request submitted to local or cloud execution."""

    schema_version: str = Field(default="remote-job-v1", pattern=r"^remote-job-v1$")
    request_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{7,63}$")
    origin: JobOrigin
    base_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    source_dirty: bool = False
    source_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    bundle_key: str | None = Field(default=None, pattern=r"^[a-z0-9/_.-]+$")
    bundle_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    profile: ExecutionProfile
    command: tuple[str, ...]
    test_plan: TestPlan | None = None
    timeout_seconds: int = Field(default=1800, ge=30, le=28_800)
    seed: int = Field(default=0, ge=0, le=2**32 - 1)
    artifact_prefix: str = Field(pattern=r"^[a-z0-9][a-z0-9/_.-]+$")
    artifact_paths: tuple[str, ...] = ()
    requested_shards: int = Field(default=1, ge=1, le=4)
    created_at: datetime

    @model_validator(mode="after")
    def validate_request(self) -> Self:
        """Keep dirty-source, test, and profile fields internally consistent."""
        if not self.command or any(not item for item in self.command):
            raise ValueError("REMOTE_JOB_COMMAND_INVALID")
        bundle_fields = (self.bundle_key, self.bundle_sha256)
        if (bundle_fields[0] is None) != (bundle_fields[1] is None):
            raise ValueError("REMOTE_JOB_BUNDLE_INCOMPLETE")
        if self.source_dirty != (self.bundle_key is not None):
            raise ValueError("REMOTE_JOB_DIRTY_BUNDLE_MISMATCH")
        if self.test_plan is not None:
            if self.profile is not self.test_plan.profile:
                raise ValueError("REMOTE_JOB_TEST_PLAN_PROFILE_MISMATCH")
            if self.requested_shards != self.test_plan.requested_shards:
                raise ValueError("REMOTE_JOB_TEST_PLAN_SHARDS_MISMATCH")
        if self.profile in {ExecutionProfile.GENESIS, ExecutionProfile.RENDER}:
            if self.requested_shards != 1:
                raise ValueError("REMOTE_JOB_GENESIS_MUST_BE_SEQUENTIAL")
        if self.profile is ExecutionProfile.ML_GPU:
            raise ValueError("REMOTE_JOB_GPU_PROFILE_NOT_IMPLEMENTED")
        for path in self.artifact_paths:
            parts = path.split("/")
            if (
                not path
                or path.startswith("/")
                or ".." in parts
                or any(not part for part in parts)
            ):
                raise ValueError("REMOTE_JOB_ARTIFACT_PATH_INVALID")
        return self


class CacheManifest(StrictContract):
    """Compatibility identity for one immutable shared cache bundle."""

    schema_version: str = Field(
        default="cache-manifest-v1", pattern=r"^cache-manifest-v1$"
    )
    namespace: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]+$")
    object_key: str = Field(pattern=r"^[a-z0-9/_.-]+$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    image_digest: str = Field(min_length=1)
    operating_system: str = Field(min_length=1)
    architecture: str = Field(pattern=r"^x86_64$")
    python_revision: str = Field(min_length=1)
    lock_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    compiler_revision: str = Field(min_length=1)
    genesis_revision: str = Field(min_length=1)
    quadrants_revision: str = Field(min_length=1)
    numba_revision: str = Field(min_length=1)
    cpu_features: tuple[str, ...]
    source_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    scene_format_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    producer_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    created_at: datetime

    @model_validator(mode="after")
    def require_canonical_cpu_features(self) -> Self:
        """Prevent native caches from crossing ambiguous CPU identities."""
        if self.cpu_features != tuple(sorted(set(self.cpu_features))):
            raise ValueError("CACHE_MANIFEST_CPU_FEATURES_NOT_CANONICAL")
        return self


class WorkerState(StrEnum):
    """Controller-owned lifecycle states for one burst VM."""

    PROVISIONING = "provisioning"
    REGISTERING = "registering"
    BUSY = "busy"
    IDLE = "idle"
    DELETING = "deleting"
    FAILED = "failed"


class WorkerRecord(StrictContract):
    """Persisted state for one provider worker and its billing epoch."""

    schema_version: str = Field(
        default="worker-record-v1", pattern=r"^worker-record-v1$"
    )
    provider_id: int = Field(gt=0)
    name: str = Field(pattern=r"^[a-z0-9][a-z0-9-]+$")
    profile: str = Field(pattern=r"^[a-z0-9][a-z0-9-]+$")
    state: WorkerState
    created_at: datetime
    billing_epoch: datetime
    last_heartbeat: datetime
    public_ipv4: str | None = None
    current_request_id: str | None = None
    completed_jobs: int = Field(default=0, ge=0)
    cache_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    estimated_cost_eur: float = Field(default=0.0, ge=0.0)
    failure_code: str | None = None


class MainHealthStatus(StrEnum):
    """Terminal and watchdog states for authoritative main CI."""

    SUCCESS = "success"
    FAILURE = "failure"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed-out"
    MISSING = "missing"
    IN_PROGRESS = "in-progress"


class MainHealthResult(StrictContract):
    """Machine-readable result for one twice-daily full-main attempt."""

    schema_version: str = Field(default="main-health-v1", pattern=r"^main-health-v1$")
    schedule_window: str = Field(
        pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T(04|16):17[+-][0-9]{2}:[0-9]{2}$"
    )
    main_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    workflow_run_id: int = Field(gt=0)
    workflow_run_url: str = Field(pattern=r"^https://github\.com/")
    expected_tiers: tuple[str, ...]
    received_tiers: tuple[str, ...]
    failing_jobs: tuple[str, ...] = ()
    failing_nodes: tuple[str, ...] = ()
    started_at: datetime
    finished_at: datetime | None = None
    failure_signature: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    status: MainHealthStatus

    @model_validator(mode="after")
    def validate_terminal_evidence(self) -> Self:
        """A green result requires every tier and no failure evidence."""
        if len(self.expected_tiers) != len(set(self.expected_tiers)):
            raise ValueError("MAIN_HEALTH_DUPLICATE_EXPECTED_TIER")
        if len(self.received_tiers) != len(set(self.received_tiers)):
            raise ValueError("MAIN_HEALTH_DUPLICATE_RECEIVED_TIER")
        if self.status is MainHealthStatus.SUCCESS:
            if (
                set(self.expected_tiers) != set(self.received_tiers)
                or self.failing_jobs
                or self.failing_nodes
                or self.failure_signature is not None
                or self.finished_at is None
            ):
                raise ValueError("MAIN_HEALTH_GREEN_EVIDENCE_INCOMPLETE")
        elif self.status is not MainHealthStatus.IN_PROGRESS:
            if self.failure_signature is None or self.finished_at is None:
                raise ValueError("MAIN_HEALTH_FAILURE_EVIDENCE_INCOMPLETE")
        return self


class MainHealthIncident(StrictContract):
    """Deduplication state for one open red-main incident."""

    schema_version: str = Field(
        default="main-health-incident-v1", pattern=r"^main-health-incident-v1$"
    )
    issue_number: int = Field(gt=0)
    first_failing_run_id: int = Field(gt=0)
    latest_failing_run_id: int = Field(gt=0)
    consecutive_failures: int = Field(ge=1)
    current_signature: str = Field(pattern=r"^[0-9a-f]{64}$")
    first_observed_at: datetime
    latest_observed_at: datetime
    last_notified_at: datetime
    recovery_run_id: int | None = Field(default=None, gt=0)
