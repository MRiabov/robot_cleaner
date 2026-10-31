"""Typed M10 evidence records for provider and policy experiments."""

from __future__ import annotations

import json
from enum import StrEnum
from hashlib import sha256
from math import isfinite
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

EVIDENCE_SCHEMA_REVISION = "m10-evid1-v2"
SHA256_PATTERN = r"^[0-9a-f]{64}$"
CODE_PATTERN = r"^[A-Z][A-Z0-9_]*$"


class ProviderKind(StrEnum):
    """True origin of one provider output."""

    MODEL_PROVIDER = "MODEL_PROVIDER"
    ORACLE_REFERENCE_POLICY = "ORACLE_REFERENCE_POLICY"
    RULE_BASED = "RULE_BASED"
    EPISODE_REPLAY = "EPISODE_REPLAY"
    STUB = "STUB"
    HYBRID = "HYBRID"


class ArtifactKind(StrEnum):
    """Persisted artifact roles used by EVID-1 records."""

    MODEL_INPUT = "MODEL_INPUT"
    PROVIDER_OUTPUT = "PROVIDER_OUTPUT"
    POLICY_DECISION = "POLICY_DECISION"
    POLICY_PROPOSAL = "POLICY_PROPOSAL"
    AUTHORIZED_PROPOSAL = "AUTHORIZED_PROPOSAL"
    JOB_EVENT = "JOB_EVENT"
    EVALUATION_REPORT = "EVALUATION_REPORT"


class EvidenceKind(StrEnum):
    """Record roles that may support one measured result."""

    INVOCATION = "INVOCATION"
    CAPABILITY = "CAPABILITY"
    POLICY_DECISION = "POLICY_DECISION"
    AUTHORIZATION = "AUTHORIZATION"
    JOB_OUTCOME = "JOB_OUTCOME"


class InvocationStatus(StrEnum):
    """Whether and how one provider invocation returned."""

    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    UNSUPPORTED = "UNSUPPORTED"
    NOT_RUN = "NOT_RUN"
    MISSING_RESULT = "MISSING_RESULT"


class ProviderFailureReason(StrEnum):
    """Stable provider-boundary failure categories."""

    UNAVAILABLE = "UNAVAILABLE"
    TIMEOUT = "TIMEOUT"
    INVALID_RESPONSE = "INVALID_RESPONSE"
    UNSUPPORTED_CAPABILITY = "UNSUPPORTED_CAPABILITY"
    NOT_REQUESTED = "NOT_REQUESTED"
    MISSING_RESULT = "MISSING_RESULT"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class EvidenceOriginRequirement(StrEnum):
    """Provider origin required by one capability claim."""

    MODEL_BACKED = "MODEL_BACKED"
    ORACLE_REFERENCE_POLICY = "ORACLE_REFERENCE_POLICY"
    RULE_BASED = "RULE_BASED"


class CapabilityOutcome(StrEnum):
    """Quality result for one provider-owned responsibility."""

    PASS = "PASS"
    FAIL = "FAIL"
    UNSUPPORTED = "UNSUPPORTED"
    NOT_EVALUATED = "NOT_EVALUATED"


class PolicyEffectOutcome(StrEnum):
    """Whether provider output changed a policy decision."""

    CHANGED = "CHANGED"
    UNCHANGED = "UNCHANGED"
    NOT_EVALUATED = "NOT_EVALUATED"


class AuthorizationOutcome(StrEnum):
    """Deterministic disposition of one bounded proposal."""

    ACCEPTED = "ACCEPTED"
    ACCEPTED_WITH_LIMIT = "ACCEPTED_WITH_LIMIT"
    REJECTED = "REJECTED"
    STOPPED = "STOPPED"
    SKIPPED = "SKIPPED"
    INTERVENTION_REQUIRED = "INTERVENTION_REQUIRED"
    MANUAL_FALLBACK_REQUIRED = "MANUAL_FALLBACK_REQUIRED"
    NOT_EVALUATED = "NOT_EVALUATED"


