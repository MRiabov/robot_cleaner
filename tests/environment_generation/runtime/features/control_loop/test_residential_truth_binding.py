"""TRUTH-1 policy/evaluator separation against a registered residential source."""

from hashlib import sha256
from pathlib import Path

import pytest

from robot_cleaner.evaluation.features.job_records.truth import PolicyObservationJoinKey
from robot_cleaner.evaluation.infrastructure.corpus.render_corpus import (
    CaptureChannelFile,
)
from robot_cleaner.evaluation.infrastructure.corpus.robot_sensor_rig import (
    CameraRole,
    RobotMountedCameraCapture,
    RobotMountedSensorCaptureManifest,
)
from robot_cleaner.policy.features.navigation.models import LocalizationEstimate
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
    ChannelState,
    MeasuredRobotSample,
    PolicyObservation,
    PolicyObservationChannel,
    PolicyObservationIdentity,
)
from robot_cleaner.shared.geometry.primitives.primitives import Point2D
from robot_cleaner.simulation.infrastructure.bindings.truth_binding import (
    policy_observation_join_key,
    policy_observation_record,
    residential_evaluator_truth,
    residential_training_truth,
)
from robot_cleaner.simulation.infrastructure.openusd.residential_source import (
    write_development_residential_source,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.registration_source import (
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    UsdSidecar,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    SceneFactoryRequest,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


def _source(tmp_path: Path) -> tuple[Path, PolicyObservation, str]:
    scene = ResidentialSceneGenerator().generate(2, "dublin-raised-basement-terrace")
    registration_path = write_development_residential_source(
        scene,
        tmp_path,
        renderer_revision="m8-o6-runtime-review-v2",
        terrain_revision="m8-o1-terrain-v10",
        backend_revision="mujoco-3.17.0-cpu",
        sensor_rig_revision="m9-sensor-rig-development-v1",
    )
    source = load_residential_registration_manifest(registration_path)
    spawn_id = source.registration.default_spawn_candidate_id
    configuration_digest = SceneFactoryRequest(
        request_id="test-observation",
        simulation_seed=scene.seed,
        artifacts=source.registration.artifacts,
        revisions=source.revisions,
        requested_spawn_candidate_id=spawn_id,
    ).scene_configuration_digest
    missing = PolicyObservationChannel(channel_state=ChannelState.MISSING)
    runtime_snapshot = PolicyObservation(
        identity=PolicyObservationIdentity(
            scene_configuration_digest=configuration_digest,
            openusd_stage_inventory_digest=(
                source.registration.artifacts.canonical_openusd_stage_inventory_digest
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
            job_site_frame_id=scene.frame_id,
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
        measured_robot_run_state=MeasuredRobotSample(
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
    return registration_path, runtime_snapshot, spawn_id


def _capture_manifest(
    tmp_path: Path,
    registration_path: Path,
) -> tuple[Path, CameraRole]:
    source = load_residential_registration_manifest(registration_path)
    artifacts = source.registration.artifacts
    scene = ResidentialSceneSpec.model_validate_json(
        Path(artifacts.neutral_manifest.location).read_text(encoding="utf-8")
    )
    spawn_id = source.registration.default_spawn_candidate_id
    configuration_digest = SceneFactoryRequest(
        request_id="test-training-capture",
        simulation_seed=scene.seed,
        artifacts=artifacts,
        revisions=source.revisions,
        requested_spawn_candidate_id=spawn_id,
    ).scene_configuration_digest
    sidecar = UsdSidecar.model_validate_json(
        Path(artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    capture_root = tmp_path / "capture"
    captures: list[RobotMountedCameraCapture] = []
    for role in CameraRole:
        semantic_path = capture_root / role.value / "training-truth" / "semantic.npy"
        semantic_path.parent.mkdir(parents=True, exist_ok=True)
        semantic_path.write_bytes(f"semantic:{role.value}".encode())
        semantic = CaptureChannelFile(
            relative_path=semantic_path.relative_to(capture_root).as_posix(),
            digest=sha256(semantic_path.read_bytes()).hexdigest(),
            media_type="application/x-npy",
            dtype="int16",
            shape=(2, 3),
        )
        calibration = CameraCalibration(
            sensor_id=role.value,
            sensor_frame_id=f"robot.camera.{role.value}",
            robot_frame_id="robot.base",
            job_site_frame_id=scene.frame_id,
            width_px=3,
            height_px=2,
            focal_length_px=(2.0, 2.0),
            principal_point_px=(1.0, 0.5),
            robot_from_sensor_translation_m=(1.0, 0.0, 0.0),
            robot_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        )
        captures.append(
            RobotMountedCameraCapture(
                role=role,
                calibration=calibration,
                rgb=semantic.model_copy(
                    update={
                        "relative_path": f"{role.value}/policy/rgb.png",
                        "media_type": "image/png",
                    }
                ),
                depth=semantic.model_copy(
                    update={"relative_path": f"{role.value}/policy/depth.npy"}
                ),
                semantic=semantic,
                normal=semantic.model_copy(
                    update={
                        "relative_path": (f"{role.value}/training-truth/normal.npy")
                    }
                ),
                semantic_index={0: "job_site.facade"},
                visible_semantic_labels=("job_site.facade",),
                render_elapsed_s=0.01,
            )
        )
    manifest = RobotMountedSensorCaptureManifest(
        capture_mode="FAST_VISUAL_ONLY_SENSOR_CAPTURE",
        claim_limits="training fixture; no policy observation",
        sensor_rig_revision=source.revisions.sensor_rig_revision,
        robot_revision=source.revisions.robot_revision,
        scene_configuration_digest=configuration_digest,
        openusd_stage_inventory_digest=artifacts.canonical_openusd_stage_inventory_digest,
        sidecar_inventory_digest=sidecar.inventory_digest,
        runtime_mapping_digest="c" * 64,
        scene_id=f"residential:{artifacts.neutral_manifest.sha256}",
        spawn_candidate_id=spawn_id,
        sequence_id=7,
        simulation_time_s=0.7,
        captures=tuple(captures),
        review_artifact_reference_digests={"contact-sheet.png": "d" * 64},
        scene_kinematic_entity_count=1,
        robot_kinematic_entity_count=1,
        rigid_entity_count=0,
        build_elapsed_s=0.1,
        total_elapsed_s=0.2,
        policy_observation_emitted=False,
        measured_robot_run_state="NOT_EVALUATED",
        review_status="TEST_FIXTURE",
    )
    manifest_path = capture_root / "sensor-capture-manifest.json"
    manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    return manifest_path, CameraRole.FRONT_DRIVE


def test_policy_record_and_evaluator_truth_share_only_the_join_key(
    tmp_path: Path,
) -> None:
    registration_path, runtime_snapshot, spawn_id = _source(tmp_path)
    policy = policy_observation_record(
        runtime_snapshot,
        policy_observation_record_reference="artifact:policy-observation:sha256:payload",
        localization_reference="artifact:localization:sha256:estimate",
    )
    evaluator = residential_evaluator_truth(
        registration_path,
        policy.join_key,
        spawn_id,
    )

    assert (
        policy.join_key
        == evaluator.join_key
        == policy_observation_join_key(runtime_snapshot)
    )
    assert evaluator.spawn_qualified
    assert evaluator.job_specification_reference.endswith("#/job_specification")
    assert evaluator.expected_outcome_reference.endswith(
        "#/job_specification/target_pane_ids"
    )
    assert len(evaluator.job_completion_counted_attempts_id) == 64
    policy_payload = policy.model_dump(mode="json")
    evaluator_payload = evaluator.model_dump(mode="json")
    assert "job_specification" not in str(policy_payload)
    assert "spawn_qualified" not in policy_payload
    assert "policy_observation_record_reference" not in evaluator_payload
    assert "localization_reference" not in evaluator_payload


def test_evaluator_truth_rejects_cross_environment_or_unknown_spawn(
    tmp_path: Path,
) -> None:
    registration_path, runtime_snapshot, spawn_id = _source(tmp_path)
    key = policy_observation_join_key(runtime_snapshot)

    with pytest.raises(ValueError, match="TRUTH_SCENE_CONFIGURATION_MISMATCH"):
        residential_evaluator_truth(
            registration_path,
            key.model_copy(update={"scene_configuration_digest": "f" * 64}),
            spawn_id,
        )
    with pytest.raises(ValueError, match="RESOLVED_SPAWN_UNKNOWN"):
        residential_evaluator_truth(
            registration_path,
            key,
            "spawn.fabricated",
        )


def test_training_truth_binds_verified_sensor_pose_and_opaque_semantic_digest(
    tmp_path: Path,
) -> None:
    registration_path, _, _ = _source(tmp_path)
    manifest_path, role = _capture_manifest(tmp_path, registration_path)
    manifest = RobotMountedSensorCaptureManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    capture = next(item for item in manifest.captures if item.role is role)
    join_key = PolicyObservationJoinKey(
        scene_configuration_digest=manifest.scene_configuration_digest,
        scene_id=manifest.scene_id,
        sensor_id=capture.calibration.sensor_id,
        sensor_frame_id=capture.calibration.sensor_frame_id,
        sequence_id=manifest.sequence_id,
        simulation_time_s=manifest.simulation_time_s,
    )

    truth = residential_training_truth(
        registration_path,
        manifest_path,
        role,
        join_key,
    )

    source = load_residential_registration_manifest(registration_path)
    scene = ResidentialSceneSpec.model_validate_json(
        Path(source.registration.artifacts.neutral_manifest.location).read_text(
            encoding="utf-8"
        )
    )
    candidate = next(
        item
        for item in scene.access_plan.spawn_candidates
        if item.candidate_id == manifest.spawn_candidate_id
    )
    x, y, z, w = candidate.initial_pose.quaternion_xyzw
    expected_rotated_x = (
        1.0 - 2.0 * (y * y + z * z),
        2.0 * (x * y + w * z),
        2.0 * (x * z - w * y),
    )
    position = candidate.initial_pose.position_job_site_m
    assert truth.exact_job_site_from_sensor_translation_m == pytest.approx(
        (
            position.x_m + expected_rotated_x[0],
            position.y_m + expected_rotated_x[1],
            position.z_m + expected_rotated_x[2],
        )
    )
    assert truth.exact_job_site_from_sensor_quaternion_wxyz == pytest.approx(
        (w, x, y, z)
    )
    assert truth.semantic_labels_reference == (
        f"artifact-reference:m9-training-semantic:sha256:{capture.semantic.digest}"
    )
    assert str(manifest_path.parent) not in truth.semantic_labels_reference


def test_training_truth_rejects_identity_or_semantic_byte_mismatch(
    tmp_path: Path,
) -> None:
    registration_path, _, _ = _source(tmp_path)
    manifest_path, role = _capture_manifest(tmp_path, registration_path)
    manifest = RobotMountedSensorCaptureManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    capture = next(item for item in manifest.captures if item.role is role)
    join_key = PolicyObservationJoinKey(
        scene_configuration_digest=manifest.scene_configuration_digest,
        scene_id=manifest.scene_id,
        sensor_id=capture.calibration.sensor_id,
        sensor_frame_id=capture.calibration.sensor_frame_id,
        sequence_id=manifest.sequence_id,
        simulation_time_s=manifest.simulation_time_s,
    )

    with pytest.raises(ValueError, match="TRUTH_CAPTURE_JOIN_KEY_MISMATCH"):
        residential_training_truth(
            registration_path,
            manifest_path,
            role,
            join_key.model_copy(update={"sequence_id": join_key.sequence_id + 1}),
        )

    semantic_path = manifest_path.parent / capture.semantic.relative_path
    semantic_path.write_bytes(b"tampered")
    with pytest.raises(
        ValueError, match="TRUTH_SEMANTIC_ARTIFACT_REFERENCE_DIGEST_MISMATCH"
    ):
        residential_training_truth(
            registration_path,
            manifest_path,
            role,
            join_key,
        )
