"""Generate the repeatable M10 EVID-1 example experiment record."""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

from robot_cleaner.evaluation.features.job_records.records import (
    ArtifactReferenceIdentity,
    AuthorizationEvaluation,
    AuthorizationOutcome,
    CapabilityAssessment,
    CapabilityOutcome,
    EntryReference,
    EntryType,
    ExperimentContext,
    ExperimentResultRecord,
    InvocationResult,
    InvocationStatus,
    JobEvaluation,
    JobOutcome,
    MetricMeasurement,
    ModelProviderIdentity,
    PolicyDecisionEffect,
    PolicyEffectOutcome,
    PredictionOriginRequirement,
    SceneArtifactsType,
)


def _digest(label: str) -> str:
    return sha256(label.encode("utf-8")).hexdigest()


def _capture_file_entry(
    artifact_reference_id: str, type: SceneArtifactsType
) -> ArtifactReferenceIdentity:
    return ArtifactReferenceIdentity(
        artifact_reference_id=artifact_reference_id,
        artifact_reference_type=type,
        revision="m10-evid1-example-v1",
        sha256=_digest(artifact_reference_id),
        storage_reference=f"artifact-reference://m10-evid1/{artifact_reference_id}",
    )


def _entry(entry_id: str, type: EntryType) -> EntryReference:
    return EntryReference(
        entry_id=entry_id,
        entry_type=type,
        reference_digest=_digest(entry_id),
        storage_reference=f"episode-trace://m10-evid1/{entry_id}",
    )


def build_example_experiment_record() -> ExperimentResultRecord:
    """Build a failed model-provider selection example with a safe rejection."""
    model_provider_input = _capture_file_entry(
        "file-entry.model-provider-input.001", SceneArtifactsType.MODEL_PROVIDER_INPUT
    )
    model_provider_output = _capture_file_entry(
        "file-entry.model-provider-output.001", SceneArtifactsType.MODEL_PROVIDER_OUTPUT
    )
    artifacts = tuple(
        sorted(
            (
                _capture_file_entry(
                    "file-entry.policy-decision.001", SceneArtifactsType.POLICY_DECISION
                ),
                _capture_file_entry(
                    "file-entry.policy-proposal.001", SceneArtifactsType.POLICY_PROPOSAL
                ),
                _capture_file_entry(
                    "file-entry.job-event.001", SceneArtifactsType.JOB_EVENT
                ),
                model_provider_output,
            ),
            key=lambda input_file: input_file.artifact_reference_id,
        )
    )
    return ExperimentResultRecord(
        result_id="m10.evid1.example.model-provider-rejection",
        experiment_id="m10.evid1.example",
        origin=ExperimentContext(
            software_revision="example-software-revision",
            scenario_revision="example-scenario-revision",
            parameter_revision="example-parameter-revision",
            policy_revision="example-policy-revision",
            data_revision="example-data-revision",
            random_seed=1010,
            input_artifacts=(model_provider_input,),
        ),
        invocation=InvocationResult(
            request_id="request.001",
            request_digest=_digest("request.001"),
            invocation_id="invocation.001",
            invocation_digest=_digest("invocation.001"),
            model_provider=ModelProviderIdentity(
                prediction_origin_id="example-model-provider-worker",
                model_provider_revision="example-model-provider-revision",
                weights_digest=_digest("example-model-provider-weights"),
                license_id="example-license-for-fixture-only",
                prompt_revision="example-prompt-revision",
                inference_configuration_digest=_digest(
                    "example-inference-configuration"
                ),
            ),
            status=InvocationStatus.COMPLETED,
            output_artifact_reference=model_provider_output,
            measured_latency_ms=125.0,
        ),
        capability=CapabilityAssessment(
            responsibility_id="coarse_target_selection",
            required_origin=PredictionOriginRequirement.MODEL_PROVIDER,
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
            entry_references=(_entry("entry.capability.001", EntryType.CAPABILITY),),
        ),
        policy_effect=PolicyDecisionEffect(
            outcome=PolicyEffectOutcome.CHANGED,
            decision_type="coarse_target_selection",
            baseline_decision=_entry(
                "entry.policy.baseline.001", EntryType.POLICY_DECISION
            ),
            candidate_decision=_entry(
                "entry.policy.candidate.001", EntryType.POLICY_DECISION
            ),
            reason_codes=("TARGET_CHANGED",),
        ),
        authorization=AuthorizationEvaluation(
            outcome=AuthorizationOutcome.REJECTED,
            proposed=_entry(
                "entry.authorization.policy-proposal.001", EntryType.AUTHORIZATION
            ),
            reason_codes=("JOB_SITE_EDGE_VIOLATION",),
        ),
        job=JobEvaluation(
            outcome=JobOutcome.INCOMPLETE,
            job_id="job.001",
            terminal_event=_entry("entry.job.terminal.001", EntryType.JOB_OUTCOME),
            reason_codes=("AUTONOMOUSLY_INCOMPLETE",),
        ),
        artifacts=artifacts,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    entry = build_example_experiment_record()
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_bytes(entry.canonical_bytes + b"\n")
    print(entry.digest)


if __name__ == "__main__":
    main()