class JobOutcome(StrEnum):
    """Broad job result without pre-empting M21 qualification semantics."""

    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    INCOMPLETE = "INCOMPLETE"
    NOT_EVALUATED = "NOT_EVALUATED"


class ArtifactIdentity(BaseModel):
    """Content identity and safe reference for one persisted artifact."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    artifact_id: str = Field(min_length=1)
    artifact_kind: ArtifactKind
    revision: str = Field(min_length=1)
    sha256: str = Field(pattern=SHA256_PATTERN)
    storage_reference: str | None = Field(default=None, min_length=1)


class EvidenceReference(BaseModel):
    """Digest-bound reference to an evidence record."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    evidence_id: str = Field(min_length=1)
    record_kind: EvidenceKind
    reference_digest: str = Field(pattern=SHA256_PATTERN)
    storage_reference: str | None = Field(default=None, min_length=1)


class _ProviderIdentityBase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider_id: str = Field(min_length=1)


class ModelProviderIdentity(_ProviderIdentityBase):
    """Exact real-model execution identity."""

    provider_kind: Literal[ProviderKind.MODEL_PROVIDER] = ProviderKind.MODEL_PROVIDER
    model_revision: str = Field(min_length=1)
    weights_digest: str = Field(pattern=SHA256_PATTERN)
    license_id: str = Field(min_length=1)
    prompt_revision: str | None = Field(default=None, min_length=1)
    inference_configuration_digest: str = Field(pattern=SHA256_PATTERN)


class OracleProviderIdentity(_ProviderIdentityBase):
    """Exact simulator/evaluator oracle identity."""

    provider_kind: Literal[ProviderKind.ORACLE_REFERENCE_POLICY] = (
        ProviderKind.ORACLE_REFERENCE_POLICY
    )
    oracle_revision: str = Field(min_length=1)
    truth_query_revision: str = Field(min_length=1)


class DeterministicProviderIdentity(_ProviderIdentityBase):
    """Exact non-model algorithm and parameter identity."""

    provider_kind: Literal[ProviderKind.RULE_BASED] = ProviderKind.RULE_BASED
    algorithm_revision: str = Field(min_length=1)
    parameter_digest: str = Field(pattern=SHA256_PATTERN)


class ReplayProviderIdentity(_ProviderIdentityBase):
    """Recorded invocation replayed without new provider inference."""

    provider_kind: Literal[ProviderKind.EPISODE_REPLAY] = ProviderKind.EPISODE_REPLAY
    source_invocation_id: str = Field(min_length=1)
    replay_artifact: ArtifactIdentity

    @model_validator(mode="after")
    def require_provider_output_artifact(self) -> ReplayProviderIdentity:
        if self.replay_artifact.artifact_kind is not ArtifactKind.PROVIDER_OUTPUT:
            raise ValueError("EVID_REPLAY_ARTIFACT_KIND_INVALID")
        return self


class StubProviderIdentity(_ProviderIdentityBase):
    """Credential-free stub or worker fixture identity."""

    provider_kind: Literal[ProviderKind.STUB] = ProviderKind.STUB
    stub_revision: str = Field(min_length=1)
    configured_behavior_code: str = Field(pattern=CODE_PATTERN)


