"""Typed M10 experiment records for model-provider and policy experiments."""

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

EXPERIMENT_RECORD_SCHEMA_REVISION = "m10-evid1-v2"
SHA256_PATTERN = r"^[0-9a-f]{64}$"
CODE_PATTERN = r"^[A-Z][A-Z0-9_]*$"


class PredictionOriginType(StrEnum):
    """True origin of one prediction."""

    MODEL_PROVIDER = "MODEL_PROVIDER"
    ORACLE_REFERENCE_POLICY = "ORACLE_REFERENCE_POLICY"
    RULE_BASED = "RULE_BASED"
    EPISODE_REPLAY = "EPISODE_REPLAY"
    STUB = "STUB"
    HYBRID = "HYBRID"


class SceneArtifactsType(StrEnum):
    """Persisted roles of the scene artifacts used by EVID-1 records."""

    MODEL_PROVIDER_INPUT = "MODEL_PROVIDER_INPUT"
    MODEL_PROVIDER_OUTPUT = "MODEL_PROVIDER_OUTPUT"
    POLICY_DECISION = "POLICY_DECISION"
    POLICY_PROPOSAL = "POLICY_PROPOSAL"
    AUTHORIZED_POLICY_PROPOSAL = "AUTHORIZED_POLICY_PROPOSAL"
    JOB_EVENT = "JOB_EVENT"
    EVALUATION_REPORT = "EVALUATION_REPORT"


class EntryType(StrEnum):
    """Entry roles that may support one measured result."""

    INVOCATION = "INVOCATION"
    CAPABILITY = "CAPABILITY"
    POLICY_DECISION = "POLICY_DECISION"
    AUTHORIZATION = "AUTHORIZATION"
    JOB_OUTCOME = "JOB_OUTCOME"


class InvocationStatus(StrEnum):
    """Whether and how one prediction invocation returned."""

    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    UNSUPPORTED = "UNSUPPORTED"
    NOT_RUN = "NOT_RUN"
    MISSING_RESULT = "MISSING_RESULT"


class PredictionFailureReason(StrEnum):
    """Stable prediction failure categories."""

    UNAVAILABLE = "UNAVAILABLE"
    TIMEOUT = "TIMEOUT"
    INVALID_RESPONSE = "INVALID_RESPONSE"
    UNSUPPORTED_CAPABILITY = "UNSUPPORTED_CAPABILITY"
    NOT_REQUESTED = "NOT_REQUESTED"
    MISSING_RESULT = "MISSING_RESULT"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class PredictionOriginRequirement(StrEnum):
    """Prediction origin required by one capability claim."""

    MODEL_PROVIDER = "MODEL_PROVIDER"
    ORACLE_REFERENCE_POLICY = "ORACLE_REFERENCE_POLICY"
    RULE_BASED = "RULE_BASED"


class CapabilityOutcome(StrEnum):
    """Quality result for one responsibility owned by a prediction origin."""

    PASS = "PASS"
    FAIL = "FAIL"
    UNSUPPORTED = "UNSUPPORTED"
    NOT_EVALUATED = "NOT_EVALUATED"


class PolicyEffectOutcome(StrEnum):
    """Whether prediction output changed a policy decision."""

    CHANGED = "CHANGED"
    UNCHANGED = "UNCHANGED"
    NOT_EVALUATED = "NOT_EVALUATED"


class AuthorizationOutcome(StrEnum):
    """Repeatable disposition of one bounded policy proposal."""

    ACCEPTED = "ACCEPTED"
    ACCEPTED_WITH_LIMIT = "ACCEPTED_WITH_LIMIT"
    REJECTED = "REJECTED"
    STOPPED = "STOPPED"
    SKIPPED = "SKIPPED"
    INTERVENTION_REQUIRED = "INTERVENTION_REQUIRED"
    MANUAL_FALLBACK_REQUIRED = "MANUAL_FALLBACK_REQUIRED"
    NOT_EVALUATED = "NOT_EVALUATED"


class JobOutcome(StrEnum):
    """Broad job result without pre-empting M21 policy qualification semantics."""

    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    INCOMPLETE = "INCOMPLETE"
    NOT_EVALUATED = "NOT_EVALUATED"


class ArtifactReferenceIdentity(BaseModel):
    """Content identity and safe reference for one entry in the scene artifacts."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    artifact_reference_id: str = Field(min_length=1)
    artifact_reference_type: SceneArtifactsType
    revision: str = Field(min_length=1)
    sha256: str = Field(pattern=SHA256_PATTERN)
    storage_reference: str | None = Field(default=None, min_length=1)


class EntryReference(BaseModel):
    """Digest-bound reference to one entry of an experiment record."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    entry_id: str = Field(min_length=1)
    entry_type: EntryType
    reference_digest: str = Field(pattern=SHA256_PATTERN)
    storage_reference: str | None = Field(default=None, min_length=1)


