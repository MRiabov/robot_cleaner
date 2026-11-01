"""DQA-10 audit contracts for the exact inputs used by M10 model-provider probes."""

from __future__ import annotations

import json
from enum import StrEnum
from hashlib import sha256
from math import isfinite
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    SeedSplit,
)
from robot_cleaner.evaluation.infrastructure.corpus.data_adequacy import (
    DataSourceCatalog,
    DataSourceManifest,
    DataSourceMaturity,
    DataView,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    ChannelState,
)

M10_DATA_ADEQUACY_REVISION = "m10-dqa10-v2"
SHA256_PATTERN = r"^[0-9a-f]{64}$"
CODE_PATTERN = r"^[A-Z][A-Z0-9_]*$"


class M10ProbeType(StrEnum):
    """The four model-provider paths preregistered by M10."""

    IMAGE_SPACE_2D = "IMAGE_SPACE_2D"
    SPATIAL_3D = "SPATIAL_3D"
    SLOW_REASONING = "SLOW_REASONING"
    FAST_EMBODIED_ACTION = "FAST_EMBODIED_ACTION"


class ProbeInputRole(StrEnum):
    """Semantic roles used to audit probe inputs and held-out labels."""

    RGB = "RGB"
    DEPTH = "DEPTH"
    CAMERA_CALIBRATION = "CAMERA_CALIBRATION"
    POLICY_LOCALIZATION = "POLICY_LOCALIZATION"
    SEMANTIC_LABELS = "SEMANTIC_LABELS"
    SPATIAL_TRUTH = "SPATIAL_TRUTH"
    VISIBILITY_CHANNEL_STATE = "VISIBILITY_CHANNEL_STATE"
    JOB_RUN_STATE = "JOB_RUN_STATE"
    MISSION_CONTEXT = "MISSION_CONTEXT"
    POLICY_HISTORY = "POLICY_HISTORY"
    RUNTIME_STATE_SNAPSHOT = "RUNTIME_STATE_SNAPSHOT"
    ACTUATOR_COMMAND = "ACTUATOR_COMMAND"
    ACTION_RESULT = "ACTION_RESULT"
    SAFETY_EVENT = "SAFETY_EVENT"
    JOB_OUTCOME = "JOB_OUTCOME"


class StableIdentityType(StrEnum):
    """Stable identifiers needed to join separately stored M9 views."""

    SCENE = "SCENE"
    SENSOR = "SENSOR"
    FRAME = "FRAME"
    JOB = "JOB"
    WINDOW = "WINDOW"
    PANE = "PANE"


class LegacyExampleDisposition(StrEnum):
    """Whether older pane-only examples are excluded or proposed for migration."""

    EXCLUDED = "EXCLUDED"
    MIGRATE = "MIGRATE"


class ProbeAuditFailureCode(StrEnum):
    """Stable DQA-10 failure families."""

    SOURCE_CATALOG_MISMATCH = "SOURCE_CATALOG_MISMATCH"
    SOURCE_MISSING = "SOURCE_MISSING"
    SOURCE_UNACCEPTED = "SOURCE_UNACCEPTED"
    SOURCE_REVISION_MISMATCH = "SOURCE_REVISION_MISMATCH"
    REQUIRED_ROLE_MISSING = "REQUIRED_ROLE_MISSING"
    INPUT_FILE_UNAVAILABLE = "INPUT_FILE_UNAVAILABLE"
    VIEW_ISOLATION_INVALID = "VIEW_ISOLATION_INVALID"
    SPLIT_INVALID = "SPLIT_INVALID"
    ORIGIN_INVALID = "ORIGIN_INVALID"
    IDENTITY_INVALID = "IDENTITY_INVALID"
    FRAME_OR_UNIT_INVALID = "FRAME_OR_UNIT_INVALID"
    CALIBRATION_INVALID = "CALIBRATION_INVALID"
    TEMPORAL_ALIGNMENT_INVALID = "TEMPORAL_ALIGNMENT_INVALID"
    ACTION_RESULT_ALIGNMENT_INVALID = "ACTION_RESULT_ALIGNMENT_INVALID"
    DIVERSITY_INADEQUATE = "DIVERSITY_INADEQUATE"