class HybridProviderIdentity(_ProviderIdentityBase):
    """Composition whose model-owned responsibilities remain explicit."""

    provider_kind: Literal[ProviderKind.HYBRID] = ProviderKind.HYBRID
    responsibility_map_revision: str = Field(min_length=1)
    component_invocation_ids: tuple[str, ...] = Field(min_length=2)
    model_owned_responsibility_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def require_canonical_unique_components(self) -> HybridProviderIdentity:
        if any(not invocation_id for invocation_id in self.component_invocation_ids):
            raise ValueError("EVID_HYBRID_COMPONENT_ID_EMPTY")
        if self.component_invocation_ids != tuple(
            sorted(self.component_invocation_ids)
        ) or len(self.component_invocation_ids) != len(
            set(self.component_invocation_ids)
        ):
            raise ValueError("EVID_HYBRID_COMPONENTS_NONCANONICAL")
        if any(
            not responsibility_id
            for responsibility_id in self.model_owned_responsibility_ids
        ):
            raise ValueError("EVID_HYBRID_RESPONSIBILITY_ID_EMPTY")
        if self.model_owned_responsibility_ids != tuple(
            sorted(self.model_owned_responsibility_ids)
        ) or len(self.model_owned_responsibility_ids) != len(
            set(self.model_owned_responsibility_ids)
        ):
            raise ValueError("EVID_HYBRID_MODEL_OWNERSHIP_NONCANONICAL")
        return self


ProviderIdentity = Annotated[
    ModelProviderIdentity
    | OracleProviderIdentity
    | DeterministicProviderIdentity
    | ReplayProviderIdentity
    | StubProviderIdentity
    | HybridProviderIdentity,
    Field(discriminator="provider_kind"),
]


class ExperimentProvenance(BaseModel):
    """Revisions needed to reproduce the non-provider experiment context."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    software_revision: str = Field(min_length=1)
    scenario_revision: str = Field(min_length=1)
    parameter_revision: str = Field(min_length=1)
    policy_revision: str = Field(min_length=1)
    data_revision: str | None = Field(default=None, min_length=1)
    random_seed: int | None = Field(default=None, ge=0)
    input_artifacts: tuple[ArtifactIdentity, ...] = ()

    @model_validator(mode="after")
    def require_canonical_unique_inputs(self) -> ExperimentProvenance:
        _require_canonical_unique_artifacts(
            self.input_artifacts, "EVID_PROVENANCE_INPUTS_NONCANONICAL"
        )
        return self


class ProviderFailure(BaseModel):
    """Structured provider failure without raw exception or secret leakage."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    reason: ProviderFailureReason
    retryable: bool
    reason_code: str = Field(pattern=CODE_PATTERN)


class InvocationResult(BaseModel):
    """Transport/execution result for one provider invocation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request_id: str = Field(min_length=1)
    request_digest: str = Field(pattern=SHA256_PATTERN)
    invocation_id: str = Field(min_length=1)
    invocation_digest: str = Field(pattern=SHA256_PATTERN)
    model_provider: ProviderIdentity
    status: InvocationStatus
    output_artifact: ArtifactIdentity | None = None
    failure: ProviderFailure | None = None
    measured_latency_ms: float | None = Field(default=None, ge=0.0)

    @field_validator("measured_latency_ms")
    @classmethod
    def require_finite_latency(cls, value: float | None) -> float | None:
        if value is not None and not isfinite(value):
            raise ValueError("EVID_INVOCATION_LATENCY_NONFINITE")
        return value

    @model_validator(mode="after")
    def validate_result_shape(self) -> InvocationResult:
        if self.status is InvocationStatus.COMPLETED:
            if self.output_artifact is None or self.failure is not None:
                raise ValueError("EVID_INVOCATION_COMPLETED_SHAPE_INVALID")
            if self.output_artifact.artifact_kind is not ArtifactKind.PROVIDER_OUTPUT:
                raise ValueError("EVID_INVOCATION_OUTPUT_KIND_INVALID")
            if self.measured_latency_ms is None:
                raise ValueError("EVID_INVOCATION_LATENCY_MISSING")
            return self
        if self.output_artifact is not None or self.failure is None:
            raise ValueError("EVID_INVOCATION_FAILURE_SHAPE_INVALID")
        expected_reason = {
            InvocationStatus.TIMED_OUT: ProviderFailureReason.TIMEOUT,
            InvocationStatus.UNSUPPORTED: ProviderFailureReason.UNSUPPORTED_CAPABILITY,
            InvocationStatus.NOT_RUN: ProviderFailureReason.NOT_REQUESTED,
            InvocationStatus.MISSING_RESULT: ProviderFailureReason.MISSING_RESULT,
        }.get(self.status)
        if expected_reason is not None and self.failure.reason is not expected_reason:
            raise ValueError("EVID_INVOCATION_STATUS_REASON_MISMATCH")
        if self.status in {InvocationStatus.FAILED, InvocationStatus.TIMED_OUT} and (
            self.measured_latency_ms is None
        ):
            raise ValueError("EVID_INVOCATION_LATENCY_MISSING")
        return self


class MetricMeasurement(BaseModel):
    """One finite measured value for a declared model responsibility."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    metric_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]*$")
    value: float
    unit: str = Field(min_length=1)
    sample_count: int = Field(ge=1)

    @field_validator("value")
    @classmethod
    def require_finite_value(cls, value: float) -> float:
        if not isfinite(value):
            raise ValueError("EVID_METRIC_VALUE_NONFINITE")
        return value


