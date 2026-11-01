"""LOAD-1 assembly of one admitted residential source in Genesis."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol, cast

import numpy as np

from robot_cleaner.evaluation.infrastructure.corpus.robot_sensor_rig import (
    CameraRole,
    RobotMountedSensorRig,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
)
from robot_cleaner.simulation.genesis.environment.residential_physics import (
    RESIDENTIAL_MOBILITY_HOLD_VELOCITY_GAIN,
    RESIDENTIAL_RESET_SETTLE_TIME_S,
    RESIDENTIAL_SOLVER_SUBSTEPS,
    RESIDENTIAL_TIME_STEP_S,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.geometry.static_aggregate import (
    STATIC_COLLIDABLE_AGGREGATE_NAME,
)
from robot_cleaner.simulation.genesis.robot.reset import register_initial_robot_pose
from robot_cleaner.simulation.genesis.runtime.adapter import (
    GenesisBackend,
    GenesisPrebuiltAssembly,
    get_genesis_module,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.infrastructure.bindings.policy_observation_binding import (
    PolicyObservationBindingContext,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
)
from robot_cleaner.simulation.scene.features.backyard.access_models import (
    RobotSpawnCandidate,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.terrain_membership import (
    terrain_region_ids,
)
from robot_cleaner.simulation.scene.infrastructure.registration_source import (
    ResidentialSceneRegistrationManifest,
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    canonical_json_sha256,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    SceneFactoryRequest,
    canonical_data_model_digest,
)
from robot_cleaner.simulation.scene.models import InteractionRole, ResidentialSceneSpec

_TERRAIN_SDF_RESOLUTION = 16
_RIGID_SDF_RESOLUTION = 16
RESIDENTIAL_RUNTIME_MAPPING_REVISION = "m9-load1-residential-runtime-mapping-v2"


class _Joint(Protocol):
    name: str
    dofs_idx_local: tuple[int, ...]


class _Robot(Protocol):
    name: str
    n_dofs: int
    joints: tuple[_Joint, ...]

    def set_dofs_position(
        self,
        positions: list[float],
        indices: list[int],
        *,
        zero_velocity: bool,
    ) -> None: ...

    def set_dofs_velocity(
        self, velocities: list[float], dofs_idx_local: list[int]
    ) -> None: ...


class _Scene(Protocol):
    def add_entity(self, morph: object, *, name: str) -> object: ...

    def get_state(self) -> object: ...

    def reset(self, run_state: object | None = None) -> None: ...

    def destroy(self) -> None: ...


@dataclass(frozen=True)
class ResidentialRuntimeBinding:
    """One source semantic root bound to its owning Genesis runtime entity."""

    semantic_id: str
    root_prim_path: str
    geometry_prim_path: str
    interaction_role: InteractionRole
    source_runtime_locator: str
    runtime_entity_name: str
    runtime_entity_type: str
    runtime_locator: str


@dataclass(frozen=True)
class ResidentialLoadResult:
    """Inspectable development assembly; the caller owns scene destruction."""

    scene: object
    terrain: object
    robot: object
    bindings: tuple[ResidentialRuntimeBinding, ...]
    spawn_candidate_id: str
    initial_pose_digest: str
    terrain_heightmap_digest: str
    terrain_entity_name: str
    robot_entity_name: str
    robot_entity_type: str
    seed: int
    scene_configuration_digest: str
    openusd_stage_inventory_digest: str
    sidecar_inventory_digest: str
    runtime_mapping_revision: str
    runtime_mapping_digest: str
    sensor_rig_revision: str
    scene_id: str
    runtime_entities: dict[str, RuntimeEntityProtocol]
    sensor_cameras: dict[CameraRole, object] | None
    sensor_calibrations: dict[CameraRole, CameraCalibration] | None


@dataclass(frozen=True)
class ResidentialResetAblationLoadResult:
    """Diagnostic partial-collider assembly; never a valid LOAD measurement."""

    scene: object
    terrain: object
    robot: object
    selected_static_collidable_ids: tuple[str, ...]
    spawn_candidate_id: str
    seed: int


def load_registered_residential_scene_artifacts(
    registration_path: Path,
    resolved_spawn_candidate_id: str,
    *,
    sensor_rig: RobotMountedSensorRig | None = None,
) -> ResidentialLoadResult:
    """Build an admitted source without re-export, repair, or relocation."""
    source = load_residential_registration_manifest(registration_path)
    specification = _load_specification(source)
    candidate = _resolved_candidate(
        specification,
        source,
        resolved_spawn_candidate_id,
    )
    artifacts = source.registration.artifacts
    sidecar = UsdSidecar.model_validate_json(
        Path(artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    scene, mapping = build_usd_fixture_scene(
        Path(artifacts.openusd_stage.location),
        sidecar,
        seed=specification.seed,
        solver_substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
        accepted_runtime_rigid_options=True,
        build=False,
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
        terrain_sdf_resolution=_TERRAIN_SDF_RESOLUTION,
        rigid_sdf_resolution=_RIGID_SDF_RESOLUTION,
        native_terrain_semantic_id=specification.terrain.semantic_id,
        runtime_entities=runtime_entities,
        terrain_bound_semantic_ids=terrain_region_ids(
            specification.objects
        ).intersection(entry.semantic_id for entry in sidecar.entries),
        aggregate_static_collidables=True,
    )
    typed_scene = cast(_Scene, scene)
    try:
        bindings = _validated_bindings(
            sidecar,
            mapping,
            runtime_entities,
            terrain_ids=terrain_region_ids(specification.objects),
        )
        robot = add_residential_runtime_robot(typed_scene, specification, candidate)
        if _runtime_entity_type(robot) != "RigidEntity":
            raise RuntimeError("LOAD_ROBOT_ENTITY_TYPE_MISMATCH")
        sensor_cameras: dict[CameraRole, object] | None = None
        if sensor_rig is not None:
            if source.revisions.sensor_rig_revision != sensor_rig.revision:
                raise ValueError("LOAD_SENSOR_RIG_REVISION_MISMATCH")
            if source.revisions.robot_revision != sensor_rig.robot_revision:
                raise ValueError("LOAD_SENSOR_RIG_ROBOT_REVISION_MISMATCH")
            from robot_cleaner.simulation.genesis.environment.sensor_capture import (
                add_robot_mounted_cameras,
            )

            sensor_cameras = cast(
                dict[CameraRole, object],
                add_robot_mounted_cameras(cast(object, typed_scene), sensor_rig),
            )
        build_genesis_scene(typed_scene)
        register_initial_robot_pose(
            typed_scene,
            cast(_Robot, robot),
            candidate.initial_pose,
        )
        sensor_calibrations: dict[CameraRole, CameraCalibration] | None = None
        if sensor_rig is not None and sensor_cameras is not None:
            from robot_cleaner.simulation.genesis.environment.sensor_capture import (
                attach_and_calibrate_robot_cameras,
            )

            sensor_calibrations = attach_and_calibrate_robot_cameras(
                cast(object, robot),
                cast(dict[CameraRole, object], sensor_cameras),
                sensor_rig,
            )
        terrain = runtime_entities[specification.terrain.semantic_id]
        runtime_mapping_digest = canonical_json_sha256(
            [asdict(item) for item in bindings]
        )
        request = SceneFactoryRequest(
            request_id="residential-load-identity",
            simulation_seed=specification.seed,
            artifacts=artifacts,
            revisions=source.revisions,
            requested_spawn_candidate_id=candidate.candidate_id,
        )
        return ResidentialLoadResult(
            scene=scene,
            terrain=terrain,
            robot=robot,
            bindings=bindings,
            spawn_candidate_id=candidate.candidate_id,
            initial_pose_digest=canonical_data_model_digest(candidate.initial_pose),
            terrain_heightmap_digest=canonical_data_model_digest(specification.terrain),
            terrain_entity_name=terrain.name,
            robot_entity_name=str(getattr(robot, "name", "")),
            robot_entity_type=_runtime_entity_type(robot),
            seed=specification.seed,
            scene_configuration_digest=(request.scene_configuration_digest),
            openusd_stage_inventory_digest=artifacts.canonical_openusd_stage_inventory_digest,
            sidecar_inventory_digest=sidecar.inventory_digest,
            runtime_mapping_revision=RESIDENTIAL_RUNTIME_MAPPING_REVISION,
            runtime_mapping_digest=runtime_mapping_digest,
            sensor_rig_revision=source.revisions.sensor_rig_revision,
            scene_id=f"residential:{artifacts.neutral_manifest.sha256}",
            runtime_entities=runtime_entities,
            sensor_cameras=sensor_cameras,
            sensor_calibrations=sensor_calibrations,
        )
    except BaseException:
        typed_scene.destroy()
        raise


def bind_loaded_residential_runtime(
    result: ResidentialLoadResult,
) -> GenesisBackend:
    """Transfer one built LOAD-1 assembly into the accepted runtime adapter."""
    try:
        return GenesisBackend(
            seed=result.seed,
            execution_profile=GenesisExecutionProfile.PRODUCTION,
            time_step_s=RESIDENTIAL_TIME_STEP_S,
            solver_substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
            mobility_hold_velocity_gain=RESIDENTIAL_MOBILITY_HOLD_VELOCITY_GAIN,
            prebuilt_assembly=GenesisPrebuiltAssembly(
                scene=cast(object, result.scene),
                ground=cast(object, result.terrain),
                robot=cast(object, result.robot),
                time_step_s=RESIDENTIAL_TIME_STEP_S,
                solver_substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
                reset_settle_time_s=RESIDENTIAL_RESET_SETTLE_TIME_S,
            ),
        )
    except BaseException:
        cast(_Scene, result.scene).destroy()
        raise


def load_registered_residential_reset_ablation(
    registration_path: Path,
    resolved_spawn_candidate_id: str,
    *,
    selected_static_collidable_ids: frozenset[str],
) -> ResidentialResetAblationLoadResult:
    """Build an explicit collider subset for reset diagnosis only."""
    source = load_residential_registration_manifest(registration_path)
    specification = _load_specification(source)
    candidate = _resolved_candidate(
        specification,
        source,
        resolved_spawn_candidate_id,
    )
    artifacts = source.registration.artifacts
    sidecar = UsdSidecar.model_validate_json(
        Path(artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    terrain_ids = terrain_region_ids(specification.objects).intersection(
        entry.semantic_id for entry in sidecar.entries
    )
    available_static_ids = frozenset(
        entry.semantic_id
        for entry in sidecar.entries
        if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
        and entry.semantic_id not in terrain_ids
    )
    if unknown_ids := selected_static_collidable_ids.difference(available_static_ids):
        raise ValueError(
            "LOAD_RESET_ABLATION_STATIC_IDS_UNKNOWN:" + ",".join(sorted(unknown_ids))
        )
    ordered_selected_ids = tuple(
        entry.semantic_id
        for entry in sidecar.entries
        if entry.semantic_id in selected_static_collidable_ids
    )
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    scene, _mapping = build_usd_fixture_scene(
        Path(artifacts.openusd_stage.location),
        sidecar,
        seed=specification.seed,
        solver_substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
        accepted_runtime_rigid_options=True,
        build=False,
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
        terrain_sdf_resolution=_TERRAIN_SDF_RESOLUTION,
        rigid_sdf_resolution=_RIGID_SDF_RESOLUTION,
        native_terrain_semantic_id=specification.terrain.semantic_id,
        runtime_entities=runtime_entities,
        terrain_bound_semantic_ids=terrain_ids,
        aggregate_static_collidables=True,
        selected_semantic_ids=frozenset((*terrain_ids, *ordered_selected_ids)),
    )
    typed_scene = cast(_Scene, scene)
    try:
        robot = add_residential_runtime_robot(typed_scene, specification, candidate)
        if _runtime_entity_type(robot) != "RigidEntity":
            raise RuntimeError("LOAD_ROBOT_ENTITY_TYPE_MISMATCH")
        build_genesis_scene(typed_scene)
        register_initial_robot_pose(
            typed_scene,
            cast(_Robot, robot),
            candidate.initial_pose,
        )
        return ResidentialResetAblationLoadResult(
            scene=scene,
            terrain=runtime_entities[specification.terrain.semantic_id],
            robot=robot,
            selected_static_collidable_ids=ordered_selected_ids,
            spawn_candidate_id=candidate.candidate_id,
            seed=specification.seed,
        )
    except BaseException:
        typed_scene.destroy()
        raise


def bind_loaded_residential_reset_ablation(
    result: ResidentialResetAblationLoadResult,
) -> GenesisBackend:
    """Transfer a diagnostic partial-collider assembly into the runtime."""
    try:
        return GenesisBackend(
            seed=result.seed,
            time_step_s=RESIDENTIAL_TIME_STEP_S,
            solver_substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
            mobility_hold_velocity_gain=RESIDENTIAL_MOBILITY_HOLD_VELOCITY_GAIN,
            prebuilt_assembly=GenesisPrebuiltAssembly(
                scene=cast(object, result.scene),
                ground=cast(object, result.terrain),
                robot=cast(object, result.robot),
                time_step_s=RESIDENTIAL_TIME_STEP_S,
                solver_substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
                reset_settle_time_s=RESIDENTIAL_RESET_SETTLE_TIME_S,
            ),
        )
    except BaseException:
        cast(_Scene, result.scene).destroy()
        raise


def residential_policy_observation_context(
    result: ResidentialLoadResult,
    calibration: CameraCalibration,
) -> PolicyObservationBindingContext:
    """Expose only policy-safe LOAD identities to the OBS-1 binder."""
    return PolicyObservationBindingContext(
        scene_configuration_digest=result.scene_configuration_digest,
        openusd_stage_inventory_digest=result.openusd_stage_inventory_digest,
        sidecar_inventory_digest=result.sidecar_inventory_digest,
        runtime_mapping_revision=result.runtime_mapping_revision,
        runtime_mapping_digest=result.runtime_mapping_digest,
        sensor_rig_revision=result.sensor_rig_revision,
        scene_id=result.scene_id,
        calibration=calibration,
    )


def _load_specification(
    source: ResidentialSceneRegistrationManifest,
) -> ResidentialSceneSpec:
    return ResidentialSceneSpec.model_validate_json(
        Path(source.registration.artifacts.neutral_manifest.location).read_text(
            encoding="utf-8"
        )
    )


def _resolved_candidate(
    specification: ResidentialSceneSpec,
    source: ResidentialSceneRegistrationManifest,
    candidate_id: str,
) -> RobotSpawnCandidate:
    if candidate_id not in source.registration.qualified_spawn_candidate_ids:
        raise ValueError("LOAD_SPAWN_NOT_ADMITTED")
    candidate = next(
        (
            item
            for item in specification.access_plan.spawn_candidates
            if item.candidate_id == candidate_id
        ),
        None,
    )
    if candidate is None or not candidate.qualified:
        raise ValueError("LOAD_SPAWN_SOURCE_MISMATCH")
    return candidate


def add_residential_runtime_robot(
    scene: _Scene,
    specification: ResidentialSceneSpec,
    candidate: RobotSpawnCandidate,
) -> object:
    """Add the canonical articulated robot at one qualified residential spawn."""
    if (
        candidate.initial_pose.robot_revision
        != specification.access_plan.robot_revision
    ):
        raise ValueError("LOAD_ROBOT_REVISION_MISMATCH")
    run_state = candidate.initial_pose
    xyzw = run_state.quaternion_xyzw
    gs = get_genesis_module(specification.seed)
    return scene.add_entity(
        gs.morphs.URDF(
            file=str(robot_description_path()),
            pos=(
                run_state.position_job_site_m.x_m,
                run_state.position_job_site_m.y_m,
                run_state.position_job_site_m.z_m,
            ),
            quat=(xyzw[3], xyzw[0], xyzw[1], xyzw[2]),
            fixed=False,
            merge_fixed_links=False,
        ),
        name="p0_robot",
    )


def _validated_bindings(
    sidecar: UsdSidecar,
    mapping: dict[str, str],
    entities: dict[str, RuntimeEntityProtocol],
    *,
    terrain_ids: frozenset[str],
) -> tuple[ResidentialRuntimeBinding, ...]:
    expected_ids = {entry.semantic_id for entry in sidecar.entries}
    terrain_ids = terrain_ids.intersection(expected_ids)
    expected_entity_ids = expected_ids | {"terrain.job_site.heightfield"}
    if set(mapping) != expected_ids:
        raise RuntimeError("LOAD_RUNTIME_MAPPING_SET_MISMATCH")
    if set(entities) != expected_entity_ids:
        raise RuntimeError("LOAD_RUNTIME_ENTITY_SET_MISMATCH")
    bindings: list[ResidentialRuntimeBinding] = []
    for entry in sidecar.entries:
        entity = entities[entry.semantic_id]
        terrain_bound = entry.semantic_id in terrain_ids
        expected_locator = (
            "terrain.job_site.heightfield"
            if terrain_bound
            else STATIC_COLLIDABLE_AGGREGATE_NAME
            if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
            else entry.geometry_prim_path
        )
        if mapping[entry.semantic_id] != expected_locator:
            raise RuntimeError(
                f"LOAD_RUNTIME_MAPPING_PATH_MISMATCH:{entry.semantic_id}"
            )
        expected_name = (
            "terrain.job_site.heightfield"
            if terrain_bound
            else STATIC_COLLIDABLE_AGGREGATE_NAME
            if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
            else entry.semantic_id
        )
        if entity.name != expected_name:
            raise RuntimeError(f"LOAD_RUNTIME_ENTITY_NAME_MISMATCH:{entry.semantic_id}")
        expected_type = (
            "RigidEntity"
            if terrain_bound
            else "KinematicEntity"
            if entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
            else "RigidEntity"
        )
        actual_type = _runtime_entity_type(entity)
        if actual_type != expected_type:
            raise RuntimeError(
                "LOAD_RUNTIME_ENTITY_TYPE_MISMATCH:"
                f"{entry.semantic_id}:{expected_type}:{actual_type}"
            )
        bindings.append(
            ResidentialRuntimeBinding(
                semantic_id=entry.semantic_id,
                root_prim_path=entry.prim_path,
                geometry_prim_path=entry.geometry_prim_path,
                interaction_role=entry.interaction_role,
                source_runtime_locator=entry.entity_locator,
                runtime_entity_name=entity.name,
                runtime_entity_type=actual_type,
                runtime_locator=expected_locator,
            )
        )
    return tuple(bindings)


def _runtime_entity_type(entity: object) -> str:
    declared = getattr(entity, "genesis_entity_type", None)
    if isinstance(declared, str):
        return declared
    from genesis.engine.entities import KinematicEntity, RigidEntity

    if isinstance(entity, RigidEntity):
        return "RigidEntity"
    if isinstance(entity, KinematicEntity):
        return "KinematicEntity"
    raise RuntimeError(f"LOAD_RUNTIME_ENTITY_KIND_UNKNOWN:{type(entity).__name__}")
