"""Physically separate M9 policy, training, and evaluator truth bindings."""

from hashlib import sha256
from math import sqrt
from pathlib import Path

from robot_cleaner.evaluation.features.job_records.truth import (
    EvaluatorTruth,
    PolicyObservationJoinKey,
    PolicyObservationRecord,
    TrainingTruth,
)
from robot_cleaner.evaluation.infrastructure.corpus.robot_sensor_rig import (
    CameraRole,
    RobotMountedCameraCapture,
    RobotMountedSensorCaptureManifest,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    PolicyObservation,
)
from robot_cleaner.simulation.scene.infrastructure.registration_source import (
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    UsdSidecar,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    SceneFactoryRequest,
    canonical_data_model_digest,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


def policy_observation_join_key(
    runtime_snapshot: PolicyObservation,
) -> PolicyObservationJoinKey:
    """Derive the sole authorized cross-store identity from a policy frame."""
    return PolicyObservationJoinKey(
        scene_configuration_digest=(
            runtime_snapshot.identity.scene_configuration_digest
        ),
        scene_id=runtime_snapshot.identity.scene_id,
        sensor_id=runtime_snapshot.calibration.sensor_id,
        sensor_frame_id=runtime_snapshot.calibration.sensor_frame_id,
        sequence_id=runtime_snapshot.identity.sequence_id,
        simulation_time_s=runtime_snapshot.identity.simulation_time_s,
    )


def policy_observation_record(
    runtime_snapshot: PolicyObservation,
    *,
    policy_observation_record_reference: str,
    localization_reference: str,
) -> PolicyObservationRecord:
    """Create the policy storage view without reading any evaluator source."""
    return PolicyObservationRecord(
        join_key=policy_observation_join_key(runtime_snapshot),
        policy_observation_record_reference=policy_observation_record_reference,
        localization_reference=localization_reference,
    )


def residential_evaluator_truth(
    registration_path: Path,
    join_key: PolicyObservationJoinKey,
    resolved_spawn_candidate_id: str,
) -> EvaluatorTruth:
    """Bind the private job specification to an OBS join key without exposing it to policy."""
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
    expected_configuration = SceneFactoryRequest(
        request_id="residential-truth-identity",
        simulation_seed=scene.seed,
        artifacts=artifacts,
        revisions=source.revisions,
        requested_spawn_candidate_id=resolved_spawn_candidate_id,
    ).scene_configuration_digest
    if join_key.scene_configuration_digest != expected_configuration:
        raise ValueError("TRUTH_SCENE_CONFIGURATION_MISMATCH")
    expected_scene_id = f"residential:{artifacts.neutral_manifest.sha256}"
    if join_key.scene_id != expected_scene_id:
        raise ValueError("TRUTH_SCENE_ID_MISMATCH")
    job_specification_reference = _artifact_reference_fragment(
        artifacts.neutral_manifest.artifact_reference_id,
        artifacts.neutral_manifest.sha256,
        "/job_specification",
    )
    return EvaluatorTruth(
        join_key=join_key,
        spawn_qualified=(
            resolved_spawn_candidate_id
            in source.registration.qualified_spawn_candidate_ids
        ),
        job_specification_reference=job_specification_reference,
        expected_outcome_reference=_artifact_reference_fragment(
            artifacts.neutral_manifest.artifact_reference_id,
            artifacts.neutral_manifest.sha256,
            "/job_specification/target_pane_ids",
        ),
        job_completion_counted_attempts_id=canonical_data_model_digest(
            scene.job_specification
        ),
    )


def residential_training_truth(
    registration_path: Path,
    capture_manifest_path: Path,
    role: CameraRole,
    join_key: PolicyObservationJoinKey,
) -> TrainingTruth:
    """Bind verified private raster/pose truth to an externally supplied frame key."""
    source = load_residential_registration_manifest(registration_path)
    artifacts = source.registration.artifacts
    scene = ResidentialSceneSpec.model_validate_json(
        Path(artifacts.neutral_manifest.location).read_text(encoding="utf-8")
    )
    try:
        manifest = RobotMountedSensorCaptureManifest.model_validate_json(
            capture_manifest_path.read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValueError) as error:
        raise ValueError("TRUTH_CAPTURE_MANIFEST_INVALID") from error
    candidate = next(
        (
            item
            for item in scene.access_plan.spawn_candidates
            if item.candidate_id == manifest.spawn_candidate_id
        ),
        None,
    )
    if candidate is None:
        raise ValueError("TRUTH_CAPTURE_SPAWN_UNKNOWN")
    expected_configuration = SceneFactoryRequest(
        request_id="residential-training-truth-identity",
        simulation_seed=scene.seed,
        artifacts=artifacts,
        revisions=source.revisions,
        requested_spawn_candidate_id=candidate.candidate_id,
    ).scene_configuration_digest
    expected_scene_id = f"residential:{artifacts.neutral_manifest.sha256}"
    sidecar = UsdSidecar.model_validate_json(
        Path(artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    expected_identity = {
        "scene_configuration_digest": expected_configuration,
        "openusd_stage_inventory_digest": artifacts.canonical_openusd_stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "sensor_rig_revision": source.revisions.sensor_rig_revision,
        "robot_revision": source.revisions.robot_revision,
        "scene_id": expected_scene_id,
    }
    for field, expected in expected_identity.items():
        if getattr(manifest, field) != expected:
            raise ValueError(f"TRUTH_CAPTURE_{field.upper()}_MISMATCH")
    capture = _capture_for_role(manifest, role)
    calibration = capture.calibration
    if calibration.job_site_frame_id != scene.frame_id:
        raise ValueError("TRUTH_CAPTURE_JOB_SITE_FRAME_MISMATCH")
    expected_join = PolicyObservationJoinKey(
        scene_configuration_digest=expected_configuration,
        scene_id=expected_scene_id,
        sensor_id=calibration.sensor_id,
        sensor_frame_id=calibration.sensor_frame_id,
        sequence_id=manifest.sequence_id,
        simulation_time_s=manifest.simulation_time_s,
    )
    if join_key != expected_join:
        raise ValueError("TRUTH_CAPTURE_JOIN_KEY_MISMATCH")
    _verify_semantic_artifact_reference(
        capture_manifest_path.parent,
        capture,
    )
    translation, quaternion = _compose_job_site_from_sensor(
        (
            candidate.initial_pose.position_job_site_m.x_m,
            candidate.initial_pose.position_job_site_m.y_m,
            candidate.initial_pose.position_job_site_m.z_m,
        ),
        _xyzw_to_wxyz(candidate.initial_pose.quaternion_xyzw),
        calibration.robot_from_sensor_translation_m,
        calibration.robot_from_sensor_quaternion_wxyz,
    )
    return TrainingTruth(
        join_key=join_key,
        exact_job_site_from_sensor_translation_m=translation,
        exact_job_site_from_sensor_quaternion_wxyz=quaternion,
        semantic_labels_reference=(
            f"artifact-reference:m9-training-semantic:sha256:{capture.semantic.digest}"
        ),
    )


def _capture_for_role(
    manifest: RobotMountedSensorCaptureManifest,
    role: CameraRole,
) -> RobotMountedCameraCapture:
    return next(capture for capture in manifest.captures if capture.role is role)


def _verify_semantic_artifact_reference(
    root: Path,
    capture: RobotMountedCameraCapture,
) -> None:
    pass_output = capture.semantic
    expected_relative = f"{capture.role.value}/training-truth/semantic.npy"
    if pass_output.relative_path != expected_relative:
        raise ValueError("TRUTH_SEMANTIC_ARTIFACT_REFERENCE_PATH_INVALID")
    if pass_output.media_type != "application/x-npy":
        raise ValueError("TRUTH_SEMANTIC_ARTIFACT_REFERENCE_MEDIA_TYPE_INVALID")
    path = (root.resolve() / pass_output.relative_path).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError as error:
        raise ValueError("TRUTH_SEMANTIC_ARTIFACT_REFERENCE_PATH_INVALID") from error
    try:
        digest = sha256(path.read_bytes()).hexdigest()
    except OSError as error:
        raise ValueError("TRUTH_SEMANTIC_ARTIFACT_REFERENCE_UNAVAILABLE") from error
    if digest != pass_output.digest:
        raise ValueError("TRUTH_SEMANTIC_ARTIFACT_REFERENCE_DIGEST_MISMATCH")


def _compose_job_site_from_sensor(
    job_site_from_robot_translation: tuple[float, float, float],
    job_site_from_robot_quaternion: tuple[float, float, float, float],
    robot_from_sensor_translation: tuple[float, float, float],
    robot_from_sensor_quaternion: tuple[float, float, float, float],
) -> tuple[tuple[float, float, float], tuple[float, float, float, float]]:
    rotated = _rotate_vector(
        job_site_from_robot_quaternion,
        robot_from_sensor_translation,
    )
    composed_translation = tuple(
        job_site_from_robot_translation[index] + rotated[index] for index in range(3)
    )
    translation_x, translation_y, translation_z = composed_translation
    return (
        (translation_x, translation_y, translation_z),
        _unit_quaternion(
            _quaternion_product(
                job_site_from_robot_quaternion,
                robot_from_sensor_quaternion,
            )
        ),
    )


def _rotate_vector(
    quaternion: tuple[float, float, float, float],
    vector: tuple[float, float, float],
) -> tuple[float, float, float]:
    rotated = _quaternion_product(
        _quaternion_product(quaternion, (0.0, *vector)),
        (quaternion[0], -quaternion[1], -quaternion[2], -quaternion[3]),
    )
    return (rotated[1], rotated[2], rotated[3])


def _quaternion_product(
    left: tuple[float, float, float, float],
    right: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    lw, lx, ly, lz = left
    rw, rx, ry, rz = right
    return (
        lw * rw - lx * rx - ly * ry - lz * rz,
        lw * rx + lx * rw + ly * rz - lz * ry,
        lw * ry - lx * rz + ly * rw + lz * rx,
        lw * rz + lx * ry - ly * rx + lz * rw,
    )


def _unit_quaternion(
    quaternion: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    norm = sqrt(sum(component * component for component in quaternion))
    if norm == 0.0:
        raise ValueError("TRUTH_SENSOR_QUATERNION_ZERO")
    w, x, y, z = (component / norm for component in quaternion)
    return (w, x, y, z)


def _xyzw_to_wxyz(
    quaternion: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    x, y, z, w = quaternion
    return (w, x, y, z)


def _artifact_reference_fragment(
    artifact_reference_id: str, digest: str, pointer: str
) -> str:
    return f"artifact-reference:{artifact_reference_id}:sha256:{digest}#{pointer}"
