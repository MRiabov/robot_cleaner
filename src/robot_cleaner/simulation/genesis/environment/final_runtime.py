"""Runtime-faithful manual-control assembly of the integrated M8 scene."""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, cos, sin
from pathlib import Path
from typing import Any, Protocol, cast

import numpy as np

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
    genesis_review_material_resolver,
    genesis_review_uv_resolver,
    genesis_review_visual_batch_key_resolver,
    genesis_terrain_material,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    build_o1_runtime_scene_specification,
)
from robot_cleaner.simulation.genesis.environment.terrain.reachable import (
    reachable_terrain_bounds,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    SceneContentToggles,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.robot.reset import register_initial_robot_pose
from robot_cleaner.simulation.genesis.runtime.adapter import (
    GenesisBackend,
    GenesisPrebuiltAssembly,
    release_genesis_review_runtime,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    MANUAL_VIEWER_RESOLUTION,
    set_manual_viewer_visible,
)
from robot_cleaner.simulation.infrastructure.openusd.front_garden_access import (
    O5_NATIVE_TERRAIN_REGION_IDS,
)
from robot_cleaner.simulation.infrastructure.openusd.imported_assets import (
    load_o8_runtime_meshes,
)
from robot_cleaner.simulation.infrastructure.openusd.neighbourhood_context import (
    export_o9_neighbourhood_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8CatalogProfile,
    load_o8_asset_catalog,
)
from robot_cleaner.simulation.infrastructure.openusd.street_base import (
    O1_NATIVE_TERRAIN_REGION_IDS,
)
from robot_cleaner.simulation.infrastructure.openusd.vegetation import (
    load_o7_runtime_meshes,
    load_o7_runtime_textures,
    o7_occluded_foliage_visual_ids,
)
from robot_cleaner.simulation.infrastructure.openusd.vegetation_assets import (
    load_o7_vegetation_catalog,
)
from robot_cleaner.simulation.scene.features.backyard.access_models import (
    RobotSpawnCandidate,
)
from robot_cleaner.simulation.scene.features.imported_assets.textures import (
    PreparedResidentialTextureCatalog,
)
from robot_cleaner.simulation.scene.models import InteractionRole, ResidentialSceneSpec

M8_FINAL_RUNTIME_REVISION = "m8-final-o1-o9-manual-runtime-v2"
_TERRAIN_SDF_RESOLUTION = 16
_RIGID_SDF_RESOLUTION = 16


class _Scene(Protocol):
    viewer: object

    def add_camera(self, **kwargs: object) -> object: ...

    def destroy(self) -> None: ...


@dataclass(frozen=True)
class M8FinalRuntimeScene:
    """Built O1--O9 developer scene transferred into the runtime adapter."""

    simulator_backend: GenesisBackend
    specification: ResidentialSceneSpec
    spawn_candidate: RobotSpawnCandidate
    semantic_mapping: dict[str, str]
    rigid_semantic_count: int
    kinematic_semantic_count: int
    rigid_entity_count: int
    kinematic_entity_count: int
    omitted_visual_semantic_count: int
    benchmark_camera: object | None


def load_m8_final_runtime_scene(
    seed: int,
    profile_id: str,
    frontage_grade_deg: float | None,
    openusd_stage_dir: Path,
    *,
    texture_catalog: PreparedResidentialTextureCatalog,
    o7_asset_root: Path,
    o8_asset_root: Path,
    show_viewer: bool,
    defer_viewer_presentation: bool = False,
    execution_profile: GenesisExecutionProfile = GenesisExecutionProfile.DEVELOPMENT,
    include_occluded_vegetation_visuals: bool | None = None,
    add_benchmark_camera: bool = False,
) -> M8FinalRuntimeScene:
    """Build the dressed O1--O9 scene with physical terrain, colliders and robot."""
    if defer_viewer_presentation and not show_viewer:
        raise ValueError("M8_FINAL_RUNTIME_DEFERRED_VIEWER_REQUIRES_VIEWER")
    specification = build_o1_runtime_scene_specification(
        seed, profile_id, frontage_grade_deg
    )
    if specification.terrain_profile.frontage_grade_deg == 0.0:
        raise ValueError("M8_FINAL_RUNTIME_REQUIRES_NON_FLAT_FRONTAGE_GRADE")
    candidate = _default_spawn(specification)
    samples = np.asarray(specification.terrain.height_samples, dtype=np.int16)
    if int(np.ptp(samples)) == 0:
        raise RuntimeError("M8_FINAL_RUNTIME_COMPILED_TERRAIN_IS_FLAT")

    # Validate the same prepared catalogs used by the integrated final renderer
    # before Genesis owns any process-global resources.
    load_o7_vegetation_catalog(o7_asset_root)
    load_o8_asset_catalog(o8_asset_root, profile=O8CatalogProfile.QUICK_SCENE_REVIEW)
    sidecar = export_o9_neighbourhood_openusd_stage(
        specification,
        openusd_stage_dir,
        o8_asset_root=o8_asset_root,
        o7_asset_root=o7_asset_root,
    )
    openusd_stage_path = openusd_stage_dir / "o9-neighbourhood.usda"
    runtime_meshes = {
        **load_o7_runtime_meshes(o7_asset_root),
        **load_o8_runtime_meshes(
            o8_asset_root, catalog_profile=O8CatalogProfile.QUICK_SCENE_REVIEW
        ),
    }
    runtime_textures = load_o7_runtime_textures(o7_asset_root)
    excluded_visual_ids = _excluded_development_visual_ids(
        sidecar,
        execution_profile,
        include_occluded_vegetation_visuals,
    )
    terrain_bound_ids = (
        O1_NATIVE_TERRAIN_REGION_IDS | O5_NATIVE_TERRAIN_REGION_IDS
    ).intersection(entry.semantic_id for entry in sidecar.entries)
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    viewer_position, viewer_lookat = _viewer_pose(candidate)

    # A camera or human only looks at this scene when a viewer or benchmark
    # camera is attached; otherwise it is an eval-only physics build. The lean
    # preset drops every KINEMATIC_VISUAL entity and all texture work while the
    # collidable terrain crop, static collider aggregate, and robot -- the only
    # physics measurements the eval loop reads -- are unchanged.
    dressed = show_viewer or add_benchmark_camera
    content = (
        SceneContentToggles.rendering()
        if dressed
        else SceneContentToggles.physics_eval_only()
    )
    # The reachable rectangle bounds the collidable terrain to spawn, driven
    # routes, and structural footprints; the full 193-sample field still drives
    # height_at_m, cameras, and spawn admission.
    collision_bounds = reachable_terrain_bounds(specification)
    terrain_collision_bounds = (
        collision_bounds.min_x_m,
        collision_bounds.min_y_m,
        collision_bounds.max_x_m,
        collision_bounds.max_y_m,
    )

    release_genesis_review_runtime()
    scene, mapping = build_usd_fixture_scene(
        openusd_stage_path,
        sidecar,
        seed=seed,
        solver_substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
        accepted_runtime_rigid_options=True,
        build=False,
        content=content,
        terrain_collision_bounds=terrain_collision_bounds,
        material_resolver=(
            genesis_review_material_resolver(specification, texture_catalog)
            if dressed
            else None
        ),
        review_uv_resolver=(
            genesis_review_uv_resolver(specification, texture_catalog)
            if dressed
            else None
        ),
        terrain_height_field=samples,
        terrain_profile=specification.terrain_profile,
        terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
        terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
        terrain_position=(
            specification.terrain.origin_x_m,
            specification.terrain.origin_y_m,
            0.0,
        ),
        terrain_material_resolver=(
            (lambda gs: genesis_terrain_material(gs, specification, texture_catalog))
            if dressed
            else None
        ),
        terrain_sdf_resolution=_TERRAIN_SDF_RESOLUTION,
        rigid_sdf_resolution=_RIGID_SDF_RESOLUTION,
        native_terrain_semantic_id=specification.terrain.semantic_id,
        terrain_bound_semantic_ids=frozenset(terrain_bound_ids),
        runtime_entities=runtime_entities,
        runtime_meshes=runtime_meshes if dressed else None,
        runtime_textures=runtime_textures if dressed else None,
        aggregate_static_collidables=True,
        static_collidable_visuals=dressed,
        excluded_visual_semantic_ids=excluded_visual_ids,
        visual_batch_key_resolver=(
            genesis_review_visual_batch_key_resolver(specification, texture_catalog)
            if dressed
            else None
        ),
        review_lighting=dressed,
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
            typed_scene.add_camera(
                res=MANUAL_VIEWER_RESOLUTION,
                pos=viewer_position,
                lookat=viewer_lookat,
                up=(0.0, 0.0, 1.0),
                fov=58.0,
                GUI=False,
                far=220.0,
            )
            if add_benchmark_camera
            else None
        )
        build_genesis_scene(typed_scene)
        if defer_viewer_presentation:
            set_manual_viewer_visible(
                typed_scene.viewer,
                visible=False,
            )
        # A lean physics/eval build never materializes non-terrain-bound
        # KINEMATIC_VISUAL entities, so they are absent from runtime_entities and
        # must not be role-validated. Terrain-bound surfaces stay: they alias the
        # real collidable terrain entity regardless of preset.
        active_entries = tuple(
            entry
            for entry in sidecar.entries
            if entry.semantic_id not in excluded_visual_ids
            and (
                content.include_kinematic_visuals
                or entry.semantic_id in terrain_bound_ids
                or entry.interaction_role is not InteractionRole.KINEMATIC_VISUAL
            )
        )
        rigid_count, kinematic_count = _validate_runtime_roles(
            active_entries,
            runtime_entities,
            frozenset(terrain_bound_ids),
        )
        if _runtime_entity_type(robot) != "RigidEntity":
            raise RuntimeError("M8_FINAL_RUNTIME_ROBOT_NOT_RIGID")
        register_initial_robot_pose(
            cast(object, typed_scene), cast(object, robot), candidate.initial_pose
        )
        rigid_entity_count, kinematic_entity_count = _runtime_entity_counts(typed_scene)
        simulator_backend = GenesisBackend(
            seed=seed,
            execution_profile=execution_profile,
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
                show_viewer=show_viewer,
                viewer_presentation_deferred=defer_viewer_presentation,
            ),
        )
    except BaseException:
        typed_scene.destroy()
        release_genesis_review_runtime()
        raise
    return M8FinalRuntimeScene(
        simulator_backend=simulator_backend,
        specification=specification,
        spawn_candidate=candidate,
        semantic_mapping=mapping,
        rigid_semantic_count=rigid_count,
        kinematic_semantic_count=kinematic_count,
        rigid_entity_count=rigid_entity_count,
        kinematic_entity_count=kinematic_entity_count,
        omitted_visual_semantic_count=len(excluded_visual_ids),
        benchmark_camera=benchmark_camera,
    )


