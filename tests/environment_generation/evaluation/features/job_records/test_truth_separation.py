"""TRUTH-1 storage and authorized-join isolation tests."""

import pytest
from pydantic import ValidationError

from robot_cleaner.evaluation.features.job_records.truth import (
    AuthorizedTrainingPair,
    PolicyObservationJoinKey,
    PolicyObservationRecord,
    TrainingTruth,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)


def _key(sequence_id: int = 2) -> PolicyObservationJoinKey:
    return PolicyObservationJoinKey(
        scene_configuration_digest="a" * 64,
        scene_id="m8.fixture.p2",
        sensor_id="camera.front",
        sensor_frame_id="robot.camera.front",
        sequence_id=sequence_id,
        simulation_time_s=0.2,
    )


def test_policy_view_rejects_simulator_and_evaluator_truth_injection() -> None:
    document: dict[str, object] = {
        "join_key": _key().model_dump(),
        "policy_observation_record_reference": "fixture://observation/2",
        "localization_reference": "fixture://localization/2",
        "spawn_qualified": True,
        "exact_job_site_from_sensor_translation_m": [0.0, 0.0, 0.0],
        "job_completion_counted_attempts_id": "forbidden",
        "pane_soiling_labels": [],
    }
    with pytest.raises(ValidationError):
        PolicyObservationRecord.model_validate(document)


def test_training_join_requires_scene_frame_time_and_sequence_identity() -> None:
    policy = PolicyObservationRecord(
        join_key=_key(),
        policy_observation_record_reference="fixture://observation/2",
        localization_reference="fixture://localization/2",
    )
    truth = TrainingTruth(
        join_key=_key(),
        exact_job_site_from_sensor_translation_m=(0.0, 0.0, 0.0),
        exact_job_site_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        semantic_labels_reference="fixture://labels/2",
    )
    assert AuthorizedTrainingPair(policy=policy, truth=truth).policy == policy
    with pytest.raises(ValidationError, match="join key"):
        AuthorizedTrainingPair(
            policy=policy,
            truth=truth.model_copy(update={"join_key": _key(sequence_id=3)}),
        )


def test_training_truth_retains_soiling_labels_outside_policy_serialization() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    policy = PolicyObservationRecord(
        join_key=_key(),
        policy_observation_record_reference="fixture://observation/2",
        localization_reference="fixture://localization/2",
    )
    truth = TrainingTruth(
        join_key=_key(),
        exact_job_site_from_sensor_translation_m=(0.0, 0.0, 0.0),
        exact_job_site_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        semantic_labels_reference="fixture://labels/2",
        pane_soiling_labels=scene.pane_soiling,
    )

    assert truth.pane_soiling_labels == scene.pane_soiling
    assert "pane_soiling_labels" not in policy.model_dump(mode="json")
    assert {item.soiling_class.value for item in truth.pane_soiling_labels} == {
        "LIGHT_FILM",
        "MODERATE_FILM",
        "HEAVY_FILM",
        "ADHERED_SPOT",
    }
