"""Physically separate M9 policy and residential evaluator truth bindings."""

from pathlib import Path

from robot_cleaner.domain.policy_observation import PolicyObservation
from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.domain.truth import (
    EvaluatorTruthRecord,
    ObservationJoinKey,
    PolicyObservationRecord,
)
from robot_cleaner.simulation.factory import (
    EnvironmentFactoryRequest,
    canonical_model_digest,
)
from robot_cleaner.simulation.residential_source import (
    load_residential_registration_manifest,
)


def observation_join_key(observation: PolicyObservation) -> ObservationJoinKey:
    """Derive the sole authorized cross-store identity from a policy frame."""
    return ObservationJoinKey(
        environment_configuration_digest=(
            observation.identity.environment_configuration_digest
        ),
        scene_id=observation.identity.scene_id,
        sensor_id=observation.calibration.sensor_id,
        sensor_frame_id=observation.calibration.sensor_frame_id,
        sequence_id=observation.identity.sequence_id,
        simulation_time_s=observation.identity.simulation_time_s,
    )


def policy_observation_record(
    observation: PolicyObservation,
    *,
    policy_payload_reference: str,
    localization_reference: str,
) -> PolicyObservationRecord:
    """Create the policy storage view without reading any evaluator source."""
    return PolicyObservationRecord(
        join_key=observation_join_key(observation),
        policy_payload_reference=policy_payload_reference,
        localization_reference=localization_reference,
    )


def residential_evaluator_truth_record(
    registration_path: Path,
    join_key: ObservationJoinKey,
    resolved_spawn_candidate_id: str,
) -> EvaluatorTruthRecord:
    """Bind private task truth to an OBS join key without exposing it to policy."""
    source = load_residential_registration_manifest(registration_path)
    artifacts = source.registration.artifacts
    scene = ResidentialSceneSpec.model_validate_json(
        Path(artifacts.neutral_manifest.location).read_text(encoding="utf-8")
    )
    candidates = {
        candidate.candidate_id for candidate in scene.access_plan.spawn_candidates
    }
    if resolved_spawn_candidate_id not in candidates:
        raise ValueError("TRUTH_RESOLVED_SPAWN_UNKNOWN")
    expected_configuration = EnvironmentFactoryRequest(
        request_id="residential-truth-identity",
        simulation_seed=scene.seed,
        artifacts=artifacts,
        revisions=source.revisions,
        requested_spawn_candidate_id=resolved_spawn_candidate_id,
    ).environment_configuration_digest
    if join_key.environment_configuration_digest != expected_configuration:
        raise ValueError("TRUTH_ENVIRONMENT_CONFIGURATION_MISMATCH")
    expected_scene_id = f"residential:{artifacts.neutral_manifest.sha256}"
    if join_key.scene_id != expected_scene_id:
        raise ValueError("TRUTH_SCENE_ID_MISMATCH")
    task_truth_reference = _artifact_fragment(
        artifacts.neutral_manifest.artifact_id,
        artifacts.neutral_manifest.sha256,
        "/task_truth",
    )
    return EvaluatorTruthRecord(
        join_key=join_key,
        spawn_qualified=(
            resolved_spawn_candidate_id
            in source.registration.qualified_spawn_candidate_ids
        ),
        task_truth_reference=task_truth_reference,
        expected_outcome_reference=_artifact_fragment(
            artifacts.neutral_manifest.artifact_id,
            artifacts.neutral_manifest.sha256,
            "/task_truth/target_pane_ids",
        ),
        completion_denominator_id=canonical_model_digest(scene.task_truth),
    )


def _artifact_fragment(artifact_id: str, digest: str, pointer: str) -> str:
    return f"artifact:{artifact_id}:sha256:{digest}#{pointer}"
