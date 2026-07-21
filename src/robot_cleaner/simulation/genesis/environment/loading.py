"""LOAD-1 assembly of one admitted residential source in Genesis."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol, cast

import numpy as np

from robot_cleaner.contracts.control.policy_observation import CameraCalibration
from robot_cleaner.evaluation.data.robot_sensor_rig import (
    CameraRole,
    RobotMountedSensorRig,
)
from robot_cleaner.scene.model.residential.access import (
    RobotSpawnCandidate,
)
from robot_cleaner.scene.model.residential.environment import (
    InteractionRole,
    ResidentialSceneSpec,
)
from robot_cleaner.simulation.bindings.observation_binding import (
    ObservationBindingContext,
)
from robot_cleaner.simulation.environment.factory import (
    EnvironmentFactoryRequest,
    canonical_model_digest,
)
from robot_cleaner.simulation.environment.residential.source import (
    ResidentialEnvironmentRegistrationManifest,
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.evaluation.artifact_contracts import canonical_json_sha256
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
    STATIC_COLLIDABLE_AGGREGATE_BASE_LINK,
    STATIC_COLLIDABLE_AGGREGATE_NAME,
    static_aggregate_member_link_name,
    static_aggregate_member_locator,
)
from robot_cleaner.simulation.genesis.robot.reset import register_initial_robot_state
from robot_cleaner.simulation.genesis.runtime.adapter import (
    GenesisEnvironment,
    GenesisPrebuiltAssembly,
    get_genesis_module,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.openusd.backyard_access import (
    O6_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.openusd.stage import UsdSidecarEntry, UsdStageSidecar

_TERRAIN_SDF_RESOLUTION = 16
_RIGID_SDF_RESOLUTION = 16
RESIDENTIAL_RUNTIME_MAPPING_REVISION = "m9-load1-residential-runtime-mapping-v1"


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


class _RigidLink(Protocol):
    name: str
    geoms: tuple[object, ...]


class _StaticAggregate(Protocol):
    name: str
    links: tuple[_RigidLink, ...]


class _Scene(Protocol):
    def add_entity(self, morph: object, *, name: str) -> object: ...

    def get_state(self) -> object: ...

    def reset(self, state: object | None = None) -> None: ...

    def destroy(self) -> None: ...


@dataclass(frozen=True)
class ResidentialRuntimeBinding:
    """One source semantic root bound to its exact Genesis runtime entity."""

    semantic_id: str
    root_prim_path: str
    geometry_prim_path: str
    interaction_role: InteractionRole
    source_runtime_locator: str
    runtime_entity_name: str
    runtime_entity_kind: str
    runtime_geometry_locator: str


@dataclass(frozen=True)
class ResidentialLoadResult:
    """Inspectable development assembly; the caller owns scene destruction."""

    scene: object
    terrain: object
    robot: object
    bindings: tuple[ResidentialRuntimeBinding, ...]
    spawn_candidate_id: str
    initial_state_digest: str
    terrain_heightmap_digest: str
    terrain_entity_name: str
    robot_entity_name: str
    robot_entity_kind: str
    seed: int
    environment_configuration_digest: str
    stage_inventory_digest: str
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
    """Diagnostic partial-collider assembly; never valid as LOAD evidence."""

    scene: object
    terrain: object
    robot: object
    selected_static_collidable_ids: tuple[str, ...]
    spawn_candidate_id: str
    seed: int


def load_registered_residential_bundle(
    registration_path: Path,
    resolved_spawn_candidate_id: str,
    *,
    sensor_rig: RobotMountedSensorRig | None = None,
) -> ResidentialLoadResult:
    """Materialize an admitted source without re-export, repair, or relocation."""
    source = load_residential_registration_manifest(registration_path)
    specification = _load_specification(source)
    candidate = _resolved_candidate(
        specification,
        source,
        resolved_spawn_candidate_id,
    )
    artifacts = source.registration.artifacts
    sidecar = UsdStageSidecar.model_validate_json(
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
        terrain_bound_semantic_ids=O6_TERRAIN_BOUND_SURFACE_IDS.intersection(
            entry.semantic_id for entry in sidecar.entries
        ),
        aggregate_static_collidables=True,
    )
    typed_scene = cast(_Scene, scene)
    try:
        bindings = _validated_bindings(sidecar, mapping, runtime_entities)
        robot = add_residential_runtime_robot(typed_scene, specification, candidate)
        if _runtime_entity_kind(robot) != "RigidEntity":
            raise RuntimeError("LOAD_ROBOT_ENTITY_KIND_MISMATCH")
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
        _validate_static_aggregate(sidecar, runtime_entities)
        register_initial_robot_state(
            typed_scene,
            cast(_Robot, robot),
            candidate.initial_state,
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
        request = EnvironmentFactoryRequest(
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
            initial_state_digest=canonical_model_digest(candidate.initial_state),
            terrain_heightmap_digest=canonical_model_digest(specification.terrain),
            terrain_entity_name=terrain.name,
            robot_entity_name=str(getattr(robot, "name", "")),
            robot_entity_kind=_runtime_entity_kind(robot),
            seed=specification.seed,
            environment_configuration_digest=(request.environment_configuration_digest),
            stage_inventory_digest=artifacts.canonical_stage_inventory_digest,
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
) -> GenesisEnvironment:
    """Transfer one built LOAD-1 assembly into the accepted runtime adapter."""
    try:
        return GenesisEnvironment(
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
    sidecar = UsdStageSidecar.model_validate_json(
        Path(artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    terrain_ids = O6_TERRAIN_BOUND_SURFACE_IDS.intersection(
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
    selected_entries = tuple(
        entry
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
        if _runtime_entity_kind(robot) != "RigidEntity":
            raise RuntimeError("LOAD_ROBOT_ENTITY_KIND_MISMATCH")
        build_genesis_scene(typed_scene)
        _validate_static_aggregate_members(selected_entries, runtime_entities)
        register_initial_robot_state(
            typed_scene,
            cast(_Robot, robot),
            candidate.initial_state,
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
) -> GenesisEnvironment:
    """Transfer a diagnostic partial-collider assembly into the runtime."""
    try:
        return GenesisEnvironment(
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


def residential_observation_context(
    result: ResidentialLoadResult,
    calibration: CameraCalibration,
) -> ObservationBindingContext:
    """Expose only policy-safe LOAD identities to the OBS-1 binder."""
    return ObservationBindingContext(
        environment_configuration_digest=result.environment_configuration_digest,
        stage_inventory_digest=result.stage_inventory_digest,
        sidecar_inventory_digest=result.sidecar_inventory_digest,
        runtime_mapping_revision=result.runtime_mapping_revision,
        runtime_mapping_digest=result.runtime_mapping_digest,
        sensor_rig_revision=result.sensor_rig_revision,
        scene_id=result.scene_id,
        calibration=calibration,
    )


def _load_specification(
    source: ResidentialEnvironmentRegistrationManifest,
) -> ResidentialSceneSpec:
    return ResidentialSceneSpec.model_validate_json(
        Path(source.registration.artifacts.neutral_manifest.location).read_text(
            encoding="utf-8"
        )
    )


def _resolved_candidate(
    specification: ResidentialSceneSpec,
    source: ResidentialEnvironmentRegistrationManifest,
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
        candidate.initial_state.robot_revision
        != specification.access_plan.robot_revision
    ):
        raise ValueError("LOAD_ROBOT_REVISION_MISMATCH")
    state = candidate.initial_state
    xyzw = state.quaternion_xyzw
    gs = get_genesis_module(specification.seed)
    return scene.add_entity(
        gs.morphs.URDF(
            file=str(robot_description_path()),
            pos=(
                state.position_site_m.x_m,
                state.position_site_m.y_m,
                state.position_site_m.z_m,
            ),
            quat=(xyzw[3], xyzw[0], xyzw[1], xyzw[2]),
            fixed=False,
            merge_fixed_links=False,
        ),
        name="p0_robot",
    )


def _validated_bindings(
    sidecar: UsdStageSidecar,
    mapping: dict[str, str],
    entities: dict[str, RuntimeEntityProtocol],
) -> tuple[ResidentialRuntimeBinding, ...]:
    expected_ids = {entry.semantic_id for entry in sidecar.entries}
    terrain_ids = O6_TERRAIN_BOUND_SURFACE_IDS.intersection(expected_ids)
    expected_entity_ids = expected_ids | {"terrain.site.heightfield"}
    if set(mapping) != expected_ids:
        raise RuntimeError("LOAD_RUNTIME_MAPPING_SET_MISMATCH")
    if set(entities) != expected_entity_ids:
        raise RuntimeError("LOAD_RUNTIME_ENTITY_SET_MISMATCH")
    bindings: list[ResidentialRuntimeBinding] = []
    static_index = 0
    for entry in sidecar.entries:
        entity = entities[entry.semantic_id]
        terrain_bound = entry.semantic_id in terrain_ids
        expected_locator = (
            "terrain.site.heightfield"
            if terrain_bound
            else static_aggregate_member_locator(static_index)
            if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
            else entry.geometry_prim_path
        )
        if mapping[entry.semantic_id] != expected_locator:
            raise RuntimeError(
                f"LOAD_RUNTIME_MAPPING_PATH_MISMATCH:{entry.semantic_id}"
            )
        expected_name = (
            "terrain.site.heightfield"
            if terrain_bound
            else STATIC_COLLIDABLE_AGGREGATE_NAME
            if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
            else entry.semantic_id
        )
        if entity.name != expected_name:
            raise RuntimeError(f"LOAD_RUNTIME_ENTITY_NAME_MISMATCH:{entry.semantic_id}")
        expected_kind = (
            "RigidEntity"
            if terrain_bound
            else "KinematicEntity"
            if entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
            else "RigidEntity"
        )
        actual_kind = _runtime_entity_kind(entity)
        if actual_kind != expected_kind:
            raise RuntimeError(
                "LOAD_RUNTIME_ENTITY_KIND_MISMATCH:"
                f"{entry.semantic_id}:{expected_kind}:{actual_kind}"
            )
        bindings.append(
            ResidentialRuntimeBinding(
                semantic_id=entry.semantic_id,
                root_prim_path=entry.prim_path,
                geometry_prim_path=entry.geometry_prim_path,
                interaction_role=entry.interaction_role,
                source_runtime_locator=entry.genesis_locator,
                runtime_entity_name=entity.name,
                runtime_entity_kind=actual_kind,
                runtime_geometry_locator=expected_locator,
            )
        )
        if (
            not terrain_bound
            and entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
        ):
            static_index += 1
    return tuple(bindings)


def _validate_static_aggregate(
    sidecar: UsdStageSidecar,
    entities: dict[str, RuntimeEntityProtocol],
) -> None:
    terrain_ids = O6_TERRAIN_BOUND_SURFACE_IDS.intersection(
        entry.semantic_id for entry in sidecar.entries
    )
    static_entries = tuple(
        entry
        for entry in sidecar.entries
        if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
        and entry.semantic_id not in terrain_ids
    )
    _validate_static_aggregate_members(static_entries, entities)


def _validate_static_aggregate_members(
    static_entries: tuple[UsdSidecarEntry, ...],
    entities: dict[str, RuntimeEntityProtocol],
) -> None:
    if not static_entries:
        return
    semantic_ids = tuple(entry.semantic_id for entry in static_entries)
    aggregate = cast(_StaticAggregate, entities[semantic_ids[0]])
    if aggregate.name != STATIC_COLLIDABLE_AGGREGATE_NAME:
        raise RuntimeError("LOAD_STATIC_AGGREGATE_NAME_MISMATCH")
    if any(entities[semantic_id] is not aggregate for semantic_id in semantic_ids):
        raise RuntimeError("LOAD_STATIC_AGGREGATE_ENTITY_MISMATCH")
    if len(aggregate.links) != len(semantic_ids) + 1:
        raise RuntimeError(
            "LOAD_STATIC_AGGREGATE_LINK_COUNT_MISMATCH:"
            f"expected={len(semantic_ids) + 1}:actual={len(aggregate.links)}"
        )
    if (
        aggregate.links[0].name != STATIC_COLLIDABLE_AGGREGATE_BASE_LINK
        or aggregate.links[0].geoms
    ):
        raise RuntimeError("LOAD_STATIC_AGGREGATE_BASE_LINK_MISMATCH")
    member_links = aggregate.links[1:]
    if any(
        link.name != static_aggregate_member_link_name(index)
        for index, link in enumerate(member_links)
    ):
        raise RuntimeError("LOAD_STATIC_AGGREGATE_MEMBER_LINK_MISMATCH")
    actual_geometry_count = sum(len(link.geoms) for link in member_links)
    if actual_geometry_count != len(semantic_ids) or any(
        len(link.geoms) != 1 for link in member_links
    ):
        raise RuntimeError(
            "LOAD_STATIC_AGGREGATE_GEOMETRY_COUNT_MISMATCH:"
            f"expected={len(semantic_ids)}:actual={actual_geometry_count}"
        )


def _runtime_entity_kind(entity: object) -> str:
    declared = getattr(entity, "genesis_entity_kind", None)
    if isinstance(declared, str):
        return declared
    from genesis.engine.entities import KinematicEntity, RigidEntity

    if isinstance(entity, RigidEntity):
        return "RigidEntity"
    if isinstance(entity, KinematicEntity):
        return "KinematicEntity"
    raise RuntimeError(f"LOAD_RUNTIME_ENTITY_KIND_UNKNOWN:{type(entity).__name__}")
