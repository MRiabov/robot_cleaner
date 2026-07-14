"""M9 DQA-9 common-source fixture audit machinery.

This audit routes inadequate sources; a fixture report can never certify M9 as
adequate for model or qualification work.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class DataAdequacyFailureCode(StrEnum):
    SOURCE_COVERAGE_INADEQUATE = "SOURCE_COVERAGE_INADEQUATE"
    LABEL_OR_TRUTH_INVALID = "LABEL_OR_TRUTH_INVALID"
    SCHEMA_OR_PLUMBING_INVALID = "SCHEMA_OR_PLUMBING_INVALID"
    CALIBRATION_OR_FRAME_INVALID = "CALIBRATION_OR_FRAME_INVALID"
    TEMPORAL_ALIGNMENT_INVALID = "TEMPORAL_ALIGNMENT_INVALID"
    SPLIT_LEAKAGE = "SPLIT_LEAKAGE"
    DIVERSITY_INADEQUATE = "DIVERSITY_INADEQUATE"
    TASK_EVIDENCE_INADEQUATE = "TASK_EVIDENCE_INADEQUATE"
    STATISTICAL_POWER_INADEQUATE = "STATISTICAL_POWER_INADEQUATE"


class AuditArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    requirement_id: str = Field(min_length=1)
    artifact_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    owner: str = Field(min_length=1)
    frames_valid: bool
    timestamps_valid: bool
    identity_valid: bool
    labels_valid: bool
    visibility_valid: bool
    temporal_continuity_valid: bool
    observation_action_aligned: bool
    split_isolated: bool
    diversity_sufficient: bool
    downstream_derivable: bool


class DataAdequacyFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: DataAdequacyFailureCode
    requirement_id: str
    artifact_digest: str
    earliest_owner: str
    invalidates_downstream: bool = True


class DataAdequacyReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    audit_id: str = Field(min_length=1)
    fixture_only: bool = True
    failures: tuple[DataAdequacyFailure, ...]

    @property
    def passes(self) -> bool:
        """Fixtures never pass the final DQA-9 acceptance gate."""
        return False


def audit_fixture_artifacts(
    audit_id: str, artifacts: tuple[AuditArtifact, ...]
) -> DataAdequacyReport:
    """Route every failed common-source invariant to its declared earliest owner."""
    checks = (
        ("frames_valid", DataAdequacyFailureCode.CALIBRATION_OR_FRAME_INVALID),
        ("timestamps_valid", DataAdequacyFailureCode.TEMPORAL_ALIGNMENT_INVALID),
        ("identity_valid", DataAdequacyFailureCode.SCHEMA_OR_PLUMBING_INVALID),
        ("labels_valid", DataAdequacyFailureCode.LABEL_OR_TRUTH_INVALID),
        ("visibility_valid", DataAdequacyFailureCode.SOURCE_COVERAGE_INADEQUATE),
        (
            "temporal_continuity_valid",
            DataAdequacyFailureCode.TEMPORAL_ALIGNMENT_INVALID,
        ),
        (
            "observation_action_aligned",
            DataAdequacyFailureCode.TEMPORAL_ALIGNMENT_INVALID,
        ),
        ("split_isolated", DataAdequacyFailureCode.SPLIT_LEAKAGE),
        ("diversity_sufficient", DataAdequacyFailureCode.DIVERSITY_INADEQUATE),
        ("downstream_derivable", DataAdequacyFailureCode.SCHEMA_OR_PLUMBING_INVALID),
    )
    failures = tuple(
        DataAdequacyFailure(
            code=code,
            requirement_id=artifact.requirement_id,
            artifact_digest=artifact.artifact_digest,
            earliest_owner=artifact.owner,
        )
        for artifact in artifacts
        for attribute, code in checks
        if not getattr(artifact, attribute)
    )
    return DataAdequacyReport(audit_id=audit_id, failures=failures)
