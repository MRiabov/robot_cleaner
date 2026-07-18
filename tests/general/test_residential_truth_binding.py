"""TRUTH-1 policy/evaluator separation against a registered residential source."""

from pathlib import Path

import pytest

from robot_cleaner.domain.navigation import LocalizationEstimate, Point2D
from robot_cleaner.domain.policy_observation import (
    CameraCalibration,
    ChannelState,
    MeasuredRobotState,
    ObservationChannel,
    ObservationIdentity,
    PolicyObservation,
)
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.factory import EnvironmentFactoryRequest
from robot_cleaner.simulation.openusd.residential_source import (
    write_development_residential_source,
)
from robot_cleaner.simulation.residential_source import (
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.truth_binding import (
    observation_join_key,
    policy_observation_record,
    residential_evaluator_truth_record,
)


def _source(tmp_path: Path) -> tuple[Path, PolicyObservation, str]:
    scene = ResidentialSceneGenerator().generate(2, "dublin-raised-basement-terrace")
    registration_path = write_development_residential_source(
        scene,
        tmp_path,
        renderer_revision="m8-o6-runtime-review-v2",
        terrain_revision="m8-o1-genesis-terrain-v10",
        backend_revision="genesis-1.2.2-cpu",
        sensor_rig_revision="m9-sensor-rig-development-v1",
    )
    source = load_residential_registration_manifest(registration_path)
    spawn_id = source.registration.default_spawn_candidate_id
    configuration_digest = EnvironmentFactoryRequest(
        request_id="test-observation",
        simulation_seed=scene.seed,
        artifacts=source.registration.artifacts,
        revisions=source.revisions,
        requested_spawn_candidate_id=spawn_id,
    ).environment_configuration_digest
    missing = ObservationChannel(state=ChannelState.MISSING)
    observation = PolicyObservation(
        identity=ObservationIdentity(
            environment_configuration_digest=configuration_digest,
            stage_inventory_digest=(
                source.registration.artifacts.canonical_stage_inventory_digest
            ),
            sidecar_inventory_digest="b" * 64,
            runtime_mapping_revision="m9-load1-residential-runtime-mapping-v1",
            runtime_mapping_digest="c" * 64,
            sensor_rig_revision=source.revisions.sensor_rig_revision,
            scene_id=(
                "residential:" + source.registration.artifacts.neutral_manifest.sha256
            ),
            sequence_id=4,
            simulation_time_s=0.4,
        ),
        calibration=CameraCalibration(
            sensor_id="camera.front",
            sensor_frame_id="robot.camera.front",
            robot_frame_id="robot.base",
            site_frame_id=scene.frame_id,
            width_px=640,
            height_px=480,
            focal_length_px=(500.0, 500.0),
            principal_point_px=(319.5, 239.5),
            robot_from_sensor_translation_m=(0.2, 0.0, 0.4),
            robot_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        ),
        localization=LocalizationEstimate(
            position=Point2D(x_m=1.0, y_m=2.0),
            confidence=0.75,
            observed_at_s=0.4,
        ),
        measured_robot_state=MeasuredRobotState(
            linear_velocity_mps=(0.0, 0.0, 0.0),
            angular_velocity_radps=(0.0, 0.0, 0.0),
            joint_positions={},
            contacts={},
        ),
        rgb=missing,
        depth=missing,
        semantic=missing,
        normal=missing,
    )
    return registration_path, observation, spawn_id


def test_policy_record_and_evaluator_truth_share_only_the_join_key(
    tmp_path: Path,
) -> None:
    registration_path, observation, spawn_id = _source(tmp_path)
    policy = policy_observation_record(
        observation,
        policy_payload_reference="artifact:policy-observation:sha256:payload",
        localization_reference="artifact:localization:sha256:estimate",
    )
    evaluator = residential_evaluator_truth_record(
        registration_path,
        policy.join_key,
        spawn_id,
    )

    assert policy.join_key == evaluator.join_key == observation_join_key(observation)
    assert evaluator.spawn_qualified
    assert evaluator.task_truth_reference.endswith("#/task_truth")
    assert evaluator.expected_outcome_reference.endswith("#/task_truth/target_pane_ids")
    assert len(evaluator.completion_denominator_id) == 64
    policy_payload = policy.model_dump(mode="json")
    evaluator_payload = evaluator.model_dump(mode="json")
    assert "task_truth" not in str(policy_payload)
    assert "spawn_qualified" not in policy_payload
    assert "policy_payload_reference" not in evaluator_payload
    assert "localization_reference" not in evaluator_payload


def test_evaluator_truth_rejects_cross_environment_or_unknown_spawn(
    tmp_path: Path,
) -> None:
    registration_path, observation, spawn_id = _source(tmp_path)
    key = observation_join_key(observation)

    with pytest.raises(ValueError, match="ENVIRONMENT_CONFIGURATION_MISMATCH"):
        residential_evaluator_truth_record(
            registration_path,
            key.model_copy(update={"environment_configuration_digest": "f" * 64}),
            spawn_id,
        )
    with pytest.raises(ValueError, match="RESOLVED_SPAWN_UNKNOWN"):
        residential_evaluator_truth_record(
            registration_path,
            key,
            "spawn.fabricated",
        )