class _PredictionOriginIdentityBase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    prediction_origin_id: str = Field(min_length=1)


class ModelProviderIdentity(_PredictionOriginIdentityBase):
    """Exact model-provider execution identity."""

    prediction_origin_type: Literal[PredictionOriginType.MODEL_PROVIDER] = (
        PredictionOriginType.MODEL_PROVIDER
    )
    model_provider_revision: str = Field(min_length=1)
    weights_digest: str = Field(pattern=SHA256_PATTERN)
    license_id: str = Field(min_length=1)
    prompt_revision: str | None = Field(default=None, min_length=1)
    inference_configuration_digest: str = Field(pattern=SHA256_PATTERN)


class OracleReferencePolicyIdentity(_PredictionOriginIdentityBase):
    """Exact simulator or evaluator oracle-truth identity."""

    prediction_origin_type: Literal[PredictionOriginType.ORACLE_REFERENCE_POLICY] = (
        PredictionOriginType.ORACLE_REFERENCE_POLICY
    )
    oracle_truth_revision: str = Field(min_length=1)
    truth_query_revision: str = Field(min_length=1)


class RuleBasedIdentity(_PredictionOriginIdentityBase):
    """Exact rule-based algorithm and parameter identity."""

    prediction_origin_type: Literal[PredictionOriginType.RULE_BASED] = (
        PredictionOriginType.RULE_BASED
    )
    algorithm_revision: str = Field(min_length=1)
    parameter_digest: str = Field(pattern=SHA256_PATTERN)


class EpisodeReplayIdentity(_PredictionOriginIdentityBase):
    """Recorded invocation replayed without new model-provider inference."""

    prediction_origin_type: Literal[PredictionOriginType.EPISODE_REPLAY] = (
        PredictionOriginType.EPISODE_REPLAY
    )
    source_invocation_id: str = Field(min_length=1)
    episode_replay_artifact_reference: ArtifactReferenceIdentity

    @model_validator(mode="after")
    def require_model_provider_output_artifact_reference(self) -> EpisodeReplayIdentity:
        if (
            self.episode_replay_artifact_reference.artifact_reference_type
            is not SceneArtifactsType.MODEL_PROVIDER_OUTPUT
        ):
            raise ValueError("EVID_EPISODE_REPLAY_ARTIFACT_REFERENCE_TYPE_INVALID")
        return self


class StubIdentity(_PredictionOriginIdentityBase):
    """Credential-free stub or worker fixture identity."""

    prediction_origin_type: Literal[PredictionOriginType.STUB] = (
        PredictionOriginType.STUB
    )
    stub_revision: str = Field(min_length=1)
    configured_behavior_code: str = Field(pattern=CODE_PATTERN)


class HybridIdentity(_PredictionOriginIdentityBase):
    """Composition whose model-provider-owned responsibilities remain explicit."""

    prediction_origin_type: Literal[PredictionOriginType.HYBRID] = (
        PredictionOriginType.HYBRID
    )
    responsibility_map_revision: str = Field(min_length=1)
    component_invocation_ids: tuple[str, ...] = Field(min_length=2)
    model_provider_owned_responsibility_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def require_canonical_unique_components(self) -> HybridIdentity:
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
            for responsibility_id in self.model_provider_owned_responsibility_ids
        ):
            raise ValueError("EVID_HYBRID_RESPONSIBILITY_ID_EMPTY")
        if self.model_provider_owned_responsibility_ids != tuple(
            sorted(self.model_provider_owned_responsibility_ids)
        ) or len(self.model_provider_owned_responsibility_ids) != len(
            set(self.model_provider_owned_responsibility_ids)
        ):
            raise ValueError("EVID_HYBRID_MODEL_PROVIDER_OWNERSHIP_NONCANONICAL")
        return self


PredictionOriginIdentity = Annotated[
    ModelProviderIdentity
    | OracleReferencePolicyIdentity
    | RuleBasedIdentity
    | EpisodeReplayIdentity
    | StubIdentity
    | HybridIdentity,
    Field(discriminator="prediction_origin_type"),
]