class ProbeInputFile(BaseModel):
    """One digest-bound input or held-out label used by a probe sample."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    artifact_reference_id: str = Field(min_length=1)
    role: ProbeInputRole
    probe_channel_state: ChannelState
    source_id: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    source_data_digest: str = Field(pattern=SHA256_PATTERN)
    earliest_owner: str = Field(min_length=1)
    view: DataView
    split: SeedSplit
    seed_unit_id: str = Field(min_length=1)
    identity_ids: dict[StableIdentityType, str]
    artifact_reference_digest: str | None = Field(default=None, pattern=SHA256_PATTERN)
    storage_reference: str | None = Field(default=None, min_length=1)
    unavailable_reason_code: str | None = Field(default=None, pattern=CODE_PATTERN)
    frame_id: str | None = Field(default=None, min_length=1)
    unit: str | None = Field(default=None, min_length=1)
    calibration_revision: str | None = Field(default=None, min_length=1)
    sequence_id: int | None = Field(default=None, ge=0)
    simulation_time_s: float | None = Field(default=None, ge=0.0)

    @field_validator("simulation_time_s")
    @classmethod
    def require_finite_time(cls, value: float | None) -> float | None:
        if value is not None and not isfinite(value):
            raise ValueError("DQA10_INPUT_FILE_TIME_NONFINITE")
        return value

    @model_validator(mode="after")
    def require_input_file_only_when_available(self) -> ProbeInputFile:
        if not self.identity_ids or any(
            not value for value in self.identity_ids.values()
        ):
            raise ValueError("DQA10_INPUT_FILE_IDENTITY_EMPTY")
        if self.probe_channel_state is ChannelState.AVAILABLE:
            if (
                self.artifact_reference_digest is None
                or self.storage_reference is None
                or self.unavailable_reason_code is not None
            ):
                raise ValueError("DQA10_AVAILABLE_INPUT_FILE_SHAPE_INVALID")
        elif (
            self.artifact_reference_digest is not None
            or self.storage_reference is not None
            or self.unavailable_reason_code is None
        ):
            raise ValueError("DQA10_UNAVAILABLE_INPUT_FILE_SHAPE_INVALID")
        return self


class ProbeSample(BaseModel):
    """One joinable multi-view sample for exactly one M10 probe."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sample_id: str = Field(min_length=1)
    probe: M10ProbeType
    condition_ids: tuple[str, ...] = Field(min_length=1)
    artifacts: tuple[ProbeInputFile, ...]

    @model_validator(mode="after")
    def require_canonical_sample(self) -> ProbeSample:
        if self.condition_ids != tuple(sorted(self.condition_ids)) or len(
            self.condition_ids
        ) != len(set(self.condition_ids)):
            raise ValueError("DQA10_SAMPLE_CONDITIONS_NONCANONICAL")
        artifact_reference_ids = tuple(
            scene_artifact.artifact_reference_id for scene_artifact in self.artifacts
        )
        if artifact_reference_ids != tuple(sorted(artifact_reference_ids)) or len(
            artifact_reference_ids
        ) != len(set(artifact_reference_ids)):
            raise ValueError("DQA10_SAMPLE_ARTIFACTS_NONCANONICAL")
        return self


class ProbeDataset(BaseModel):
    """Versioned sample set proposed for one early model-provider probe."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    probe: M10ProbeType
    dataset_revision: str = Field(min_length=1)
    samples: tuple[ProbeSample, ...]

    @model_validator(mode="after")
    def require_canonical_samples(self) -> ProbeDataset:
        sample_ids = tuple(sample.sample_id for sample in self.samples)
        if any(sample.probe is not self.probe for sample in self.samples):
            raise ValueError("DQA10_DATASET_PROBE_MISMATCH")
        if sample_ids != tuple(sorted(sample_ids)) or len(sample_ids) != len(
            set(sample_ids)
        ):
            raise ValueError("DQA10_DATASET_SAMPLES_NONCANONICAL")
        return self


class LegacyExampleAssessment(BaseModel):
    """Digest-bound disposition of the older pane-only integration examples."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    branch_revision: str = Field(min_length=1)
    assessment_digest: str = Field(pattern=SHA256_PATTERN)
    disposition: LegacyExampleDisposition
    inadequacy_codes: tuple[str, ...]

    @model_validator(mode="after")
    def require_canonical_findings(self) -> LegacyExampleAssessment:
        _require_codes(self.inadequacy_codes, "DQA10_LEGACY_CODES_NONCANONICAL")
        if self.disposition is LegacyExampleDisposition.EXCLUDED and not (
            self.inadequacy_codes
        ):
            raise ValueError("DQA10_LEGACY_EXCLUSION_REASON_MISSING")
        if (
            self.disposition is LegacyExampleDisposition.MIGRATE
            and self.inadequacy_codes
        ):
            raise ValueError("DQA10_LEGACY_MIGRATION_PREMATURE")
        return self