class CapabilityAssessment(BaseModel):
    """Quality result for one explicitly owned model/policy responsibility."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    responsibility_id: str = Field(min_length=1)
    required_origin: EvidenceOriginRequirement
    outcome: CapabilityOutcome
    metrics: tuple[MetricMeasurement, ...] = ()
    reason_codes: tuple[str, ...] = ()
    record_references: tuple[EvidenceReference, ...] = ()

    @model_validator(mode="after")
    def validate_assessment_shape(self) -> CapabilityAssessment:
        _require_canonical_unique_metrics(
            self.metrics, "EVID_CAPABILITY_METRICS_NONCANONICAL"
        )
        _require_canonical_unique_codes(
            self.reason_codes, "EVID_CAPABILITY_REASON_CODES_NONCANONICAL"
        )
        _require_canonical_unique_evidence(
            self.record_references, "EVID_CAPABILITY_REFERENCES_NONCANONICAL"
        )
        if self.outcome in {CapabilityOutcome.PASS, CapabilityOutcome.FAIL}:
            if not self.metrics or not self.record_references:
                raise ValueError("EVID_CAPABILITY_MEASUREMENT_MISSING")
        elif self.metrics or not self.reason_codes:
            raise ValueError("EVID_CAPABILITY_UNMEASURED_SHAPE_INVALID")
        return self


class PolicyDecisionEffect(BaseModel):
    """Whether provider output changed a downstream policy decision."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    outcome: PolicyEffectOutcome
    decision_kind: str | None = Field(default=None, min_length=1)
    baseline_decision: EvidenceReference | None = None
    candidate_decision: EvidenceReference | None = None
    reason_codes: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_policy_effect_shape(self) -> PolicyDecisionEffect:
        _require_canonical_unique_codes(
            self.reason_codes, "EVID_POLICY_REASON_CODES_NONCANONICAL"
        )
        if self.outcome is PolicyEffectOutcome.NOT_EVALUATED:
            if (
                self.decision_kind is not None
                or self.baseline_decision is not None
                or self.candidate_decision is not None
                or not self.reason_codes
            ):
                raise ValueError("EVID_POLICY_NOT_EVALUATED_SHAPE_INVALID")
        elif (
            self.decision_kind is None
            or self.baseline_decision is None
            or self.candidate_decision is None
        ):
            raise ValueError("EVID_POLICY_COMPARISON_MISSING")
        return self