class ExperimentContext(BaseModel):
    """Revisions needed to reproduce the experiment context around a prediction origin."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    software_revision: str = Field(min_length=1)
    scenario_revision: str = Field(min_length=1)
    parameter_revision: str = Field(min_length=1)
    policy_revision: str = Field(min_length=1)
    data_revision: str | None = Field(default=None, min_length=1)
    random_seed: int | None = Field(default=None, ge=0)
    input_artifacts: tuple[ArtifactReferenceIdentity, ...] = ()

    @model_validator(mode="after")
    def require_canonical_unique_inputs(self) -> ExperimentContext:
        _require_canonical_unique_artifacts(
            self.input_artifacts, "EVID_EXPERIMENT_CONTEXT_INPUTS_NONCANONICAL"
        )
        return self


class PredictionFailure(BaseModel):
    """Structured prediction failure without raw exception or secret leakage."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    reason: PredictionFailureReason
    retryable: bool
    reason_code: str = Field(pattern=CODE_PATTERN)


class InvocationResult(BaseModel):
    """Transport/execution result for one prediction invocation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request_id: str = Field(min_length=1)
    request_digest: str = Field(pattern=SHA256_PATTERN)
    invocation_id: str = Field(min_length=1)
    invocation_digest: str = Field(pattern=SHA256_PATTERN)
    model_provider: PredictionOriginIdentity
    status: InvocationStatus
    output_artifact_reference: ArtifactReferenceIdentity | None = None
    failure: PredictionFailure | None = None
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
            if self.output_artifact_reference is None or self.failure is not None:
                raise ValueError("EVID_INVOCATION_COMPLETED_SHAPE_INVALID")
            if (
                self.output_artifact_reference.artifact_reference_type
                is not SceneArtifactsType.MODEL_PROVIDER_OUTPUT
            ):
                raise ValueError("EVID_INVOCATION_OUTPUT_TYPE_INVALID")
            if self.measured_latency_ms is None:
                raise ValueError("EVID_INVOCATION_LATENCY_MISSING")
            return self
        if self.output_artifact_reference is not None or self.failure is None:
            raise ValueError("EVID_INVOCATION_FAILURE_SHAPE_INVALID")
        expected_reason = {
            InvocationStatus.TIMED_OUT: PredictionFailureReason.TIMEOUT,
            InvocationStatus.UNSUPPORTED: PredictionFailureReason.UNSUPPORTED_CAPABILITY,
            InvocationStatus.NOT_RUN: PredictionFailureReason.NOT_REQUESTED,
            InvocationStatus.MISSING_RESULT: PredictionFailureReason.MISSING_RESULT,
        }.get(self.status)
        if expected_reason is not None and self.failure.reason is not expected_reason:
            raise ValueError("EVID_INVOCATION_STATUS_REASON_MISMATCH")
        if self.status in {InvocationStatus.FAILED, InvocationStatus.TIMED_OUT} and (
            self.measured_latency_ms is None
        ):
            raise ValueError("EVID_INVOCATION_LATENCY_MISSING")
        return self


class MetricMeasurement(BaseModel):
    """One finite measured value for a declared model-provider responsibility."""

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
    """Quality result for one explicitly owned model-provider or policy responsibility."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    responsibility_id: str = Field(min_length=1)
    required_origin: PredictionOriginRequirement
    outcome: CapabilityOutcome
    metrics: tuple[MetricMeasurement, ...] = ()
    reason_codes: tuple[str, ...] = ()
    entry_references: tuple[EntryReference, ...] = ()

    @model_validator(mode="after")
    def validate_assessment_shape(self) -> CapabilityAssessment:
        _require_canonical_unique_metrics(
            self.metrics, "EVID_CAPABILITY_METRICS_NONCANONICAL"
        )
        _require_canonical_unique_codes(
            self.reason_codes, "EVID_CAPABILITY_REASON_CODES_NONCANONICAL"
        )
        _require_canonical_unique_entries(
            self.entry_references, "EVID_CAPABILITY_REFERENCES_NONCANONICAL"
        )
        if self.outcome in {CapabilityOutcome.PASS, CapabilityOutcome.FAIL}:
            if not self.metrics or not self.entry_references:
                raise ValueError("EVID_CAPABILITY_MEASUREMENT_MISSING")
        elif self.metrics or not self.reason_codes:
            raise ValueError("EVID_CAPABILITY_UNMEASURED_SHAPE_INVALID")
        return self


