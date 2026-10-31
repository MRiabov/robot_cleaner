"""M9 DQA-9 common-source fixture audit machinery.

This audit routes inadequate sources; a fixture report can never certify M9 as
adequate for model or qualification work.
"""

from enum import StrEnum
from hashlib import sha256
from json import dumps

from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    PopulationSplit,
)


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


class DataConsumerGate(StrEnum):
    """Downstream consumer gates whose common supply is audited by DQA-9."""

    DQA_10 = "DQA-10"
    DQA_11 = "DQA-11"
    DQA_12 = "DQA-12"
    DQA_13 = "DQA-13"
    DQA_14 = "DQA-14"
    DQA_15 = "DQA-15"
    DQA_16 = "DQA-16"
    DQA_17 = "DQA-17"
    DQA_18 = "DQA-18"
    DQA_19 = "DQA-19"
    DQA_20 = "DQA-20"
    DQA_21 = "DQA-21"
    DQA_22 = "DQA-22"


class DataCapability(StrEnum):
    """Source properties shared by multiple later consumer-specific gates."""

    SOURCE_ORIGIN = "SOURCE_ORIGIN"
    CALIBRATED_OBSERVATION = "CALIBRATED_OBSERVATION"
    RECORD_READER = "RECORD_READER"
    SEMANTIC_LABELS = "SEMANTIC_LABELS"
    VISIBILITY_MISSINGNESS = "VISIBILITY_MISSINGNESS"
    SPATIAL_TRUTH = "SPATIAL_TRUTH"
    TEMPORAL_SEQUENCE = "TEMPORAL_SEQUENCE"
    OBSERVATION_ACTION_ALIGNMENT = "OBSERVATION_ACTION_ALIGNMENT"
    DYNAMIC_EVENTS = "DYNAMIC_EVENTS"
    FAULT_RECOVERY = "FAULT_RECOVERY"
    TERRAIN_SUPPORT_TRUTH = "TERRAIN_SUPPORT_TRUTH"
    CONTACT_RESOURCE_STATE = "CONTACT_RESOURCE_STATE"
    INSTRUCTION_CONTEXT = "INSTRUCTION_CONTEXT"
    TASK_DENOMINATOR = "TASK_DENOMINATOR"
    NEGATIVE_UNSAFE_EXAMPLES = "NEGATIVE_UNSAFE_EXAMPLES"
    SEALED_OUTCOMES = "SEALED_OUTCOMES"


class DataView(StrEnum):
    """Access boundary for one source's emitted records."""

    POLICY = "POLICY"
    TRAINING = "TRAINING"
    EVALUATOR = "EVALUATOR"


class DataSourceMaturity(StrEnum):
    """Evidence maturity; declarations cannot promote an unaccepted source."""

    FIXTURE = "FIXTURE"
    IMPLEMENTED_UNACCEPTED = "IMPLEMENTED_UNACCEPTED"
    ACCEPTED = "ACCEPTED"


_MATURITY_RANK = {
    DataSourceMaturity.FIXTURE: 0,
    DataSourceMaturity.IMPLEMENTED_UNACCEPTED: 1,
    DataSourceMaturity.ACCEPTED: 2,
}