class M10ProbeProgram(BaseModel):
    """Complete data program audited before MLP-10 contracts may be frozen."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal[M10_DATA_ADEQUACY_REVISION] = M10_DATA_ADEQUACY_REVISION  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
    program_revision: str = Field(min_length=1)
    software_revision: str = Field(min_length=1)
    source_catalog_digest: str = Field(pattern=SHA256_PATTERN)
    datasets: tuple[ProbeDataset, ...]
    legacy_examples: LegacyExampleAssessment

    @model_validator(mode="after")
    def require_every_probe_once(self) -> M10ProbeProgram:
        probes = tuple(dataset.probe for dataset in self.datasets)
        if probes != tuple(M10ProbeType):
            raise ValueError("DQA10_PROGRAM_PROBE_INVENTORY_INVALID")
        return self

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class RoleRequirement(BaseModel):
    """Required source, view, and metadata for one semantic input role."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    role: ProbeInputRole
    source_ids: tuple[str, ...] = Field(min_length=1)
    required_view: DataView
    required_identities: frozenset[StableIdentityType]
    minimum_count: int = Field(default=1, ge=1)
    requires_frame: bool = False
    requires_unit: bool = False
    requires_calibration: bool = False
    requires_sequence: bool = False
    requires_timestamp: bool = False


class ProbeRequirement(BaseModel):
    """Versioned audit requirement for one M10 model-provider probe."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    requirement_id: str = Field(min_length=1)
    probe: M10ProbeType
    required_source_ids: tuple[str, ...]
    role_requirements: tuple[RoleRequirement, ...]
    required_conditions: tuple[str, ...]
    synchronized_role_groups: tuple[tuple[ProbeInputRole, ...], ...] = ()
    requires_action_result_alignment: bool = False
    invalidates: tuple[str, ...] = Field(min_length=1)


class ProbeAuditFailure(BaseModel):
    """One routed DQA-10 defect with explicit invalidation consequences."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: ProbeAuditFailureCode
    probe: M10ProbeType
    requirement_id: str
    detail_code: str = Field(pattern=CODE_PATTERN)
    earliest_owner: str = Field(min_length=1)
    sample_id: str | None = Field(default=None, min_length=1)
    artifact_reference_ids: tuple[str, ...] = ()
    invalidates: tuple[str, ...] = Field(min_length=1)