def _excluded_development_visual_ids(
    sidecar: object,
    execution_profile: GenesisExecutionProfile,
    include_occluded_vegetation_visuals: bool | None,
) -> frozenset[str]:
    include_occluded_visuals = (
        execution_profile is GenesisExecutionProfile.PRODUCTION
        if include_occluded_vegetation_visuals is None
        else include_occluded_vegetation_visuals
    )
    return (
        frozenset()
        if include_occluded_visuals
        else o7_occluded_foliage_visual_ids(cast(Any, sidecar))
    )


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
    run_state = candidate.initial_pose
    x, y, z, w = run_state.quaternion_xyzw
    yaw = atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    forward_x = cos(yaw)
    forward_y = sin(yaw)
    position = run_state.position_job_site_m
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
) -> tuple[int, int]:
    rigid_count = 0
    kinematic_count = 0
    for untyped_entry in entries:
        entry = cast(object, untyped_entry)
        semantic_id = cast(str, getattr(entry, "semantic_id"))
        role = cast(InteractionRole, getattr(entry, "interaction_role"))
        expected = (
            "RigidEntity"
            if semantic_id in terrain_bound_ids
            or role is not InteractionRole.KINEMATIC_VISUAL
            else "KinematicEntity"
        )
        actual = _runtime_entity_type(entities[semantic_id])
        if actual != expected:
            raise RuntimeError(
                f"M8_FINAL_RUNTIME_ROLE_MISMATCH:{semantic_id}:{expected}:{actual}"
            )
        if actual == "RigidEntity":
            rigid_count += 1
        else:
            kinematic_count += 1
    return rigid_count, kinematic_count


def _runtime_entity_type(entity: object) -> str:
    declared = getattr(entity, "genesis_entity_type", None)
    if isinstance(declared, str):
        return declared
    from genesis.engine.entities import KinematicEntity, RigidEntity

    if isinstance(entity, RigidEntity):
        return "RigidEntity"
    if isinstance(entity, KinematicEntity):
        return "KinematicEntity"
    raise RuntimeError(f"M8_FINAL_RUNTIME_ENTITY_KIND_UNKNOWN:{type(entity).__name__}")


def _runtime_entity_counts(scene: object) -> tuple[int, int]:
    kinds = tuple(_runtime_entity_type(entity) for entity in cast(Any, scene).entities)
    return kinds.count("RigidEntity"), kinds.count("KinematicEntity")
