"""TRUTH-1 storage and authorized-join isolation tests."""

import pytest
from pydantic import ValidationError

from robot_cleaner.domain.truth import (
    AuthorizedTrainingPair,
    ObservationJoinKey,
    PolicyObservationRecord,
    TrainingTruthRecord,
)


def _key(sequence_id: int = 2) -> ObservationJoinKey:
    return ObservationJoinKey(
        environment_configuration_digest="a" * 64,
        scene_id="m8.fixture.p2",
        sensor_id="camera.front",
        sensor_frame_id="robot.camera.front",
        sequence_id=sequence_id,
        simulation_time_s=0.2,
    )


def test_policy_view_rejects_simulator_and_evaluator_truth_injection() -> None:
    payload = {
        "join_key": _key().model_dump(),
        "policy_payload_reference": "fixture://observation/2",
        "localization_reference": "fixture://localization/2",
        "spawn_qualified": True,
        "exact_sensor_from_site_translation_m": [0.0, 0.0, 0.0],
        "completion_denominator_id": "forbidden",
    }
    with pytest.raises(ValidationError):
        PolicyObservationRecord.model_validate(payload)


def test_training_join_requires_scene_frame_time_and_sequence_identity() -> None:
    policy = PolicyObservationRecord(
        join_key=_key(),
        policy_payload_reference="fixture://observation/2",
        localization_reference="fixture://localization/2",
    )
    truth = TrainingTruthRecord(
        join_key=_key(),
        exact_sensor_from_site_translation_m=(0.0, 0.0, 0.0),
        exact_sensor_from_site_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        semantic_labels_reference="fixture://labels/2",
    )
    assert AuthorizedTrainingPair(policy=policy, truth=truth).policy == policy
    with pytest.raises(ValidationError, match="join key"):
        AuthorizedTrainingPair(
            policy=policy,
            truth=truth.model_copy(update={"join_key": _key(sequence_id=3)}),
        )
