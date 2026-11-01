"""Robot-mounted M9 sensor capture from one exact admitted residential scene."""

from __future__ import annotations

from math import radians, tan
from pathlib import Path
from time import perf_counter
from typing import Protocol, cast

import numpy as np

from robot_cleaner.evaluation.infrastructure.corpus.robot_sensor_rig import (
    CameraRole,
    RobotMountedCameraSpec,
    RobotMountedSensorCaptureManifest,
    RobotMountedSensorRig,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
)
from robot_cleaner.simulation.genesis.environment.residential_preview import (
    _add_robot,
    _default_candidate,
    _material_colour,
    _require_kinematic,
)
from robot_cleaner.simulation.genesis.environment.sensor_artifacts import (
    capture_all_camera_channels,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    get_genesis_module,
    release_genesis_review_runtime,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.scene.infrastructure.registration_source import (
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    UsdSidecar,
    canonical_json_sha256,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    SceneFactoryRequest,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.terrain_membership import (
    terrain_region_ids,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

M9_SENSOR_RIG_REVISION = "m9-sensor-rig-development-v1"
M9_ROBOT_REVISION = "m3-r1-articulated-robot-v1"
_ROBOT_FRAME_ID = "robot.chassis"
_JOB_SITE_FRAME_ID = "job-site"
_CAMERA_FROM_LINK_QUATERNION_WXYZ = (0.5, 0.5, -0.5, -0.5)

M9_ROBOT_MOUNTED_SENSOR_RIG = RobotMountedSensorRig(
    revision=M9_SENSOR_RIG_REVISION,
    robot_revision=M9_ROBOT_REVISION,
    robot_frame_id=_ROBOT_FRAME_ID,
    job_site_frame_id=_JOB_SITE_FRAME_ID,
    cameras=(
        RobotMountedCameraSpec(
            role=CameraRole.FRONT_DRIVE,
            sensor_id=CameraRole.FRONT_DRIVE.value,
            sensor_frame_id="camera.front_drive.optical",
            link_name="front_chassis_camera",
            link_from_sensor_translation_m=(0.045, 0.0, 0.0),
            resolution_px=(640, 480),
            vertical_fov_deg=75.0,
            near_plane_m=0.05,
            far_plane_m=80.0,
        ),
        RobotMountedCameraSpec(
            role=CameraRole.REAR_DRIVE,
            sensor_id=CameraRole.REAR_DRIVE.value,
            sensor_frame_id="camera.rear_drive.optical",
            link_name="rear_chassis_camera",
            link_from_sensor_translation_m=(0.045, 0.0, 0.0),
            resolution_px=(640, 480),
            vertical_fov_deg=75.0,
            near_plane_m=0.05,
            far_plane_m=80.0,
        ),
        RobotMountedCameraSpec(
            role=CameraRole.ELEVATED_CONTEXT,
            sensor_id=CameraRole.ELEVATED_CONTEXT.value,
            sensor_frame_id="camera.elevated_context.optical",
            link_name="elevated_camera",
            link_from_sensor_translation_m=(0.045, 0.0, 0.0),
            resolution_px=(640, 480),
            vertical_fov_deg=62.0,
            near_plane_m=0.05,
            far_plane_m=80.0,
        ),
        RobotMountedCameraSpec(
            role=CameraRole.CLEANING_HEAD,
            sensor_id=CameraRole.CLEANING_HEAD.value,
            sensor_frame_id="camera.cleaning_head.optical",
            link_name="cleaning_head_camera",
            link_from_sensor_translation_m=(0.045, 0.0, 0.0),
            resolution_px=(640, 480),
            vertical_fov_deg=50.0,
            near_plane_m=0.03,
            far_plane_m=20.0,
        ),
    ),
)


class _Camera(Protocol):
    _visualizer: object

    def attach(self, rigid_link: object, offset_T: object) -> None: ...

    def move_to_attach(self) -> None: ...

    def render(self, **kwargs: object) -> tuple[object, object, object, object]: ...


class _Link(Protocol):
    name: str

    def get_pos(self) -> object: ...

    def get_quat(self) -> object: ...


class _Robot(Protocol):
    links: tuple[_Link, ...]
    idx: int


class _Scene(Protocol):
    def add_camera(self, **kwargs: object) -> _Camera: ...

    def step(self) -> None: ...

    def destroy(self) -> None: ...


def capture_registered_robot_sensor_rig(
    registration_path: Path,
    output_dir: Path,
    *,
    rig: RobotMountedSensorRig = M9_ROBOT_MOUNTED_SENSOR_RIG,
) -> Path:
    """Capture synchronized robot-mounted raster channels without physics claims."""
    started = perf_counter()
    source = load_residential_registration_manifest(registration_path)
    if source.revisions.sensor_rig_revision != rig.revision:
        raise ValueError("M9_SENSOR_CAPTURE_RIG_REVISION_MISMATCH")
    if source.revisions.robot_revision != rig.robot_revision:
        raise ValueError("M9_SENSOR_CAPTURE_ROBOT_REVISION_MISMATCH")
    artifacts = source.registration.artifacts
    specification = ResidentialSceneSpec.model_validate_json(
        Path(artifacts.neutral_manifest.location).read_text(encoding="utf-8")
    )
    candidate = _default_candidate(
        specification, source.registration.default_spawn_candidate_id
    )
    sidecar = UsdSidecar.model_validate_json(
        Path(artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    output_dir.mkdir(parents=True, exist_ok=True)
    release_genesis_review_runtime()
    gs = get_genesis_module(specification.seed)
    materials = {item.semantic_id: item.material for item in specification.objects}
    scene, mapping = build_usd_fixture_scene(
        Path(artifacts.openusd_stage.location),
        sidecar,
        seed=specification.seed,
        build=False,
        material_colours={
            entry.semantic_id: _material_colour(materials[entry.semantic_id])
            for entry in sidecar.entries
        },
        terrain_height_field=np.asarray(
            specification.terrain.height_samples, dtype=np.int16
        ),
        terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
        terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
        terrain_position=(
            specification.terrain.origin_x_m,
            specification.terrain.origin_y_m,
            0.0,
        ),
        terrain_colour=(0.20, 0.42, 0.16),
        native_terrain_semantic_id=specification.terrain.semantic_id,
        runtime_entities=runtime_entities,
        terrain_bound_semantic_ids=terrain_region_ids(
            specification.objects
        ).intersection(entry.semantic_id for entry in sidecar.entries),
        visual_only=True,
        review_lighting=True,
    )
    typed_scene = cast(_Scene, scene)
    robot = _add_robot(gs, typed_scene, candidate)
    typed_robot = cast(_Robot, robot)
    cameras = add_robot_mounted_cameras(typed_scene, rig)
    build_started = perf_counter()
    try:
        build_genesis_scene(typed_scene)
        build_elapsed_s = perf_counter() - build_started
        _require_kinematic((robot, *runtime_entities.values()))
        calibrations = attach_and_calibrate_robot_cameras(typed_robot, cameras, rig)
        typed_scene.step()
        captures, review_digests = capture_all_camera_channels(
            cameras,
            calibrations,
            runtime_entities,
            typed_robot,
            output_dir,
        )
    finally:
        typed_scene.destroy()
        release_genesis_review_runtime()
    request = SceneFactoryRequest(
        request_id="m9-robot-mounted-visual-capture",
        simulation_seed=specification.seed,
        artifacts=artifacts,
        revisions=source.revisions,
        requested_spawn_candidate_id=candidate.candidate_id,
    )
    manifest = RobotMountedSensorCaptureManifest(
        capture_mode="FAST_VISUAL_ONLY_SENSOR_CAPTURE",
        claim_limits=(
            "Robot-mounted camera attachment, intrinsics, instantiated extrinsics, "
            "RGB/depth rasterization, and separately stored semantic/normal training "
            "truth only. Measured robot pose, policy observations, collision, "
            "contact, support, reset stability, dynamics, navigation, and policy "
            "behavior are NOT_EVALUATED."
        ),
        sensor_rig_revision=rig.revision,
        robot_revision=rig.robot_revision,
        scene_configuration_digest=request.scene_configuration_digest,
        openusd_stage_inventory_digest=artifacts.canonical_openusd_stage_inventory_digest,
        sidecar_inventory_digest=sidecar.inventory_digest,
        runtime_mapping_digest=canonical_json_sha256(mapping),
        scene_id=f"residential:{artifacts.neutral_manifest.sha256}",
        spawn_candidate_id=candidate.candidate_id,
        sequence_id=0,
        simulation_time_s=0.0,
        captures=captures,
        review_artifact_reference_digests=review_digests,
        scene_kinematic_entity_count=len(
            {id(entity) for entity in runtime_entities.values()}
        ),
        robot_kinematic_entity_count=1,
        rigid_entity_count=0,
        build_elapsed_s=build_elapsed_s,
        total_elapsed_s=perf_counter() - started,
        policy_observation_emitted=False,
        measured_robot_run_state="NOT_EVALUATED",
        review_status="PENDING_VISUAL_INSPECTION",
    )
    manifest_path = output_dir / "sensor-capture-manifest.json"
    manifest_path.write_text(
        manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return manifest_path


def add_robot_mounted_cameras(
    scene: _Scene, rig: RobotMountedSensorRig
) -> dict[CameraRole, _Camera]:
    """Add every versioned rig camera before the owning scene is built."""
    return {
        spec.role: scene.add_camera(
            res=spec.resolution_px,
            pos=(0.0, 0.0, 1.0),
            lookat=(1.0, 0.0, 1.0),
            up=(0.0, 0.0, 1.0),
            fov=spec.vertical_fov_deg,
            GUI=False,
            near=spec.near_plane_m,
            far=spec.far_plane_m,
        )
        for spec in rig.cameras
    }


def attach_and_calibrate_robot_cameras(
    robot: _Robot,
    cameras: dict[CameraRole, _Camera],
    rig: RobotMountedSensorRig,
) -> dict[CameraRole, CameraCalibration]:
    """Attach cameras to instantiated links and derive exact rig calibration."""
    links = {link.name: link for link in robot.links}
    chassis = links.get("chassis")
    if chassis is None:
        raise ValueError("M9_SENSOR_CAPTURE_CHASSIS_LINK_MISSING")
    calibrations: dict[CameraRole, CameraCalibration] = {}
    for spec in rig.cameras:
        link = links.get(spec.link_name)
        if link is None:
            raise ValueError(f"M9_SENSOR_CAPTURE_LINK_MISSING:{spec.link_name}")
        camera = cameras[spec.role]
        camera.attach(link, _camera_from_link_transform(spec))
        camera.move_to_attach()
        translation, quaternion = _relative_sensor_pose(
            chassis, link, spec.link_from_sensor_translation_m
        )
        focal = spec.resolution_px[1] / (
            2.0 * tan(radians(spec.vertical_fov_deg) / 2.0)
        )
        calibrations[spec.role] = CameraCalibration(
            sensor_id=spec.sensor_id,
            sensor_frame_id=spec.sensor_frame_id,
            robot_frame_id=rig.robot_frame_id,
            job_site_frame_id=rig.job_site_frame_id,
            width_px=spec.resolution_px[0],
            height_px=spec.resolution_px[1],
            focal_length_px=(focal, focal),
            principal_point_px=(
                (spec.resolution_px[0] - 1) / 2.0,
                (spec.resolution_px[1] - 1) / 2.0,
            ),
            robot_from_sensor_translation_m=translation,
            robot_from_sensor_quaternion_wxyz=quaternion,
        )
    return calibrations


# Compatibility aliases for focused contract tests and existing internal callers.
_add_cameras = add_robot_mounted_cameras
_attach_and_calibrate = attach_and_calibrate_robot_cameras


def _relative_sensor_pose(
    chassis: _Link,
    sensor_link: _Link,
    link_from_sensor_translation_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> tuple[tuple[float, float, float], tuple[float, float, float, float]]:
    chassis_position = _vector(chassis.get_pos(), 3)
    sensor_position = _vector(sensor_link.get_pos(), 3)
    chassis_quaternion = _unit_quaternion(chassis.get_quat())
    sensor_quaternion = _unit_quaternion(sensor_link.get_quat())
    inverse_chassis = _quat_conjugate(chassis_quaternion)
    relative_link_translation = _quat_rotate(
        inverse_chassis,
        tuple(
            sensor - origin for sensor, origin in zip(sensor_position, chassis_position)
        ),
    )
    relative_link_quaternion = _quat_multiply(inverse_chassis, sensor_quaternion)
    optical_offset = _quat_rotate(
        relative_link_quaternion, link_from_sensor_translation_m
    )
    relative_translation = tuple(
        link_value + offset_value
        for link_value, offset_value in zip(relative_link_translation, optical_offset)
    )
    relative_sensor_quaternion = _unit_quaternion(
        _quat_multiply(relative_link_quaternion, _CAMERA_FROM_LINK_QUATERNION_WXYZ)
    )
    return relative_translation, relative_sensor_quaternion


def _camera_from_link_transform(
    spec: RobotMountedCameraSpec,
) -> tuple[tuple[float, float, float, float], ...]:
    x_m, y_m, z_m = spec.link_from_sensor_translation_m
    return (
        (0.0, 0.0, -1.0, x_m),
        (-1.0, 0.0, 0.0, y_m),
        (0.0, 1.0, 0.0, z_m),
        (0.0, 0.0, 0.0, 1.0),
    )


def _vector(value: object, expected: int) -> tuple[float, ...]:
    flattened = np.asarray(value).reshape(-1)
    if flattened.size != expected:
        raise RuntimeError("M9_SENSOR_CAPTURE_TRANSFORM_SHAPE_INVALID")
    return tuple(float(item) for item in flattened)


def _unit_quaternion(value: object) -> tuple[float, float, float, float]:
    quaternion = cast(tuple[float, float, float, float], _vector(value, 4))
    norm = sum(component * component for component in quaternion) ** 0.5
    if norm <= 1e-12:
        raise RuntimeError("M9_SENSOR_CAPTURE_QUATERNION_INVALID")
    return cast(
        tuple[float, float, float, float],
        tuple(component / norm for component in quaternion),
    )


def _quat_conjugate(
    quaternion: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    w, x, y, z = quaternion
    return (w, -x, -y, -z)


def _quat_multiply(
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


def _quat_rotate(
    quaternion: tuple[float, float, float, float],
    vector: tuple[float, float, float],
) -> tuple[float, float, float]:
    rotated = _quat_multiply(
        _quat_multiply(quaternion, (0.0, *vector)), _quat_conjugate(quaternion)
    )
    return (rotated[1], rotated[2], rotated[3])
