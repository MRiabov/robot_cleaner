"""Runtime-faithful assembly of the integrated M8 scene."""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, cos, sin
from pathlib import Path
from typing import Any, Literal, Protocol, cast

import numpy as np

from robot_cleaner.scene.model.residential.access import RobotSpawnCandidate
from robot_cleaner.scene.model.residential.environment import (
    InteractionRole,
    ResidentialSceneSpec,
)
from robot_cleaner.simulation.environment.factory import canonical_model_digest
from robot_cleaner.simulation.environment.residential.textures import (
    PreparedResidentialTextureCatalog,
)
from robot_cleaner.simulation.evaluation.artifact_contracts import canonical_json_sha256
from robot_cleaner.simulation.genesis.environment.loading import (
    add_residential_runtime_robot,
)
from robot_cleaner.simulation.genesis.environment.residential_physics import (
    RESIDENTIAL_MOBILITY_HOLD_VELOCITY_GAIN,
    RESIDENTIAL_RESET_SETTLE_TIME_S,
    RESIDENTIAL_SOLVER_SUBSTEPS,
    RESIDENTIAL_TIME_STEP_S,
)
from robot_cleaner.simulation.genesis.environment.residential_textures import (
    genesis_review_surface_resolver,
    genesis_review_uv_resolver,
    genesis_review_visual_batch_key_resolver,
    genesis_terrain_surface,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.robot.reset import register_initial_robot_state
from robot_cleaner.simulation.genesis.runtime.adapter import (
    GenesisEnvironment,
    GenesisPrebuiltAssembly,
    release_genesis_review_runtime,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    MANUAL_VIEWER_RESOLUTION,
    set_manual_viewer_visible,
)
from robot_cleaner.simulation.openusd.backyard_access import (
    O6_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.openusd.front_garden_access import (
    O5_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.openusd.imported_assets import load_o8_runtime_meshes
from robot_cleaner.simulation.openusd.neighbourhood_context import (
    export_o9_neighbourhood_stage,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    O8CatalogProfile,
    load_o8_asset_catalog,
)
from robot_cleaner.simulation.openusd.street_base import (
    O1_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.openusd.vegetation import (
    load_o7_runtime_meshes,
    load_o7_runtime_textures,
)
from robot_cleaner.simulation.openusd.vegetation_assets import (
    load_o7_vegetation_catalog,
)

M8_FINAL_RUNTIME_REVISION = "m8-final-o1-o9-runtime-v3"
M8ContextMaterializationMode = Literal["tiered", "all-rigid"]
M8HeadlessCameraPose = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]
_TERRAIN_SDF_RESOLUTION = 16
_RIGID_SDF_RESOLUTION = 16


class _Scene(Protocol):
    viewer: object

    def add_camera(self, **kwargs: object) -> object: ...

    def destroy(self) -> None: ...


class _Camera(Protocol):
    def render(self, **kwargs: object) -> tuple[object | None, ...]: ...


@dataclass(frozen=True)
class M8FinalRuntimeScene:
    """Built O1--O9 scene transferred into the shared runtime adapter."""

    environment: GenesisEnvironment
    specification: ResidentialSceneSpec
    spawn_candidate: RobotSpawnCandidate
    semantic_mapping: dict[str, str]
    runtime_entities: dict[str, RuntimeEntityProtocol]
    terrain: RuntimeEntityProtocol
    terrain_heightmap_digest: str
    initial_state_digest: str
    runtime_mapping_revision: str
    runtime_mapping_digest: str
    mapped_semantic_ids: tuple[str, ...]
    sidecar_inventory_digest: str
    stage_inventory_digest: str
    rigid_semantic_count: int
    kinematic_semantic_count: int
    rigid_entity_count: int
    kinematic_entity_count: int
    visual_context_rigid_semantic_count: int
    visual_context_kinematic_semantic_count: int
    benchmark_camera: _Camera | None = None


def load_m8_final_runtime_scene(
    seed: int,
    profile_id: str,
    frontage_grade_deg: float | None,
    stage_dir: Path,
    *,
    texture_catalog: PreparedResidentialTextureCatalog,
    o7_asset_root: Path,
    o8_asset_root: Path,
    show_viewer: bool,
    defer_viewer_presentation: bool = False,
    headless_benchmark_camera: bool = False,
    headless_benchmark_camera_pose: M8HeadlessCameraPose | None = None,
    headless_benchmark_resolution: tuple[int, int] = MANUAL_VIEWER_RESOLUTION,
    context_materialization: M8ContextMaterializationMode = "tiered",
    specification: ResidentialSceneSpec | None = None,
    o8_catalog_profile: O8CatalogProfile = O8CatalogProfile.QUICK_PIPELINE_REVIEW,
) -> M8FinalRuntimeScene:
    """Build the dressed O1--O9 scene with physical terrain, colliders and robot."""
    if defer_viewer_presentation and not show_viewer:
        raise ValueError("M8_FINAL_RUNTIME_DEFERRED_VIEWER_REQUIRES_VIEWER")
    if headless_benchmark_camera and show_viewer:
        raise ValueError("M8_FINAL_RUNTIME_BENCHMARK_CAMERA_REQUIRES_HEADLESS")
    if min(headless_benchmark_resolution) < 64:
        raise ValueError("M8_FINAL_RUNTIME_BENCHMARK_RESOLUTION_TOO_SMALL")
    if context_materialization not in {"tiered", "all-rigid"}:
        raise ValueError("M8_FINAL_RUNTIME_CONTEXT_MATERIALIZATION_INVALID")
    supplied_specification = specification is not None
    specification = specification or materialize_o1_runtime_specification(
        seed, profile_id, frontage_grade_deg
    )
    if (
        specification.seed != seed
        or specification.profile_id != profile_id
        or (
            supplied_specification
            and specification.terrain_profile.frontage_grade_deg != frontage_grade_deg
        )
    ):
        raise ValueError("M8_FINAL_RUNTIME_SPECIFICATION_IDENTITY_MISMATCH")
    if specification.terrain_profile.frontage_grade_deg == 0.0:
        raise ValueError("M8_FINAL_RUNTIME_REQUIRES_NON_FLAT_FRONTAGE_GRADE")
    candidate = _default_spawn(specification)
    samples = np.asarray(specification.terrain.height_samples, dtype=np.int16)
    if int(np.ptp(samples)) == 0:
        raise RuntimeError("M8_FINAL_RUNTIME_COMPILED_TERRAIN_IS_FLAT")

    # Validate the same prepared catalogs used by the integrated final renderer
    # before Genesis owns any process-global resources.
    load_o7_vegetation_catalog(o7_asset_root)
    load_o8_asset_catalog(o8_asset_root, profile=o8_catalog_profile)
    sidecar = export_o9_neighbourhood_stage(
        specification,
        stage_dir,
        o8_asset_root=o8_asset_root,
        o7_asset_root=o7_asset_root,
        catalog_profile=o8_catalog_profile,
    )
    stage_path = stage_dir / "o9-neighbourhood.usda"
    runtime_meshes = {
        **load_o7_runtime_meshes(o7_asset_root),
        **load_o8_runtime_meshes(o8_asset_root, catalog_profile=o8_catalog_profile),
    }
    runtime_textures = load_o7_runtime_textures(o7_asset_root)
    terrain_bound_ids = (
        O1_TERRAIN_BOUND_SURFACE_IDS
        | O5_TERRAIN_BOUND_SURFACE_IDS
        | O6_TERRAIN_BOUND_SURFACE_IDS
    ).intersection(entry.semantic_id for entry in sidecar.entries)
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    viewer_position, viewer_lookat = _viewer_pose(candidate)

    release_genesis_review_runtime()
    scene, mapping = build_usd_fixture_scene(
        stage_path,
        sidecar,
        seed=seed,
        solver_substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
        accepted_runtime_rigid_options=True,
        build=False,
        surface_resolver=genesis_review_surface_resolver(
            specification, texture_catalog
        ),
        review_uv_resolver=genesis_review_uv_resolver(specification, texture_catalog),
        terrain_height_field=samples,
        terrain_profile=specification.terrain_profile,
        terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
        terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
        terrain_position=(
            specification.terrain.origin_x_m,
            specification.terrain.origin_y_m,
            0.0,
        ),
        terrain_surface_resolver=lambda gs: genesis_terrain_surface(
            gs, specification, texture_catalog
        ),
        terrain_sdf_resolution=_TERRAIN_SDF_RESOLUTION,
        rigid_sdf_resolution=_RIGID_SDF_RESOLUTION,
        native_terrain_semantic_id=specification.terrain.semantic_id,
        terrain_bound_semantic_ids=frozenset(terrain_bound_ids),
        runtime_entities=runtime_entities,
        runtime_meshes=runtime_meshes,
        runtime_textures=runtime_textures,
        aggregate_static_collidables=True,
        static_collidable_visuals=True,
        visual_batch_key_resolver=genesis_review_visual_batch_key_resolver(
            specification, texture_catalog
        ),
        visual_context_as_rigid=context_materialization == "all-rigid",
        review_lighting=True,
        review_shadows=False,
        show_viewer=show_viewer,
        manual_viewer_controls=show_viewer,
        realtime_manual_viewer=show_viewer,
        viewer_camera_position=viewer_position if show_viewer else None,
        viewer_camera_lookat=viewer_lookat if show_viewer else None,
    )
    typed_scene = cast(_Scene, scene)
    try:
        robot = add_residential_runtime_robot(
            cast(object, typed_scene), specification, candidate
        )
        benchmark_camera = (
            cast(
                _Camera,
                typed_scene.add_camera(
                    res=headless_benchmark_resolution,
                    pos=(
                        headless_benchmark_camera_pose[0]
                        if headless_benchmark_camera_pose is not None
                        else viewer_position
                    ),
                    lookat=(
                        headless_benchmark_camera_pose[1]
                        if headless_benchmark_camera_pose is not None
                        else viewer_lookat
                    ),
                    up=(
                        headless_benchmark_camera_pose[2]
                        if headless_benchmark_camera_pose is not None
                        else (0.0, 0.0, 1.0)
                    ),
                    fov=60.0,
                    GUI=False,
                    far=220.0,
                ),
            )
            if headless_benchmark_camera
            else None
        )
        build_genesis_scene(typed_scene)
        if defer_viewer_presentation:
            set_manual_viewer_visible(
                typed_scene.viewer,
                visible=False,
            )
        (
            rigid_count,
            kinematic_count,
            visual_context_rigid_count,
            visual_context_kinematic_count,
        ) = _validate_runtime_roles(
            sidecar.entries,
            runtime_entities,
            frozenset(terrain_bound_ids),
            context_materialization=context_materialization,
        )
        _bind_source_semantic_aliases(
            sidecar.entries,
            runtime_entities,
            mapping,
            frozenset(item.semantic_id for item in specification.objects),
        )
        if _runtime_kind(robot) != "RigidEntity":
            raise RuntimeError("M8_FINAL_RUNTIME_ROBOT_NOT_RIGID")
        register_initial_robot_state(
            cast(object, typed_scene), cast(object, robot), candidate.initial_state
        )
        rigid_entity_count, kinematic_entity_count = _runtime_entity_counts(typed_scene)
        environment = GenesisEnvironment(
            seed=seed,
            time_step_s=RESIDENTIAL_TIME_STEP_S,
            solver_substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
            show_viewer=show_viewer,
            manual_viewer_controls=show_viewer,
            mobility_hold_velocity_gain=RESIDENTIAL_MOBILITY_HOLD_VELOCITY_GAIN,
            prebuilt_assembly=GenesisPrebuiltAssembly(
                scene=cast(object, typed_scene),
                ground=cast(
                    object, runtime_entities[specification.terrain.semantic_id]
                ),
                robot=cast(object, robot),
                time_step_s=RESIDENTIAL_TIME_STEP_S,
                solver_substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
                reset_settle_time_s=RESIDENTIAL_RESET_SETTLE_TIME_S,
                runtime_entities=cast(dict[str, object], runtime_entities),
                show_viewer=show_viewer,
                viewer_presentation_deferred=defer_viewer_presentation,
                settle_on_reset=False,
            ),
        )
    except BaseException:
        typed_scene.destroy()
        release_genesis_review_runtime()
        raise
    return M8FinalRuntimeScene(
        environment=environment,
        specification=specification,
        spawn_candidate=candidate,
        semantic_mapping=mapping,
        runtime_entities=runtime_entities,
        terrain=runtime_entities[specification.terrain.semantic_id],
        terrain_heightmap_digest=canonical_model_digest(specification.terrain),
        initial_state_digest=canonical_model_digest(candidate.initial_state),
        runtime_mapping_revision=M8_FINAL_RUNTIME_REVISION,
        runtime_mapping_digest=canonical_json_sha256(mapping),
        mapped_semantic_ids=tuple(sorted(runtime_entities)),
        sidecar_inventory_digest=sidecar.inventory_digest,
        stage_inventory_digest=sidecar.stage_inventory_digest,
        rigid_semantic_count=rigid_count,
        kinematic_semantic_count=kinematic_count,
        rigid_entity_count=rigid_entity_count,
        kinematic_entity_count=kinematic_entity_count,
        visual_context_rigid_semantic_count=visual_context_rigid_count,
        visual_context_kinematic_semantic_count=visual_context_kinematic_count,
        benchmark_camera=benchmark_camera,
    )


def _bind_source_semantic_aliases(
    entries: tuple[object, ...],
    entities: dict[str, RuntimeEntityProtocol],
    mapping: dict[str, str],
    source_semantic_ids: frozenset[str],
) -> None:
    """Bind imported O8 runtime replacements to their neutral source identity."""
    for entry in entries:
        runtime_id = cast(str, getattr(entry, "semantic_id"))
        if not runtime_id.startswith("asset."):
            continue
        source_id = runtime_id.removeprefix("asset.")
        if source_id not in source_semantic_ids:
            continue
        runtime_entity = entities[runtime_id]
        existing = entities.get(source_id)
        if existing is not None and existing is not runtime_entity:
            raise RuntimeError(f"M8_FINAL_RUNTIME_SOURCE_ALIAS_COLLISION:{source_id}")
        entities[source_id] = runtime_entity
        mapping[source_id] = mapping[runtime_id]


def _default_spawn(specification: ResidentialSceneSpec) -> RobotSpawnCandidate:
    candidate = next(
        (
            item
            for item in specification.access_plan.spawn_candidates
            if item.candidate_id == specification.access_plan.default_spawn_candidate_id
        ),
        None,
    )
    if candidate is None or not candidate.qualified:
        raise ValueError("M8_FINAL_RUNTIME_DEFAULT_SPAWN_NOT_QUALIFIED")
    return candidate


def _viewer_pose(
    candidate: RobotSpawnCandidate,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    state = candidate.initial_state
    x, y, z, w = state.quaternion_xyzw
    yaw = atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    forward_x = cos(yaw)
    forward_y = sin(yaw)
    position = state.position_site_m
    return (
        (
            position.x_m - 4.0 * forward_x,
            position.y_m - 4.0 * forward_y,
            position.z_m + 2.4,
        ),
        (
            position.x_m + 1.4 * forward_x,
            position.y_m + 1.4 * forward_y,
            position.z_m + 0.7,
        ),
    )


def _validate_runtime_roles(
    entries: tuple[object, ...],
    entities: dict[str, RuntimeEntityProtocol],
    terrain_bound_ids: frozenset[str],
    *,
    context_materialization: M8ContextMaterializationMode,
) -> tuple[int, int, int, int]:
    rigid_count = 0
    kinematic_count = 0
    visual_context_rigid_count = 0
    visual_context_kinematic_count = 0
    for untyped_entry in entries:
        entry = cast(object, untyped_entry)
        semantic_id = cast(str, getattr(entry, "semantic_id"))
        role = cast(InteractionRole, getattr(entry, "interaction_role"))
        expected = (
            "RigidEntity"
            if context_materialization == "all-rigid"
            or semantic_id in terrain_bound_ids
            or role is not InteractionRole.KINEMATIC_VISUAL
            else "KinematicEntity"
        )
        actual = _runtime_kind(entities[semantic_id])
        if actual != expected:
            raise RuntimeError(
                f"M8_FINAL_RUNTIME_ROLE_MISMATCH:{semantic_id}:{expected}:{actual}"
            )
        if actual == "RigidEntity":
            rigid_count += 1
        else:
            kinematic_count += 1
        if (
            role is InteractionRole.KINEMATIC_VISUAL
            and semantic_id not in terrain_bound_ids
        ):
            if actual == "RigidEntity":
                visual_context_rigid_count += 1
            else:
                visual_context_kinematic_count += 1
    return (
        rigid_count,
        kinematic_count,
        visual_context_rigid_count,
        visual_context_kinematic_count,
    )


def _runtime_kind(entity: object) -> str:
    declared = getattr(entity, "genesis_entity_kind", None)
    if isinstance(declared, str):
        return declared
    from genesis.engine.entities import KinematicEntity, RigidEntity

    if isinstance(entity, RigidEntity):
        return "RigidEntity"
    if isinstance(entity, KinematicEntity):
        return "KinematicEntity"
    raise RuntimeError(f"M8_FINAL_RUNTIME_ENTITY_KIND_UNKNOWN:{type(entity).__name__}")


def _runtime_entity_counts(scene: object) -> tuple[int, int]:
    kinds = tuple(_runtime_kind(entity) for entity in cast(Any, scene).entities)
    return kinds.count("RigidEntity"), kinds.count("KinematicEntity")