class ConsumerDataRequirement(BaseModel):
    """Common upstream supply demanded by one later DQA consumer."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    requirement_id: str = Field(min_length=1)
    consumer_gate: DataConsumerGate
    earliest_owner: str = Field(min_length=1)
    source_ids: tuple[str, ...] = Field(min_length=1)
    required_capabilities: frozenset[DataCapability] = Field(min_length=1)
    required_splits: frozenset[PopulationSplit] = frozenset()
    required_views: frozenset[DataView] = frozenset()
    required_strata: frozenset[str] = frozenset()
    minimum_distinct_units: int = Field(ge=1)
    minimum_units_per_stratum: int = Field(ge=1)
    minimum_maturity: DataSourceMaturity = DataSourceMaturity.ACCEPTED
    requires_temporal_continuity: bool = False
    requires_repeatable_generation: bool = True
    requires_outcome_sealing: bool = False

    @model_validator(mode="after")
    def require_unique_source_ids(self) -> "ConsumerDataRequirement":
        if len(self.source_ids) != len(set(self.source_ids)):
            raise ValueError("DQA_REQUIREMENT_SOURCE_DUPLICATE")
        return self

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))

    @field_serializer(
        "required_capabilities",
        "required_splits",
        "required_views",
        "required_strata",
    )
    def serialize_requirement_sets(
        self, value: frozenset[object]
    ) -> tuple[object, ...]:
        return tuple(sorted(value, key=str))


class DataSourceManifest(BaseModel):
    """Measured artifact or generator capability supplied by its owning batch."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    source_id: str = Field(min_length=1)
    earliest_owner: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    evidence_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    maturity: DataSourceMaturity
    acceptance_evidence_reference: str | None = Field(default=None, min_length=1)
    capabilities: frozenset[DataCapability] = Field(min_length=1)
    splits: frozenset[PopulationSplit] = frozenset()
    views: frozenset[DataView] = frozenset()
    unit_ids: frozenset[str] = Field(min_length=1)
    stratum_unit_ids: dict[str, frozenset[str]] = Field(default_factory=dict)
    temporal_continuity: bool = False
    repeatable_generation: bool = False
    generator_revision: str | None = Field(default=None, min_length=1)
    view_isolation_verified: bool = False
    outcomes_sealed: bool = False

    @model_validator(mode="after")
    def require_revision_for_repeatable_generation(self) -> "DataSourceManifest":
        if self.repeatable_generation and self.generator_revision is None:
            raise ValueError("DQA_SOURCE_GENERATOR_REVISION_MISSING")
        if (
            self.maturity is DataSourceMaturity.ACCEPTED
            and self.acceptance_evidence_reference is None
        ):
            raise ValueError("DQA_SOURCE_ACCEPTANCE_EVIDENCE_MISSING")
        if (
            self.maturity is not DataSourceMaturity.ACCEPTED
            and self.acceptance_evidence_reference is not None
        ):
            raise ValueError("DQA_SOURCE_ACCEPTANCE_EVIDENCE_PREMATURE")
        unknown_units = {
            unit_id
            for unit_ids in self.stratum_unit_ids.values()
            for unit_id in unit_ids
            if unit_id not in self.unit_ids
        }
        if unknown_units:
            raise ValueError("DQA_SOURCE_STRATUM_UNIT_UNKNOWN")
        return self

    @field_serializer("capabilities", "splits", "views", "unit_ids")
    def serialize_source_sets(self, value: frozenset[object]) -> tuple[object, ...]:
        return tuple(sorted(value, key=str))

    @field_serializer("stratum_unit_ids")
    def serialize_stratum_units(
        self, value: dict[str, frozenset[str]]
    ) -> dict[str, tuple[str, ...]]:
        return {
            stratum: tuple(sorted(unit_ids))
            for stratum, unit_ids in sorted(value.items())
        }


class DataSourceCatalog(BaseModel):
    """Versioned source inventory supplied to the downstream DQA preflight."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    catalog_revision: str = Field(min_length=1)
    sources: tuple[DataSourceManifest, ...]

    @model_validator(mode="after")
    def require_unique_source_ids(self) -> "DataSourceCatalog":
        _require_unique(self.sources, "source_id", "DQA_SOURCE_DUPLICATE")
        return self

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class RequirementCoverage(BaseModel):
    """Deterministic explanation of one requirement's supplied and missing data."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    requirement_id: str
    consumer_gate: DataConsumerGate
    requirement_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapped_source_ids: tuple[str, ...]
    eligible_source_ids: tuple[str, ...]
    missing_source_ids: tuple[str, ...]
    missing_capabilities: tuple[DataCapability, ...]
    missing_splits: tuple[PopulationSplit, ...]
    missing_views: tuple[DataView, ...]
    missing_strata: tuple[str, ...]
    stratum_unit_counts: dict[str, int]
    distinct_unit_count: int = Field(ge=0)
    failure_codes: tuple[DataAdequacyFailureCode, ...]

    @property
    def covered(self) -> bool:
        return not self.failure_codes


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
    requirement_coverage: tuple[RequirementCoverage, ...] = ()

    @property
    def passes(self) -> bool:
        """Only complete, non-fixture evidence can pass an adequacy gate."""
        return (
            not self.fixture_only
            and not self.failures
            and bool(self.requirement_coverage)
        )

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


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


def audit_consumer_data_supply(
    audit_id: str,
    requirements: tuple[ConsumerDataRequirement, ...],
    sources: tuple[DataSourceManifest, ...],
    *,
    fixture_only: bool = True,
) -> DataAdequacyReport:
    """Audit explicit downstream demand against accepted source capabilities."""
    _require_unique(requirements, "requirement_id", "DQA_REQUIREMENT_DUPLICATE")
    _require_unique(sources, "source_id", "DQA_SOURCE_DUPLICATE")
    sources_by_id = {source.source_id: source for source in sources}
    requirement_coverage: list[RequirementCoverage] = []
    failures: list[DataAdequacyFailure] = []
    for requirement in requirements:
        entry, entry_failures = _audit_requirement(requirement, sources_by_id)
        requirement_coverage.append(entry)
        failures.extend(entry_failures)
    return DataAdequacyReport(
        audit_id=audit_id,
        fixture_only=fixture_only,
        failures=tuple(failures),
        requirement_coverage=tuple(requirement_coverage),
    )


