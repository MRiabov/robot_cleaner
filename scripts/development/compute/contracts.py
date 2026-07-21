"""Versioned contracts shared by Salad jobs and CI health."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictContract(BaseModel):
    """Reject unknown fields and mutation at persisted boundaries."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class JobOrigin(StrEnum):
    """Sources allowed to submit work to the Salad queue."""

    DEVELOPMENT = "development"
    PULL_REQUEST = "pull-request"
    MAIN = "main"
    SCHEDULED = "scheduled"


class ExecutionProfile(StrEnum):
    """Resource and isolation profiles understood by Salad workers."""

    LOCAL_CHECK = "local-check"
    GENERAL_TESTS = "general-tests"
    GENESIS = "genesis"
    RENDER = "render"
    ML_CPU = "ml-cpu"
    ML_GPU = "ml-gpu"


class RemoteJobRequest(StrictContract):
    """One immutable command submitted to Salad's native queue."""

    schema_version: str = Field(default="remote-job-v1", pattern=r"^remote-job-v1$")
    request_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{7,63}$")
    origin: JobOrigin
    base_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    source_repository: str = Field(
        default="https://github.com/MRiabov/robot_cleaner.git",
        pattern=r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git$",
    )
    source_ref: str | None = Field(
        default=None, pattern=r"^refs/(heads/[A-Za-z0-9._/-]+|pull/[0-9]+/merge)$"
    )
    source_dirty: bool = False
    source_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    profile: ExecutionProfile
    command: tuple[str, ...]
    timeout_seconds: int = Field(default=1800, ge=30, le=28_800)
    artifact_paths: tuple[str, ...] = ()
    created_at: datetime

    @model_validator(mode="after")
    def validate_request(self) -> Self:
        """Keep source, profile, and artifact fields internally consistent."""
        if not self.command or any(not item for item in self.command):
            raise ValueError("REMOTE_JOB_COMMAND_INVALID")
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
