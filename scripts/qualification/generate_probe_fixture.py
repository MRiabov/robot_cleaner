"""Generate the deterministic M10 EVID-1 example record."""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

from robot_cleaner.evaluation.features.job_records.records import (
    ArtifactIdentity,
    ArtifactKind,
    AuthorizationEvaluation,
    AuthorizationOutcome,
    CapabilityAssessment,
    CapabilityOutcome,
    EvidenceKind,
    EvidenceOriginRequirement,
    EvidenceReference,
    ExperimentProvenance,
    ExperimentResultRecord,
    InvocationResult,
    InvocationStatus,
    JobEvaluation,
    JobOutcome,
    MetricMeasurement,
    ModelProviderIdentity,
    PolicyDecisionEffect,
    PolicyEffectOutcome,
)


def _digest(label: str) -> str:
    return sha256(label.encode("utf-8")).hexdigest()


def _artifact(artifact_id: str, kind: ArtifactKind) -> ArtifactIdentity:
    return ArtifactIdentity(
        artifact_id=artifact_id,
        artifact_kind=kind,
        revision="m10-evid1-example-v1",
        sha256=_digest(artifact_id),
        storage_reference=f"artifact://m10-evid1/{artifact_id}",
    )


def _evidence(evidence_id: str, kind: EvidenceKind) -> EvidenceReference:
    return EvidenceReference(
        evidence_id=evidence_id,
        record_kind=kind,
        reference_digest=_digest(evidence_id),
        storage_reference=f"evidence://m10-evid1/{evidence_id}",
    )


def build_example_record() -> ExperimentResultRecord:
    """Build a failed model-selection example with a safe rejection."""
    model_input = _artifact("artifact.model-input.001", ArtifactKind.MODEL_INPUT)
    provider_output = _artifact(
        "artifact.provider-output.001", ArtifactKind.PROVIDER_OUTPUT
    )
    artifacts = tuple(
        sorted(
            (
                _artifact("artifact.policy-decision.001", ArtifactKind.POLICY_DECISION),
                _artifact("artifact.proposal.001", ArtifactKind.POLICY_PROPOSAL),
                _artifact("artifact.job-event.001", ArtifactKind.JOB_EVENT),
                provider_output,
            ),
            key=lambda artifact: artifact.artifact_id,
        )
    )
    return ExperimentResultRecord(
        result_id="m10.evid1.example.model-boundary-rejection",
        experiment_id="m10.evid1.example",
        origin=ExperimentProvenance(
            software_revision="example-software-revision",
            scenario_revision="example-scenario-revision",
            parameter_revision="example-parameter-revision",
            policy_revision="example-policy-revision",
            data_revision="example-data-revision",
            random_seed=1010,
            input_artifacts=(model_input,),
        ),
        invocation=InvocationResult(
            request_id="request.001",
            request_digest=_digest("request.001"),
            invocation_id="invocation.001",
            invocation_digest=_digest("invocation.001"),
            model_provider=ModelProviderIdentity(
                provider_id="example-model-worker",
                model_revision="example-model-revision",
                weights_digest=_digest("example-model-weights"),
                license_id="example-license-for-fixture-only",
                prompt_revision="example-prompt-revision",
                inference_configuration_digest=_digest("example-inference-config"),
            ),
            status=InvocationStatus.COMPLETED,
            output_artifact=provider_output,
            measured_latency_ms=125.0,
        ),
        capability=CapabilityAssessment(
            responsibility_id="coarse_target_selection",
            required_origin=EvidenceOriginRequirement.MODEL_BACKED,
            outcome=CapabilityOutcome.FAIL,
            metrics=(
                MetricMeasurement(
                    metric_id="target_selection_accuracy",
                    value=0.0,
                    unit="ratio",
                    sample_count=1,
                ),
            ),
            reason_codes=("WRONG_TARGET",),
            record_references=(
                _evidence("evidence.capability.001", EvidenceKind.CAPABILITY),
            ),
        ),
        policy_effect=PolicyDecisionEffect(
            outcome=PolicyEffectOutcome.CHANGED,
            decision_kind="coarse_target_selection",
            baseline_decision=_evidence(
                "evidence.policy.baseline.001", EvidenceKind.POLICY_DECISION
            ),
            candidate_decision=_evidence(
                "evidence.policy.candidate.001", EvidenceKind.POLICY_DECISION
            ),
            reason_codes=("TARGET_CHANGED",),
        ),
        authorization=AuthorizationEvaluation(
            outcome=AuthorizationOutcome.REJECTED,
            proposed=_evidence(
                "evidence.authorization.proposal.001", EvidenceKind.AUTHORIZATION
            ),
            reason_codes=("SITE_BOUNDARY_VIOLATION",),
        ),
        job=JobEvaluation(
            outcome=JobOutcome.INCOMPLETE,
            job_id="job.001",
            terminal_event=_evidence(
                "evidence.job.terminal.001", EvidenceKind.JOB_OUTCOME
            ),
            reason_codes=("AUTONOMOUSLY_INCOMPLETE",),
        ),
        artifacts=artifacts,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    record = build_example_record()
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_bytes(record.canonical_bytes + b"\n")
    print(record.digest)


if __name__ == "__main__":
    main()