class AuthorizationEvaluation(BaseModel):
    """Deterministic authorization result kept separate from model quality."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    outcome: AuthorizationOutcome
    proposed: EvidenceReference | None = None
    authorized: EvidenceReference | None = None
    reason_codes: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_authorization_shape(self) -> AuthorizationEvaluation:
        _require_canonical_unique_codes(
            self.reason_codes, "EVID_AUTHORIZATION_REASON_CODES_NONCANONICAL"
        )
        if self.outcome is AuthorizationOutcome.NOT_EVALUATED:
            if (
                self.proposed is not None
                or self.authorized is not None
                or not (self.reason_codes)
            ):
                raise ValueError("EVID_AUTHORIZATION_NOT_EVALUATED_SHAPE_INVALID")
        elif self.outcome in {
            AuthorizationOutcome.ACCEPTED,
            AuthorizationOutcome.ACCEPTED_WITH_LIMIT,
        }:
            if self.proposed is None or self.authorized is None:
                raise ValueError("EVID_AUTHORIZATION_ACCEPTED_SHAPE_INVALID")
            if (
                self.outcome is AuthorizationOutcome.ACCEPTED and self.reason_codes
            ) or (
                self.outcome is AuthorizationOutcome.ACCEPTED_WITH_LIMIT
                and not self.reason_codes
            ):
                raise ValueError("EVID_AUTHORIZATION_ACCEPTANCE_REASON_INVALID")
        elif (
            self.proposed is None
            or self.authorized is not None
            or not (self.reason_codes)
        ):
            raise ValueError("EVID_AUTHORIZATION_REJECTED_SHAPE_INVALID")
        return self


class JobEvaluation(BaseModel):
    """Broad job outcome without defining later qualification eligibility."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    outcome: JobOutcome
    job_id: str | None = Field(default=None, min_length=1)
    terminal_event: EvidenceReference | None = None
    reason_codes: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_job_shape(self) -> JobEvaluation:
        _require_canonical_unique_codes(
            self.reason_codes, "EVID_JOB_REASON_CODES_NONCANONICAL"
        )
        if self.outcome is JobOutcome.NOT_EVALUATED:
            if (
                self.job_id is not None
                or self.terminal_event is not None
                or not (self.reason_codes)
            ):
                raise ValueError("EVID_JOB_NOT_EVALUATED_SHAPE_INVALID")
        elif self.job_id is None or self.terminal_event is None:
            raise ValueError("EVID_JOB_TERMINAL_EVIDENCE_MISSING")
        elif self.outcome is JobOutcome.SUCCEEDED and self.reason_codes:
            raise ValueError("EVID_JOB_SUCCESS_REASON_INVALID")
        elif self.outcome is not JobOutcome.SUCCEEDED and not self.reason_codes:
            raise ValueError("EVID_JOB_FAILURE_REASON_MISSING")
        return self