def _audit_requirement(
    requirement: ConsumerDataRequirement,
    sources_by_id: dict[str, DataSourceManifest],
) -> tuple[RequirementCoverage, tuple[DataAdequacyFailure, ...]]:
    mapped = tuple(
        sources_by_id[source_id]
        for source_id in requirement.source_ids
        if source_id in sources_by_id
    )
    missing_source_ids = tuple(
        source_id
        for source_id in requirement.source_ids
        if source_id not in sources_by_id
    )
    eligible = tuple(
        source
        for source in mapped
        if _MATURITY_RANK[source.maturity]
        >= _MATURITY_RANK[requirement.minimum_maturity]
    )
    capabilities = frozenset(
        capability for source in eligible for capability in source.capabilities
    )
    splits = frozenset(split for source in eligible for split in source.splits)
    views = frozenset(view for source in eligible for view in source.views)
    unit_ids = frozenset(unit_id for source in eligible for unit_id in source.unit_ids)
    stratum_unit_counts = {
        stratum: len(
            {
                unit_id
                for source in eligible
                for unit_id in source.stratum_unit_ids.get(stratum, frozenset())
            }
        )
        for stratum in sorted(requirement.required_strata)
    }
    missing_capabilities = tuple(
        sorted(requirement.required_capabilities - capabilities)
    )
    missing_splits = tuple(sorted(requirement.required_splits - splits))
    missing_views = tuple(sorted(requirement.required_views - views))
    missing_strata = tuple(
        stratum
        for stratum, count in stratum_unit_counts.items()
        if count < requirement.minimum_units_per_stratum
    )
    distinct_unit_count = len(unit_ids)
    failure_codes: list[DataAdequacyFailureCode] = []
    if (
        missing_source_ids
        or len(eligible) != len(mapped)
        or missing_capabilities
        or missing_splits
        or (
            requirement.requires_repeatable_generation
            and not all(source.repeatable_generation for source in eligible)
        )
    ):
        failure_codes.append(DataAdequacyFailureCode.SOURCE_COVERAGE_INADEQUATE)
    if missing_views or any(
        DataView.POLICY in source.views
        and DataView.EVALUATOR in source.views
        and not source.view_isolation_verified
        for source in eligible
    ):
        failure_codes.append(DataAdequacyFailureCode.LABEL_OR_TRUTH_INVALID)
    if missing_strata:
        failure_codes.append(DataAdequacyFailureCode.DIVERSITY_INADEQUATE)
    if distinct_unit_count < requirement.minimum_distinct_units:
        failure_codes.append(DataAdequacyFailureCode.STATISTICAL_POWER_INADEQUATE)
    if requirement.requires_temporal_continuity and not any(
        source.temporal_continuity for source in eligible
    ):
        failure_codes.append(DataAdequacyFailureCode.TEMPORAL_ALIGNMENT_INVALID)
    if requirement.requires_outcome_sealing and not any(
        source.outcomes_sealed and DataCapability.SEALED_OUTCOMES in source.capabilities
        for source in eligible
    ):
        failure_codes.append(DataAdequacyFailureCode.SPLIT_LEAKAGE)
    unique_codes = tuple(dict.fromkeys(failure_codes))
    coverage = RequirementCoverage(
        requirement_id=requirement.requirement_id,
        consumer_gate=requirement.consumer_gate,
        requirement_digest=requirement.digest,
        mapped_source_ids=tuple(source.source_id for source in mapped),
        eligible_source_ids=tuple(source.source_id for source in eligible),
        missing_source_ids=missing_source_ids,
        missing_capabilities=missing_capabilities,
        missing_splits=missing_splits,
        missing_views=missing_views,
        missing_strata=missing_strata,
        stratum_unit_counts=stratum_unit_counts,
        distinct_unit_count=distinct_unit_count,
        failure_codes=unique_codes,
    )
    affected_digest = mapped[0].evidence_digest if mapped else requirement.digest
    failures = tuple(
        DataAdequacyFailure(
            code=code,
            requirement_id=requirement.requirement_id,
            artifact_digest=affected_digest,
            earliest_owner=requirement.earliest_owner,
        )
        for code in unique_codes
    )
    return coverage, failures


def _require_unique(items: tuple[BaseModel, ...], field: str, reason: str) -> None:
    values = tuple(getattr(item, field) for item in items)
    if len(values) != len(set(values)):
        raise ValueError(reason)


def _digest(value: object) -> str:
    encoded = dumps(
        value, allow_nan=False, separators=(",", ":"), sort_keys=True
    ).encode()
    return sha256(encoded).hexdigest()