class PolicyDecisionEffect(BaseModel):
    """Whether prediction output changed a downstream policy decision."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    outcome: PolicyEffectOutcome
    decision_type: str | None = Field(default=None, min_length=1)
    baseline_decision: EntryReference | None = None
    candidate_decision: EntryReference | None = None
    reason_codes: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_policy_effect_shape(self) -> PolicyDecisionEffect:
        _require_canonical_unique_codes(
            self.reason_codes, "EVID_POLICY_REASON_CODES_NONCANONICAL"
        )
        if self.outcome is PolicyEffectOutcome.NOT_EVALUATED:
            if (
                self.decision_type is not None
                or self.baseline_decision is not None
                or self.candidate_decision is not None
                or not self.reason_codes
            ):
                raise ValueError("EVID_POLICY_NOT_EVALUATED_SHAPE_INVALID")
        elif (
            self.decision_type is None
            or self.baseline_decision is None
            or self.candidate_decision is None
        ):
            raise ValueError("EVID_POLICY_COMPARISON_MISSING")
        return self


class AuthorizationEvaluation(BaseModel):
    """Repeatable authorization result kept separate from model-provider quality."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    outcome: AuthorizationOutcome
    proposed: EntryReference | None = None
    authorized: EntryReference | None = None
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
    """Broad job outcome without defining later policy qualification eligibility."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    outcome: JobOutcome
    job_id: str | None = Field(default=None, min_length=1)
    terminal_event: EntryReference | None = None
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
            raise ValueError("EVID_JOB_TERMINAL_ENTRY_MISSING")
        elif self.outcome is JobOutcome.SUCCEEDED and self.reason_codes:
            raise ValueError("EVID_JOB_SUCCESS_REASON_INVALID")
        elif self.outcome is not JobOutcome.SUCCEEDED and not self.reason_codes:
            raise ValueError("EVID_JOB_FAILURE_REASON_MISSING")
        return self


# pyrefly 1.4.0 rejects a module constant inside Literal; the alias keeps the line short
# enough for the ignore comment to sit on it.
_JOB_RECORD_SCHEMA = EXPERIMENT_RECORD_SCHEMA_REVISION


class ExperimentResultRecord(BaseModel):
    """One complete, replayable view from invocation through job effect."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal[_JOB_RECORD_SCHEMA] = _JOB_RECORD_SCHEMA  # pyrefly: ignore[not-a-type]
    result_id: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    origin: ExperimentContext
    invocation: InvocationResult
    capability: CapabilityAssessment
    policy_effect: PolicyDecisionEffect
    authorization: AuthorizationEvaluation
    job: JobEvaluation
    artifacts: tuple[ArtifactReferenceIdentity, ...] = ()

    @model_validator(mode="after")
    def validate_cross_phase_consistency(self) -> ExperimentResultRecord:
        _require_canonical_unique_artifacts(
            self.artifacts, "EVID_ENTRY_SCENE_ARTIFACTS_NONCANONICAL"
        )
        if self.invocation.output_artifact_reference is not None:
            persisted_output = next(
                (
                    artifact_reference
                    for artifact_reference in self.artifacts
                    if artifact_reference.artifact_reference_id
                    == self.invocation.output_artifact_reference.artifact_reference_id
                ),
                None,
            )
            if persisted_output != self.invocation.output_artifact_reference:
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
        prediction_origin = self.invocation.model_provider
        required = self.capability.required_origin
        if required is PredictionOriginRequirement.MODEL_PROVIDER:
            model_provider_backed = (
                prediction_origin.prediction_origin_type
                is PredictionOriginType.MODEL_PROVIDER
                or (
                    isinstance(prediction_origin, HybridIdentity)
                    and self.capability.responsibility_id
                    in prediction_origin.model_provider_owned_responsibility_ids
                )
            )
            if not model_provider_backed:
                raise ValueError("EVID_MODEL_PROVIDER_ORIGIN_MISMATCH")
        elif (
            required is PredictionOriginRequirement.ORACLE_REFERENCE_POLICY
            and prediction_origin.prediction_origin_type
            is not (PredictionOriginType.ORACLE_REFERENCE_POLICY)
        ):
            raise ValueError("EVID_ORACLE_REFERENCE_POLICY_ORIGIN_MISMATCH")
        elif (
            required is PredictionOriginRequirement.RULE_BASED
            and prediction_origin.prediction_origin_type
            is not (PredictionOriginType.RULE_BASED)
        ):
            raise ValueError("EVID_RULE_BASED_ORIGIN_MISMATCH")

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
        """Return the SHA-256 digest of the complete canonical experiment record."""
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


def _require_canonical_unique_entries(
    references: tuple[EntryReference, ...], reason: str
) -> None:
    entry_ids = tuple(reference.entry_id for reference in references)
    if entry_ids != tuple(sorted(entry_ids)) or len(entry_ids) != len(set(entry_ids)):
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
    artifacts: tuple[ArtifactReferenceIdentity, ...], reason: str
) -> None:
    artifact_reference_ids = tuple(
        artifact_reference.artifact_reference_id for artifact_reference in artifacts
    )
    if artifact_reference_ids != tuple(sorted(artifact_reference_ids)) or len(
        artifact_reference_ids
    ) != len(set(artifact_reference_ids)):
        raise ValueError(reason)