class ExperimentResultRecord(BaseModel):
    """One complete, replayable view from invocation through job effect."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal[EVIDENCE_SCHEMA_REVISION] = EVIDENCE_SCHEMA_REVISION  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
    result_id: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    origin: ExperimentProvenance
    invocation: InvocationResult
    capability: CapabilityAssessment
    policy_effect: PolicyDecisionEffect
    authorization: AuthorizationEvaluation
    job: JobEvaluation
    artifacts: tuple[ArtifactIdentity, ...] = ()

    @model_validator(mode="after")
    def validate_cross_stage_consistency(self) -> ExperimentResultRecord:
        _require_canonical_unique_artifacts(
            self.artifacts, "EVID_RECORD_ARTIFACTS_NONCANONICAL"
        )
        if self.invocation.output_artifact is not None:
            persisted_output = next(
                (
                    artifact
                    for artifact in self.artifacts
                    if artifact.artifact_id
                    == self.invocation.output_artifact.artifact_id
                ),
                None,
            )
            if persisted_output != self.invocation.output_artifact:
                raise ValueError("EVID_INVOCATION_OUTPUT_NOT_PERSISTED")
        self._validate_capability_origin()
        completed = self.invocation.status is InvocationStatus.COMPLETED
        if (
            self.capability.outcome
            in {
                CapabilityOutcome.PASS,
                CapabilityOutcome.FAIL,
            }
            and not completed
        ):
            raise ValueError("EVID_CAPABILITY_REQUIRES_COMPLETED_INVOCATION")
        if (
            self.capability.outcome is CapabilityOutcome.UNSUPPORTED
            and self.invocation.status is not InvocationStatus.UNSUPPORTED
        ):
            raise ValueError("EVID_CAPABILITY_UNSUPPORTED_STATUS_MISMATCH")
        if not completed and self.invocation.status is not InvocationStatus.UNSUPPORTED:
            if self.capability.outcome is not CapabilityOutcome.NOT_EVALUATED:
                raise ValueError("EVID_CAPABILITY_MUST_BE_UNEVALUATED")
        if not completed and self.policy_effect.outcome is not (
            PolicyEffectOutcome.NOT_EVALUATED
        ):
            raise ValueError("EVID_POLICY_EFFECT_REQUIRES_COMPLETED_INVOCATION")
        if not completed and self.authorization.outcome is not (
            AuthorizationOutcome.NOT_EVALUATED
        ):
            raise ValueError("EVID_AUTHORIZATION_REQUIRES_COMPLETED_INVOCATION")
        return self

    def _validate_capability_origin(self) -> None:
        provider = self.invocation.model_provider
        required = self.capability.required_origin
        if required is EvidenceOriginRequirement.MODEL_BACKED:
            model_backed = provider.provider_kind is ProviderKind.MODEL_PROVIDER or (
                isinstance(provider, HybridProviderIdentity)
                and self.capability.responsibility_id
                in provider.model_owned_responsibility_ids
            )
            if not model_backed:
                raise ValueError("EVID_MODEL_ORIGIN_MISMATCH")
        elif (
            required is EvidenceOriginRequirement.ORACLE_REFERENCE_POLICY
            and provider.provider_kind is not (ProviderKind.ORACLE_REFERENCE_POLICY)
        ):
            raise ValueError("EVID_ORACLE_ORIGIN_MISMATCH")
        elif (
            required is EvidenceOriginRequirement.RULE_BASED
            and provider.provider_kind is not (ProviderKind.RULE_BASED)
        ):
            raise ValueError("EVID_DETERMINISTIC_ORIGIN_MISMATCH")

    @property
    def canonical_bytes(self) -> bytes:
        """Return stable finite JSON bytes for persistence and comparison."""
        return json.dumps(
            self.model_dump(mode="json"),
            allow_nan=False,
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")

    @property
    def digest(self) -> str:
        """Return the SHA-256 digest of the complete canonical record."""
        return sha256(self.canonical_bytes).hexdigest()


def _require_canonical_unique_codes(codes: tuple[str, ...], reason: str) -> None:
    if any(not _is_code(code) for code in codes):
        raise ValueError("EVID_REASON_CODE_INVALID")
    if codes != tuple(sorted(codes)) or len(codes) != len(set(codes)):
        raise ValueError(reason)


def _is_code(value: str) -> bool:
    return (
        bool(value)
        and value[0].isupper()
        and all(
            character.isupper() or character.isdigit() or character == "_"
            for character in value
        )
    )


def _require_canonical_unique_evidence(
    references: tuple[EvidenceReference, ...], reason: str
) -> None:
    evidence_ids = tuple(reference.evidence_id for reference in references)
    if evidence_ids != tuple(sorted(evidence_ids)) or len(evidence_ids) != len(
        set(evidence_ids)
    ):
        raise ValueError(reason)


def _require_canonical_unique_metrics(
    metrics: tuple[MetricMeasurement, ...], reason: str
) -> None:
    metric_ids = tuple(metric.metric_id for metric in metrics)
    if metric_ids != tuple(sorted(metric_ids)) or len(metric_ids) != len(
        set(metric_ids)
    ):
        raise ValueError(reason)


def _require_canonical_unique_artifacts(
    artifacts: tuple[ArtifactIdentity, ...], reason: str
) -> None:
    artifact_ids = tuple(artifact.artifact_id for artifact in artifacts)
    if artifact_ids != tuple(sorted(artifact_ids)) or len(artifact_ids) != len(
        set(artifact_ids)
    ):
        raise ValueError(reason)