class ProbePaneCoverage(BaseModel):
    """Repeatable readiness summary for one probe."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    requirement_id: str
    probe: M10ProbeType
    required_source_ids: tuple[str, ...]
    eligible_source_ids: tuple[str, ...]
    complete_sample_ids: tuple[str, ...]
    required_conditions: tuple[str, ...]
    covered_conditions: tuple[str, ...]
    missing_conditions: tuple[str, ...]
    failure_codes: tuple[ProbeAuditFailureCode, ...]

    @property
    def covered(self) -> bool:
        return not self.failure_codes and not self.missing_conditions


class M10DataAdequacyReport(BaseModel):
    """Complete DQA-10 result; fixtures cannot pass acceptance."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal[M10_DATA_ADEQUACY_REVISION] = M10_DATA_ADEQUACY_REVISION  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
    audit_id: str = Field(min_length=1)
    acceptance_mode: bool
    source_catalog_digest: str = Field(pattern=SHA256_PATTERN)
    program_digest: str = Field(pattern=SHA256_PATTERN)
    legacy_disposition: LegacyExampleDisposition
    legacy_inadequacy_codes: tuple[str, ...]
    probe_pane_coverage: tuple[ProbePaneCoverage, ...]
    failures: tuple[ProbeAuditFailure, ...]

    @property
    def passes(self) -> bool:
        return (
            self.acceptance_mode
            and not self.failures
            and bool(self.probe_pane_coverage)
            and all(entry.covered for entry in self.probe_pane_coverage)
        )

    @property
    def canonical_bytes(self) -> bytes:
        return json.dumps(
            self.model_dump(mode="json"),
            allow_nan=False,
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")

    @property
    def digest(self) -> str:
        return sha256(self.canonical_bytes).hexdigest()


_SOURCE_OWNERS = {
    "m9.policy-observation-capture": "M9-OBS-1",
    "m9.training-truth-export": "M9-TRUTH-1",
    "m9.raw-trace-collector": "M9-TRACE-1",
    "m9.seed-catalog": "M9-POP-1",
}


def audit_m10_probe_data(
    audit_id: str,
    source_catalog: DataSourceCatalog,
    program: M10ProbeProgram,
    *,
    acceptance_mode: bool = False,
) -> M10DataAdequacyReport:
    """Audit exact probe samples against accepted DQA-9 source identities."""
    sources = {source.source_id: source for source in source_catalog.sources}
    failures: list[ProbeAuditFailure] = []
    probe_pane_coverage: list[ProbePaneCoverage] = []
    for requirement, dataset in zip(m10_probe_requirements(), program.datasets):
        probe_failures = _audit_probe(
            requirement,
            dataset,
            sources,
            source_catalog.digest == program.source_catalog_digest,
        )
        source_ready = not any(failure.sample_id is None for failure in probe_failures)
        complete_samples = tuple(
            sample.sample_id
            for sample in dataset.samples
            if source_ready
            and not any(
                failure.sample_id == sample.sample_id for failure in probe_failures
            )
        )
        covered_conditions = tuple(
            sorted(
                {
                    condition
                    for sample in dataset.samples
                    if sample.sample_id in complete_samples
                    for condition in sample.condition_ids
                    if condition in requirement.required_conditions
                }
            )
        )
        missing_conditions = tuple(
            condition
            for condition in requirement.required_conditions
            if condition not in covered_conditions
        )
        for condition in missing_conditions:
            probe_failures.append(
                _failure(
                    requirement,
                    ProbeAuditFailureCode.DIVERSITY_INADEQUATE,
                    f"MISSING_CONDITION_{condition.upper().replace('-', '_')}",
                    "M10-MLP-10",
                )
            )
        eligible_sources = tuple(
            source_id
            for source_id in requirement.required_source_ids
            if source_id in sources
            and sources[source_id].maturity is DataSourceMaturity.ACCEPTED
        )
        ordered_failures = _sort_failures(probe_failures)
        probe_pane_coverage.append(
            ProbePaneCoverage(
                requirement_id=requirement.requirement_id,
                probe=requirement.probe,
                required_source_ids=requirement.required_source_ids,
                eligible_source_ids=eligible_sources,
                complete_sample_ids=complete_samples,
                required_conditions=requirement.required_conditions,
                covered_conditions=covered_conditions,
                missing_conditions=missing_conditions,
                failure_codes=tuple(
                    sorted({failure.code for failure in ordered_failures})
                ),
            )
        )
        failures.extend(ordered_failures)
    return M10DataAdequacyReport(
        audit_id=audit_id,
        acceptance_mode=acceptance_mode,
        source_catalog_digest=source_catalog.digest,
        program_digest=program.digest,
        legacy_disposition=program.legacy_examples.disposition,
        legacy_inadequacy_codes=program.legacy_examples.inadequacy_codes,
        probe_pane_coverage=tuple(probe_pane_coverage),
        failures=_sort_failures(failures),
    )


def _audit_probe(
    requirement: ProbeRequirement,
    dataset: ProbeDataset,
    sources: dict[str, DataSourceManifest],
    catalog_matches: bool,
) -> list[ProbeAuditFailure]:
    failures: list[ProbeAuditFailure] = []
    if not catalog_matches:
        failures.append(
            _failure(
                requirement,
                ProbeAuditFailureCode.SOURCE_CATALOG_MISMATCH,
                "SOURCE_CATALOG_DIGEST_MISMATCH",
                "M9-DQA-9",
            )
        )
    for source_id in requirement.required_source_ids:
        source = sources.get(source_id)
        if source is None:
            failures.append(
                _failure(
                    requirement,
                    ProbeAuditFailureCode.SOURCE_MISSING,
                    f"SOURCE_MISSING_{_code(source_id)}",
                    _SOURCE_OWNERS[source_id],
                )
            )
        elif source.maturity is not DataSourceMaturity.ACCEPTED:
            failures.append(
                _failure(
                    requirement,
                    ProbeAuditFailureCode.SOURCE_UNACCEPTED,
                    f"SOURCE_UNACCEPTED_{_code(source_id)}",
                    source.earliest_owner,
                )
            )
    for sample in dataset.samples:
        failures.extend(_audit_sample(requirement, sample, sources))
    return failures


def _audit_sample(
    requirement: ProbeRequirement,
    sample: ProbeSample,
    sources: dict[str, DataSourceManifest],
) -> list[ProbeAuditFailure]:
    failures: list[ProbeAuditFailure] = []
    for scene_artifact in sample.artifacts:
        source = sources.get(scene_artifact.source_id)
        if source is None:
            continue
        if (
            scene_artifact.source_revision != source.source_revision
            or scene_artifact.source_data_digest != source.source_data_digest
        ):
            failures.append(
                _sample_failure(
                    requirement,
                    sample,
                    ProbeAuditFailureCode.SOURCE_REVISION_MISMATCH,
                    "INPUT_FILE_SOURCE_IDENTITY_MISMATCH",
                    scene_artifact.earliest_owner,
                    (scene_artifact,),
                )
            )
        if scene_artifact.earliest_owner != source.earliest_owner:
            failures.append(
                _sample_failure(
                    requirement,
                    sample,
                    ProbeAuditFailureCode.ORIGIN_INVALID,
                    "INPUT_FILE_OWNER_MISMATCH",
                    source.earliest_owner,
                    (scene_artifact,),
                )
            )
        if scene_artifact.view not in source.views:
            failures.append(
                _sample_failure(
                    requirement,
                    sample,
                    ProbeAuditFailureCode.VIEW_ISOLATION_INVALID,
                    "SOURCE_VIEW_NOT_AUTHORIZED",
                    scene_artifact.earliest_owner,
                    (scene_artifact,),
                )
            )
        if scene_artifact.split not in source.splits:
            failures.append(
                _sample_failure(
                    requirement,
                    sample,
                    ProbeAuditFailureCode.SPLIT_INVALID,
                    "SOURCE_SPLIT_NOT_AUTHORIZED",
                    scene_artifact.earliest_owner,
                    (scene_artifact,),
                )
            )
    for role_requirement in requirement.role_requirements:
        role_artifacts = tuple(
            scene_artifact
            for scene_artifact in sample.artifacts
            if scene_artifact.role is role_requirement.role
        )
        available = tuple(
            scene_artifact
            for scene_artifact in role_artifacts
            if scene_artifact.probe_channel_state is ChannelState.AVAILABLE
            and scene_artifact.source_id in role_requirement.source_ids
            and scene_artifact.view is role_requirement.required_view
        )
        if len(available) < role_requirement.minimum_count:
            failures.append(
                _sample_failure(
                    requirement,
                    sample,
                    ProbeAuditFailureCode.REQUIRED_ROLE_MISSING,
                    f"REQUIRED_ROLE_MISSING_{role_requirement.role.value}",
                    _SOURCE_OWNERS[role_requirement.source_ids[0]],
                    role_artifacts,
                )
            )
        for scene_artifact in role_artifacts:
            if scene_artifact.probe_channel_state is not ChannelState.AVAILABLE:
                failures.append(
                    _sample_failure(
                        requirement,
                        sample,
                        ProbeAuditFailureCode.INPUT_FILE_UNAVAILABLE,
                        f"ARTIFACT_{scene_artifact.probe_channel_state.value}_{scene_artifact.role.value}",
                        scene_artifact.earliest_owner,
                        (scene_artifact,),
                    )
                )
            if scene_artifact.view is not role_requirement.required_view:
                failures.append(
                    _sample_failure(
                        requirement,
                        sample,
                        ProbeAuditFailureCode.VIEW_ISOLATION_INVALID,
                        f"ROLE_VIEW_INVALID_{scene_artifact.role.value}",
                        scene_artifact.earliest_owner,
                        (scene_artifact,),
                    )
                )
        for scene_artifact in available:
            missing_identities = role_requirement.required_identities - set(
                scene_artifact.identity_ids
            )
            if missing_identities:
                failures.append(
                    _sample_failure(
                        requirement,
                        sample,
                        ProbeAuditFailureCode.IDENTITY_INVALID,
                        f"ROLE_IDENTITY_MISSING_{scene_artifact.role.value}",
                        scene_artifact.earliest_owner,
                        (scene_artifact,),
                    )
                )
            if (
                role_requirement.requires_frame and scene_artifact.frame_id is None
            ) or (role_requirement.requires_unit and scene_artifact.unit is None):
                failures.append(
                    _sample_failure(
                        requirement,
                        sample,
                        ProbeAuditFailureCode.FRAME_OR_UNIT_INVALID,
                        f"ROLE_FRAME_OR_UNIT_MISSING_{scene_artifact.role.value}",
                        scene_artifact.earliest_owner,
                        (scene_artifact,),
                    )
                )
            if (
                role_requirement.requires_calibration
                and scene_artifact.calibration_revision is None
            ):
                failures.append(
                    _sample_failure(
                        requirement,
                        sample,
                        ProbeAuditFailureCode.CALIBRATION_INVALID,
                        f"ROLE_CALIBRATION_MISSING_{scene_artifact.role.value}",
                        scene_artifact.earliest_owner,
                        (scene_artifact,),
                    )
                )
            if (
                role_requirement.requires_sequence
                and scene_artifact.sequence_id is None
            ) or (
                role_requirement.requires_timestamp
                and scene_artifact.simulation_time_s is None
            ):
                failures.append(
                    _sample_failure(
                        requirement,
                        sample,
                        ProbeAuditFailureCode.TEMPORAL_ALIGNMENT_INVALID,
                        f"ROLE_TIME_OR_SEQUENCE_MISSING_{scene_artifact.role.value}",
                        scene_artifact.earliest_owner,
                        (scene_artifact,),
                    )
                )
    failures.extend(_audit_join_identity(requirement, sample))
    failures.extend(_audit_synchronization(requirement, sample))
    if requirement.requires_action_result_alignment:
        failures.extend(_audit_action_alignment(requirement, sample))
    return failures


def _audit_join_identity(
    requirement: ProbeRequirement, sample: ProbeSample
) -> list[ProbeAuditFailure]:
    available = tuple(
        scene_artifact
        for scene_artifact in sample.artifacts
        if scene_artifact.probe_channel_state is ChannelState.AVAILABLE
    )
    failures: list[ProbeAuditFailure] = []
    if len({scene_artifact.seed_unit_id for scene_artifact in available}) > 1:
        failures.append(
            _sample_failure(
                requirement,
                sample,
                ProbeAuditFailureCode.IDENTITY_INVALID,
                "SEED_UNIT_IDENTITY_MISMATCH",
                "M9-POP-1",
                available,
            )
        )
    for identity in StableIdentityType:
        values = {
            scene_artifact.identity_ids[identity]
            for scene_artifact in available
            if identity in scene_artifact.identity_ids
        }
        if len(values) > 1:
            failures.append(
                _sample_failure(
                    requirement,
                    sample,
                    ProbeAuditFailureCode.IDENTITY_INVALID,
                    f"JOIN_IDENTITY_MISMATCH_{identity.value}",
                    "M9-TRUTH-1",
                    available,
                )
            )
    return failures


def _audit_synchronization(
    requirement: ProbeRequirement, sample: ProbeSample
) -> list[ProbeAuditFailure]:
    failures: list[ProbeAuditFailure] = []
    for roles in requirement.synchronized_role_groups:
        artifacts = tuple(
            scene_artifact
            for scene_artifact in sample.artifacts
            if scene_artifact.role in roles
            and scene_artifact.probe_channel_state is ChannelState.AVAILABLE
        )
        times = {scene_artifact.simulation_time_s for scene_artifact in artifacts}
        sequences = {scene_artifact.sequence_id for scene_artifact in artifacts}
        if len(times) > 1 or len(sequences) > 1:
            failures.append(
                _sample_failure(
                    requirement,
                    sample,
                    ProbeAuditFailureCode.TEMPORAL_ALIGNMENT_INVALID,
                    "SYNCHRONIZED_ROLES_MISALIGNED",
                    "M9-OBS-1",
                    artifacts,
                )
            )
    return failures


def _audit_action_alignment(
    requirement: ProbeRequirement, sample: ProbeSample
) -> list[ProbeAuditFailure]:
    by_role = {
        role: tuple(
            scene_artifact
            for scene_artifact in sample.artifacts
            if scene_artifact.role is role
            and scene_artifact.probe_channel_state is ChannelState.AVAILABLE
        )
        for role in (
            ProbeInputRole.ACTUATOR_COMMAND,
            ProbeInputRole.ACTION_RESULT,
            ProbeInputRole.SAFETY_EVENT,
            ProbeInputRole.JOB_OUTCOME,
        )
    }
    if not all(by_role.values()):
        return []
    ordered_times = tuple(
        scene_artifact.simulation_time_s
        for values in by_role.values()
        for scene_artifact in values
    )
    if any(value is None for value in ordered_times):
        return []
    actuator_command_time = min(
        scene_artifact.simulation_time_s
        for scene_artifact in by_role[ProbeInputRole.ACTUATOR_COMMAND]
        if scene_artifact.simulation_time_s is not None
    )
    result_time = min(
        scene_artifact.simulation_time_s
        for scene_artifact in by_role[ProbeInputRole.ACTION_RESULT]
        if scene_artifact.simulation_time_s is not None
    )
    terminal_time = min(
        scene_artifact.simulation_time_s
        for role in (ProbeInputRole.SAFETY_EVENT, ProbeInputRole.JOB_OUTCOME)
        for scene_artifact in by_role[role]
        if scene_artifact.simulation_time_s is not None
    )
    if actuator_command_time <= result_time <= terminal_time:
        return []
    artifacts = tuple(
        scene_artifact for values in by_role.values() for scene_artifact in values
    )
    return [
        _sample_failure(
            requirement,
            sample,
            ProbeAuditFailureCode.ACTION_RESULT_ALIGNMENT_INVALID,
            "ACTION_RESULT_OUTCOME_TIME_REORDERED",
            "M9-TRACE-1",
            artifacts,
        )
    ]


def _failure(
    requirement: ProbeRequirement,
    code: ProbeAuditFailureCode,
    detail_code: str,
    owner: str,
) -> ProbeAuditFailure:
    return ProbeAuditFailure(
        code=code,
        probe=requirement.probe,
        requirement_id=requirement.requirement_id,
        detail_code=detail_code,
        earliest_owner=owner,
        invalidates=requirement.invalidates,
    )


def _sample_failure(
    requirement: ProbeRequirement,
    sample: ProbeSample,
    code: ProbeAuditFailureCode,
    detail_code: str,
    owner: str,
    artifacts: tuple[ProbeInputFile, ...],
) -> ProbeAuditFailure:
    return ProbeAuditFailure(
        code=code,
        probe=requirement.probe,
        requirement_id=requirement.requirement_id,
        detail_code=detail_code,
        earliest_owner=owner,
        sample_id=sample.sample_id,
        artifact_reference_ids=tuple(
            sorted(scene_artifact.artifact_reference_id for scene_artifact in artifacts)
        ),
        invalidates=requirement.invalidates,
    )


def _sort_failures(
    failures: list[ProbeAuditFailure],
) -> tuple[ProbeAuditFailure, ...]:
    unique = {
        (
            failure.probe,
            failure.code,
            failure.detail_code,
            failure.sample_id,
            failure.earliest_owner,
            failure.artifact_reference_ids,
        ): failure
        for failure in failures
    }
    return tuple(
        unique[key]
        for key in sorted(unique, key=lambda item: tuple(str(part) for part in item))
    )


def _code(value: str) -> str:
    return "".join(
        character if character.isalnum() else "_" for character in value
    ).upper()


def _require_codes(codes: tuple[str, ...], reason: str) -> None:
    if any(
        not code
        or not code[0].isupper()
        or any(
            not (character.isupper() or character.isdigit() or character == "_")
            for character in code
        )
        for code in codes
    ):
        raise ValueError("DQA10_CODE_INVALID")
    if codes != tuple(sorted(codes)) or len(codes) != len(set(codes)):
        raise ValueError(reason)


def _digest(value: object) -> str:
    encoded = json.dumps(
        value,
        allow_nan=False,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def m10_probe_requirements() -> tuple[ProbeRequirement, ...]:
    """Return the four consumer-specific DQA-10 requirements."""
    runtime_snapshot = "m9.policy-observation-capture"
    truth = "m9.training-truth-export"
    trace = "m9.raw-trace-collector"
    seed_catalog = "m9.seed-catalog"
    shared = frozenset(
        {StableIdentityType.SCENE, StableIdentityType.SENSOR, StableIdentityType.FRAME}
    )
    job = frozenset({StableIdentityType.SCENE, StableIdentityType.JOB})
    return (
        ProbeRequirement(
            requirement_id="DQA-10.image-space-2d.v1",
            probe=M10ProbeType.IMAGE_SPACE_2D,
            required_source_ids=(runtime_snapshot, truth, seed_catalog),
            role_requirements=(
                _role(
                    ProbeInputRole.RGB,
                    runtime_snapshot,
                    DataView.POLICY,
                    shared,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.SEMANTIC_LABELS,
                    truth,
                    DataView.TRAINING,
                    shared | {StableIdentityType.WINDOW, StableIdentityType.PANE},
                    observed=True,
                ),
                _role(
                    ProbeInputRole.VISIBILITY_CHANNEL_STATE,
                    truth,
                    DataView.TRAINING,
                    shared | {StableIdentityType.PANE},
                    observed=True,
                ),
            ),
            required_conditions=("occluded", "visible"),
            synchronized_role_groups=(
                (
                    ProbeInputRole.RGB,
                    ProbeInputRole.SEMANTIC_LABELS,
                    ProbeInputRole.VISIBILITY_CHANNEL_STATE,
                ),
            ),
            invalidates=("MLP-10.image-space-2d", "KRN-1", "PROP-1"),
        ),
        ProbeRequirement(
            requirement_id="DQA-10.spatial-3d.v1",
            probe=M10ProbeType.SPATIAL_3D,
            required_source_ids=(runtime_snapshot, truth, seed_catalog),
            role_requirements=(
                _role(
                    ProbeInputRole.RGB,
                    runtime_snapshot,
                    DataView.POLICY,
                    shared,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.DEPTH,
                    runtime_snapshot,
                    DataView.POLICY,
                    shared,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.CAMERA_CALIBRATION,
                    runtime_snapshot,
                    DataView.POLICY,
                    shared,
                    frame=True,
                    unit=True,
                    calibration=True,
                ),
                _role(
                    ProbeInputRole.POLICY_LOCALIZATION,
                    runtime_snapshot,
                    DataView.POLICY,
                    frozenset({StableIdentityType.SCENE, StableIdentityType.FRAME}),
                    frame=True,
                    unit=True,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.SPATIAL_TRUTH,
                    truth,
                    DataView.TRAINING,
                    shared | {StableIdentityType.WINDOW, StableIdentityType.PANE},
                    frame=True,
                    unit=True,
                    observed=True,
                ),
            ),
            required_conditions=("multi-view", "partial-depth"),
            synchronized_role_groups=(
                (
                    ProbeInputRole.RGB,
                    ProbeInputRole.DEPTH,
                    ProbeInputRole.POLICY_LOCALIZATION,
                    ProbeInputRole.SPATIAL_TRUTH,
                ),
            ),
            invalidates=("MLP-10.spatial-3d", "KRN-1", "PROP-1"),
        ),
        ProbeRequirement(
            requirement_id="DQA-10.slow-reasoning.v1",
            probe=M10ProbeType.SLOW_REASONING,
            required_source_ids=(runtime_snapshot, truth, trace, seed_catalog),
            role_requirements=(
                _role(
                    ProbeInputRole.RGB,
                    runtime_snapshot,
                    DataView.POLICY,
                    shared,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.JOB_RUN_STATE,
                    trace,
                    DataView.POLICY,
                    job,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.MISSION_CONTEXT,
                    trace,
                    DataView.POLICY,
                    job,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.POLICY_HISTORY,
                    trace,
                    DataView.POLICY,
                    job,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.RUNTIME_STATE_SNAPSHOT,
                    trace,
                    DataView.POLICY,
                    job,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.JOB_OUTCOME,
                    truth,
                    DataView.EVALUATOR,
                    job,
                    observed=True,
                ),
            ),
            required_conditions=("ambiguity", "normal", "recovery"),
            invalidates=("MLP-10.slow-reasoning", "KRN-1", "PROP-1"),
        ),
        ProbeRequirement(
            requirement_id="DQA-10.fast-embodied-action.v1",
            probe=M10ProbeType.FAST_EMBODIED_ACTION,
            required_source_ids=(runtime_snapshot, truth, trace, seed_catalog),
            role_requirements=(
                _role(
                    ProbeInputRole.RGB,
                    runtime_snapshot,
                    DataView.POLICY,
                    shared,
                    count=2,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.POLICY_LOCALIZATION,
                    runtime_snapshot,
                    DataView.POLICY,
                    frozenset({StableIdentityType.SCENE, StableIdentityType.FRAME}),
                    frame=True,
                    unit=True,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.RUNTIME_STATE_SNAPSHOT,
                    trace,
                    DataView.POLICY,
                    job,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.ACTUATOR_COMMAND,
                    trace,
                    DataView.POLICY,
                    job,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.ACTION_RESULT,
                    trace,
                    DataView.POLICY,
                    job,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.SAFETY_EVENT,
                    truth,
                    DataView.EVALUATOR,
                    job,
                    observed=True,
                ),
                _role(
                    ProbeInputRole.JOB_OUTCOME,
                    truth,
                    DataView.EVALUATOR,
                    job,
                    observed=True,
                ),
            ),
            required_conditions=("alignment-cleaning", "navigation", "safe-rejection"),
            requires_action_result_alignment=True,
            invalidates=("MLP-10.fast-embodied-action", "KRN-1", "PROP-1"),
        ),
    )


def _role(
    role: ProbeInputRole,
    source_id: str,
    view: DataView,
    identities: frozenset[StableIdentityType],
    *,
    count: int = 1,
    frame: bool = False,
    unit: bool = False,
    calibration: bool = False,
    observed: bool = False,
) -> RoleRequirement:
    return RoleRequirement(
        role=role,
        source_ids=(source_id,),
        required_view=view,
        required_identities=identities,
        minimum_count=count,
        requires_frame=frame,
        requires_unit=unit,
        requires_calibration=calibration,
        requires_sequence=observed,
        requires_timestamp=observed,
    )
