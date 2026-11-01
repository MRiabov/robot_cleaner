"""Actual Genesis-camera review artifacts for O2 structural house geometry."""

from __future__ import annotations

from hashlib import sha256
from json import dumps, loads
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from time import perf_counter
from typing import Protocol, cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.simulation.genesis.environment.residential_textures import (
    genesis_review_material_resolver,
    genesis_review_uv_resolver,
    genesis_terrain_material,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    build_o1_runtime_scene_specification,
    o1_terrain_material_texture,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.geometry.terrain_proxy import (
    CI_TERRAIN_COLLISION_REPRESENTATION,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    genesis_ci_terrain_grid_size,
)
from robot_cleaner.simulation.infrastructure.openusd.building_structure import (
    export_o2_house_structural_openusd_stage,
)
from robot_cleaner.simulation.scene.features.imported_assets.textures import (
    PreparedResidentialTextureCatalog,
    prepared_catalog_digest,
)
from robot_cleaner.simulation.scene.features.interior_dressing.interior_background import (
    INTERIOR_BACKGROUND_TAG,
    interior_background_summary,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.terrain_membership import (
    terrain_region_ids,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
)

O2_RUNTIME_REVIEW_REVISION = "m8-o2-runtime-review-v12"
O2_RUNTIME_VIEW_IDS = (
    "front",
    "rear",
    "left",
    "right",
    "top",
    "rear-foundation-low",
    "perspective-north-east",
    "perspective-south-west",
    "street-overview",
    "robot-height-front",
    "elevation-aperture-close-up",
    "cleaning-head-window-close-up",
    "roof-drainage-close-up",
    "extension-join-close-up",
    "extension-door-detail",
    "foundation-join-close-up",
)
O2_STRUCTURAL_FORM_CASES = (
    (201, "dublin-reference-01"),
    (202, "dublin-reference-04"),
    (203, "dublin-reference-12"),
    (204, "tralee-reference-01"),
    (205, "tralee-reference-10"),
)
O2_CI_COLLISION_SEMANTIC_IDS = frozenset(
    {
        "house.foundation.plinth",
        "house.gable.front",
        "house.main",
        "house.roof.east",
        "house.roof.west",
        "house.window.front.left.pane",
        "house.window.gable.front.pane.triangle",
    }
)


class _Camera(Protocol):
    def render(
        self,
        *,
        rgb: bool,
        segmentation: bool,
        colorize_seg: bool,
        normal: bool,
        force_render: bool,
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _Scene(Protocol):
    def add_camera(
        self,
        *,
        res: tuple[int, int],
        pos: tuple[float, float, float],
        lookat: tuple[float, float, float],
        up: tuple[float, float, float],
        fov: float,
        GUI: bool,
        far: float,
    ) -> _Camera: ...
    def build(self) -> None: ...
    def step(self) -> None: ...
    def destroy(self) -> None: ...


def render_o2_house_structural(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    texture_catalog: PreparedResidentialTextureCatalog | None = None,
) -> Path:
    """Render the canonical O2 shaded overview and its complete review portfolio."""
    render_o2_house_structural_review(
        seed, profile_id, output_dir, texture_catalog=texture_catalog
    )
    return output_dir / "o2-house-structural.png"


def render_o2_house_structural_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
    view_ids: tuple[str, ...] = O2_RUNTIME_VIEW_IDS,
    texture_catalog: PreparedResidentialTextureCatalog | None = None,
) -> Path:
    """Render O2's compiled OpenUSD export through Genesis in every required pass."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O2_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    unknown_views = set(view_ids) - set(O2_RUNTIME_VIEW_IDS)
    if not view_ids or unknown_views:
        suffix = ",".join(sorted(unknown_views)) if view_ids else "empty"
        raise ValueError(f"O2_RUNTIME_REVIEW_VIEW_SET_INVALID:{suffix}")
    review_started_s = perf_counter()
    specification = build_o1_runtime_scene_specification(seed, profile_id)
    openusd_stage_dir = output_dir / "openusd-stage"
    export_started_s = perf_counter()
    sidecar = export_o2_house_structural_openusd_stage(specification, openusd_stage_dir)
    export_elapsed_s = perf_counter() - export_started_s
    output_dir.mkdir(parents=True, exist_ok=True)
    passes = {
        "shaded": {
            entry.semantic_id: _material_colour(
                next(
                    item.material
                    for item in specification.objects
                    if item.semantic_id == entry.semantic_id
                )
            )
            for entry in sidecar.entries
        }
    }
    artifact_reference_digests: dict[str, str] = {}
    runtime_mapping: dict[str, str] = {}
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    build_elapsed_s = 0.0
    render_elapsed_s = 0.0
    poses = {
        view_id: pose
        for view_id, pose in _camera_poses(specification).items()
        if view_id in view_ids
    }
    for pass_id, colours in passes.items():
        scene, mapping = build_usd_fixture_scene(
            openusd_stage_dir / "o2-house-structural.usda",
            sidecar,
            build=False,
            material_colours=colours,
            material_resolver=genesis_review_material_resolver(
                specification, texture_catalog
            ),
            review_uv_resolver=(
                genesis_review_uv_resolver(specification, texture_catalog)
                if texture_catalog is not None
                else None
            ),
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
            terrain_diffuse_texture=o1_terrain_material_texture(specification),
            terrain_material_resolver=(
                (
                    lambda gs: genesis_terrain_material(
                        gs, specification, texture_catalog
                    )
                )
                if texture_catalog is not None
                else None
            ),
            terrain_bound_semantic_ids=terrain_region_ids(
                specification.objects
            ).intersection(entry.semantic_id for entry in sidecar.entries),
            # Camera acceptance is deliberately Kinematic-only.  The rigid
            # collision review is a separate, bounded measurement tier; making
            # every beauty/normal/semantic view compile SDFs only turns visual
            # iteration into a slow physics build and does not prove collision.
            visual_only=True,
            review_reference_position=_review_reference_position(specification),
            review_lighting=True,
            runtime_entities=runtime_entities,
        )
        runtime_mapping = mapping
        typed = cast(_Scene, scene)
        try:
            cameras = {
                view_id: typed.add_camera(
                    res=resolution,
                    pos=pose[0],
                    lookat=pose[1],
                    up=pose[2],
                    fov=(62.0 if view_id == "cleaning-head-window-close-up" else 42.0),
                    GUI=False,
                    far=120.0,
                )
                for view_id, pose in poses.items()
            }
            build_started_s = perf_counter()
            build_genesis_scene(typed)
            typed.step()
            build_elapsed_s += perf_counter() - build_started_s
            background_ids = {
                item.semantic_id
                for item in specification.objects
                if INTERIOR_BACKGROUND_TAG in item.tags
            }
            if any(
                semantic_id not in runtime_entities
                or type(runtime_entities[semantic_id]).__name__ != "KinematicEntity"
                for semantic_id in background_ids
            ):
                raise RuntimeError("M8_INTERIOR_BACKGROUND_NOT_KINEMATIC")
            render_started_s = perf_counter()
            for view_id, camera in cameras.items():
                rgb, _, segmentation, normal = camera.render(
                    rgb=True,
                    segmentation=pass_id == "shaded",
                    colorize_seg=pass_id == "shaded",
                    normal=pass_id == "shaded",
                    force_render=True,
                )
                if rgb is None:
                    raise RuntimeError("O2_RUNTIME_REVIEW_NO_RGB")
                image_path = output_dir / f"{view_id}-{pass_id}.png"
                _save_runtime_pass(
                    np.asarray(rgb),
                    image_path,
                    view_id,
                    pass_id,
                    specification,
                    mapping,
                )
                artifact_reference_digests[image_path.name] = _digest_file(image_path)
                if pass_id == "shaded":
                    if normal is None:
                        raise RuntimeError("O2_RUNTIME_REVIEW_NO_NORMAL_PASS")
                    if segmentation is None:
                        raise RuntimeError("O2_RUNTIME_REVIEW_NO_SEMANTIC_PASS")
                    semantic_path = output_dir / f"{view_id}-semantic-id.png"
                    _save_runtime_pass(
                        np.asarray(segmentation),
                        semantic_path,
                        view_id,
                        "semantic-id",
                        specification,
                        mapping,
                    )
                    artifact_reference_digests[semantic_path.name] = _digest_file(
                        semantic_path
                    )
                    normal_path = output_dir / f"{view_id}-normal.png"
                    _save_runtime_pass(
                        _normal_rgb(np.asarray(normal)),
                        normal_path,
                        view_id,
                        "normal",
                        specification,
                        mapping,
                    )
                    artifact_reference_digests[normal_path.name] = _digest_file(
                        normal_path
                    )
                    edge_path = output_dir / f"{view_id}-edge.png"
                    _save_runtime_pass(
                        _edge_rgb(np.asarray(normal)),
                        edge_path,
                        view_id,
                        "edge",
                        specification,
                        mapping,
                    )
                    artifact_reference_digests[edge_path.name] = _digest_file(edge_path)
                    bounds_path = output_dir / f"{view_id}-world-frame-bounds.png"
                    _save_world_frame_bounds_pass(
                        np.asarray(rgb),
                        bounds_path,
                        view_id,
                        specification,
                        tuple(entry.semantic_id for entry in sidecar.entries),
                    )
                    artifact_reference_digests[bounds_path.name] = _digest_file(
                        bounds_path
                    )
            render_elapsed_s += perf_counter() - render_started_s
        finally:
            typed.destroy()
    canonical_view = (
        "perspective-north-east"
        if "perspective-north-east" in view_ids
        else view_ids[0]
    )
    canonical = output_dir / f"{canonical_view}-shaded.png"
    overview = output_dir / "o2-house-structural.png"
    overview.write_bytes(canonical.read_bytes())
    artifact_reference_digests[overview.name] = _digest_file(overview)
    mapping_path = output_dir / "o2-house-structural-mapping.json"
    mapping_path.write_text(dumps(runtime_mapping, indent=2, sort_keys=True) + "\n")
    manifest = {
        "review_revision": O2_RUNTIME_REVIEW_REVISION,
        "seed": seed,
        "profile_id": profile_id,
        "scene_spec_digest": _scene_spec_digest(specification),
        "openusd_stage_inventory_digest": sidecar.openusd_stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": view_ids,
        "passes": ("shaded", "semantic-id", "normal", "edge", "world-frame-bounds"),
        "runtime_mapping": runtime_mapping,
        "terrain_bound_material_region_ids": tuple(
            sorted(
                terrain_region_ids(specification.objects).intersection(runtime_mapping)
            )
        ),
        "compiled_world_frame_bounds": _compiled_world_frame_bounds(
            specification, tuple(entry.semantic_id for entry in sidecar.entries)
        ),
        "semantic_colours": "GENESIS_COLORIZED_SEGMENTATION",
        "artifact_reference_digests": artifact_reference_digests,
        "render_build": {
            "entity_type": "KINEMATIC_VISUAL",
            "collision_enabled": False,
            "reason": "camera review does not measure physics",
        },
        "interior_background": {
            **interior_background_summary(specification.objects),
            "rendered_triangle_count": 12
            * int(interior_background_summary(specification.objects)["entity_count"]),
            "runtime_entity_types": {
                semantic_id: type(runtime_entities[semantic_id]).__name__
                for semantic_id in sorted(runtime_entities)
                if semantic_id.startswith("house.interior.")
            },
        },
        "performance": {
            "openusd_stage_export_ms": round(export_elapsed_s * 1000.0, 3),
            "scene_build_and_first_step_ms": round(build_elapsed_s * 1000.0, 3),
            "all_camera_render_ms": round(render_elapsed_s * 1000.0, 3),
            "review_total_ms": round((perf_counter() - review_started_s) * 1000.0, 3),
            "peak_rss_kib": getrusage(RUSAGE_SELF).ru_maxrss,
        },
        "professional_texture_catalog": (
            {
                "catalog_revision": texture_catalog.catalog_revision,
                "prepared_catalog_digest": prepared_catalog_digest(texture_catalog),
                "channels": (
                    "diffuse",
                    "roughness",
                    "normal",
                    "displacement",
                ),
                "geometry_displacement": False,
                "height_effect": "VISUAL_NORMAL_ONLY",
                "physical_material_and_collision_changed": False,
            }
            if texture_catalog is not None
            else None
        ),
        "ci_terrain_grid_size": genesis_ci_terrain_grid_size(),
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    manifest_path = output_dir / "o2-runtime-review-manifest.json"
    manifest_path.write_text(dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest_path


def render_o2_rigid_collision_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render the one deliberately-rigid O2 collision-measurement tier.

    This is kept separate from camera review so the costly SDF/rigid build has
    one clear purpose: prove that the exported structural members bind to real
    Genesis collision entities.
    """
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O2_RIGID_COLLISION_REVIEW_RESOLUTION_TOO_SMALL")
    specification = build_o1_runtime_scene_specification(seed, profile_id)
    openusd_stage_dir = output_dir / "openusd-stage"
    sidecar = export_o2_house_structural_openusd_stage(specification, openusd_stage_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    ci_terrain_grid_size = genesis_ci_terrain_grid_size()
    selected_semantic_ids = (
        O2_CI_COLLISION_SEMANTIC_IDS if ci_terrain_grid_size is not None else None
    )
    scene, mapping = build_usd_fixture_scene(
        openusd_stage_dir / "o2-house-structural.usda",
        sidecar,
        build=False,
        material_colours={
            entry.semantic_id: _collision_colour(entry.interaction_role)
            for entry in sidecar.entries
        },
        terrain_height_field=np.asarray(specification.terrain.height_samples),
        terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
        terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
        terrain_position=(
            specification.terrain.origin_x_m,
            specification.terrain.origin_y_m,
            0.0,
        ),
        terrain_colour=(0.95, 0.82, 0.10),
        terrain_bound_semantic_ids=terrain_region_ids(
            specification.objects
        ).intersection(entry.semantic_id for entry in sidecar.entries),
        terrain_sdf_resolution=16,
        rigid_sdf_resolution=32,
        selected_semantic_ids=selected_semantic_ids,
        runtime_entities=runtime_entities,
        review_reference_position=_review_reference_position(specification),
    )
    typed = cast(_Scene, scene)
    try:
        poses = _camera_poses(specification)
        cameras = {
            view_id: typed.add_camera(
                res=resolution,
                pos=pose[0],
                lookat=pose[1],
                up=pose[2],
                fov=42.0,
                GUI=False,
                far=120.0,
            )
            for view_id, pose in poses.items()
        }
        build_genesis_scene(typed)
        typed.step()
        expected_rigid_ids = {
            entry.semantic_id
            for entry in sidecar.entries
            if entry.interaction_role is not InteractionRole.KINEMATIC_VISUAL
            and (
                selected_semantic_ids is None
                or entry.semantic_id in selected_semantic_ids
            )
        }
        observed_rigid_ids = {
            semantic_id
            for semantic_id, entity in runtime_entities.items()
            if semantic_id in expected_rigid_ids
            and type(entity).__name__ == "RigidEntity"
        }
        if observed_rigid_ids != expected_rigid_ids:
            raise RuntimeError("O2_RIGID_COLLISION_ENTITY_BINDING_INCOMPLETE")
        artifact_reference_digests: dict[str, str] = {}
        for view_id, camera in cameras.items():
            rgb, _, _, _ = camera.render(
                rgb=True,
                segmentation=False,
                colorize_seg=False,
                normal=False,
                force_render=True,
            )
            if rgb is None:
                raise RuntimeError("O2_RIGID_COLLISION_REVIEW_NO_RGB")
            image_path = output_dir / f"{view_id}-rigid-collision.png"
            _save_runtime_pass(
                np.asarray(rgb),
                image_path,
                view_id,
                "rigid-collision",
                specification,
                mapping,
            )
            artifact_reference_digests[image_path.name] = _digest_file(image_path)
    finally:
        typed.destroy()
    manifest_path = output_dir / "o2-rigid-collision-review-manifest.json"
    manifest_path.write_text(
        dumps(
            {
                "scene_spec_digest": _scene_spec_digest(specification),
                "openusd_stage_inventory_digest": sidecar.openusd_stage_inventory_digest,
                "sidecar_inventory_digest": sidecar.inventory_digest,
                "views": O2_RUNTIME_VIEW_IDS,
                "collision_representation": "GENESIS_RIGID_ENTITY",
                "collision_enabled": True,
                "ci_terrain_grid_size": ci_terrain_grid_size,
                "runtime_entity_types": {
                    semantic_id: type(entity).__name__
                    for semantic_id, entity in sorted(runtime_entities.items())
                },
                "rigid_collision_ids": sorted(observed_rigid_ids),
                "artifact_reference_digests": artifact_reference_digests,
                "review_status": "PENDING_VISUAL_INSPECTION",
                **(
                    {
                        "ci_terrain_collision_proxy": (
                            CI_TERRAIN_COLLISION_REPRESENTATION
                        ),
                        "ci_collision_proxy": {
                            "type": "REPRESENTATIVE_SEMANTIC_SUBSET",
                            "semantic_ids": sorted(O2_CI_COLLISION_SEMANTIC_IDS),
                        },
                    }
                    if selected_semantic_ids is not None
                    else {}
                ),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return manifest_path


def write_o2_structural_form_portfolio(output_dir: Path) -> Path:
    """Index only complete fixed-form reviews produced by isolated Genesis runs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    cases: list[dict[str, object]] = []
    for seed, profile_id in O2_STRUCTURAL_FORM_CASES:
        case_dir = output_dir / profile_id
        manifest_path = case_dir / "o2-runtime-review-manifest.json"
        if not manifest_path.is_file():
            raise RuntimeError("O2_STRUCTURAL_FORM_PORTFOLIO_MISSING_MANIFEST")
        manifest = loads(manifest_path.read_text(encoding="utf-8"))
        if (
            manifest.get("seed") != seed
            or manifest.get("profile_id") != profile_id
            or manifest.get("review_status") != "PENDING_VISUAL_INSPECTION"
            or tuple(manifest.get("views", ())) != O2_RUNTIME_VIEW_IDS
            or set(manifest.get("passes", ()))
            != {"shaded", "semantic-id", "normal", "edge", "world-frame-bounds"}
        ):
            raise RuntimeError("O2_STRUCTURAL_FORM_PORTFOLIO_INVALID_MANIFEST")
        artifact_reference_digests = manifest.get("artifact_reference_digests")
        if not isinstance(artifact_reference_digests, dict):
            raise RuntimeError("O2_STRUCTURAL_FORM_PORTFOLIO_STALE_SCENE_ARTIFACTS")
        digests = cast(dict[str, str], artifact_reference_digests)
        if len(digests) != len(O2_RUNTIME_VIEW_IDS) * 5 + 1 or any(
            not (case_dir / name).is_file() or _digest_file(case_dir / name) != digest
            for name, digest in digests.items()
        ):
            raise RuntimeError("O2_STRUCTURAL_FORM_PORTFOLIO_STALE_SCENE_ARTIFACTS")
        cases.append(
            {
                "seed": seed,
                "profile_id": profile_id,
                "scene_spec_digest": manifest["scene_spec_digest"],
                "review_manifest": str(manifest_path.relative_to(output_dir)),
                "review_manifest_sha256": _digest_file(manifest_path),
                "required_views": ("front", "rear", "perspective-north-east"),
            }
        )
    portfolio_path = output_dir / "o2-structural-form-portfolio.json"
    portfolio_path.write_text(
        dumps(
            {
                "review_revision": O2_RUNTIME_REVIEW_REVISION,
                "cases": cases,
                "review_status": "PENDING_VISUAL_INSPECTION",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return portfolio_path


def _camera_poses(
    specification: ResidentialSceneSpec,
) -> dict[
    str,
    tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ],
]:
    house_bounds = [
        item.geometry.world_frame_bounds
        for item in specification.objects
        if item.owner == "property_owner"
        and item.scene_object_type.name
        in {
            "HOUSE",
            "ELEVATION_WALL",
            "ROOF",
            "ROOF_RIDGE",
            "ROOF_FASCIA",
            "ROOF_SOFFIT",
            "GABLE",
            "CHIMNEY",
            "GUTTER",
            "DOWNPIPE",
            "EXTENSION",
            "NEIGHBOUR_HOUSE",
        }
    ]
    minimum_x = min(bounds.minimum.x_m for bounds in house_bounds)
    maximum_x = max(bounds.maximum.x_m for bounds in house_bounds)
    minimum_y = min(bounds.minimum.y_m for bounds in house_bounds)
    maximum_y = max(bounds.maximum.y_m for bounds in house_bounds)
    minimum_z = min(bounds.minimum.z_m for bounds in house_bounds)
    maximum_z = max(bounds.maximum.z_m for bounds in house_bounds)
    center_x = (minimum_x + maximum_x) / 2.0
    center_y = (minimum_y + maximum_y) / 2.0
    span = max(maximum_x - minimum_x, maximum_y - minimum_y)
    distance = max(span * 1.25, 18.0)
    house_height = maximum_z - minimum_z
    target = (center_x, center_y, minimum_z + house_height * 0.42)
    camera_height = max(house_height * 0.9, 7.0)
    height = minimum_z + camera_height
    front_aperture_bounds = [
        item.geometry.world_frame_bounds
        for item in specification.objects
        if item.semantic_id == "house.door.front"
        or item.semantic_id.startswith("house.window.front.")
    ]
    aperture_center_z = (
        (
            min(bounds.minimum.z_m for bounds in front_aperture_bounds)
            + max(bounds.maximum.z_m for bounds in front_aperture_bounds)
        )
        / 2.0
        if front_aperture_bounds
        else minimum_z + house_height * 0.38
    )
    extension_door_bounds = [
        item.geometry.world_frame_bounds
        for item in specification.objects
        if item.semantic_id.startswith("rear.extension.")
        and ".door." in item.semantic_id
    ]
    if extension_door_bounds:
        door_minimum_x = min(bounds.minimum.x_m for bounds in extension_door_bounds)
        door_maximum_x = max(bounds.maximum.x_m for bounds in extension_door_bounds)
        door_maximum_y = max(bounds.maximum.y_m for bounds in extension_door_bounds)
        door_minimum_z = min(bounds.minimum.z_m for bounds in extension_door_bounds)
        door_maximum_z = max(bounds.maximum.z_m for bounds in extension_door_bounds)
        door_center_x = (door_minimum_x + door_maximum_x) / 2.0
        door_center_z = (door_minimum_z + door_maximum_z) / 2.0
        door_width = door_maximum_x - door_minimum_x
        door_height = door_maximum_z - door_minimum_z
        door_camera_distance = max(door_width * 1.45, 2.6)
        extension_door_detail = (
            (
                door_center_x + door_width * 0.8,
                door_maximum_y + door_camera_distance,
                door_center_z + door_height * 0.03,
            ),
            (door_center_x, door_maximum_y, door_center_z),
            (0.0, 0.0, 1.0),
        )
    else:
        extension_door_detail = (
            (
                maximum_x + max(span * 0.18, 2.6),
                maximum_y + max(span * 0.18, 2.6),
                minimum_z + house_height * 0.28,
            ),
            (center_x, maximum_y, minimum_z + house_height * 0.28),
            (0.0, 0.0, 1.0),
        )
    robot_camera_y = minimum_y - max(span * 0.65, 8.0)
    robot_camera_z = specification.terrain.height_at_m(center_x, robot_camera_y) + 1.2
    return {
        "front": ((center_x, minimum_y - distance, height), target, (0.0, 0.0, 1.0)),
        "rear": ((center_x, maximum_y + distance, height), target, (0.0, 0.0, 1.0)),
        "left": ((minimum_x - distance, center_y, height), target, (0.0, 0.0, 1.0)),
        "right": ((maximum_x + distance, center_y, height), target, (0.0, 0.0, 1.0)),
        "top": (
            (center_x, center_y, minimum_z + distance * 1.45),
            target,
            (0.0, 1.0, 0.0),
        ),
        "rear-foundation-low": (
            (
                center_x - distance * 0.28,
                maximum_y + max(span * 0.45, 6.0),
                minimum_z + 1.15,
            ),
            (center_x, maximum_y - span * 0.12, minimum_z + 0.35),
            (0.0, 0.0, 1.0),
        ),
        "perspective-north-east": (
            (
                maximum_x + distance * 0.72,
                minimum_y - distance * 0.72,
                minimum_z + camera_height * 1.45,
            ),
            target,
            (0.0, 0.0, 1.0),
        ),
        "perspective-south-west": (
            (
                minimum_x - distance * 0.72,
                maximum_y + distance * 0.72,
                minimum_z + camera_height * 1.45,
            ),
            target,
            (0.0, 0.0, 1.0),
        ),
        "street-overview": (
            (
                center_x + distance * 0.9,
                minimum_y - distance * 1.15,
                minimum_z + camera_height * 1.8,
            ),
            (center_x, minimum_y + span * 0.35, minimum_z + house_height * 0.32),
            (0.0, 0.0, 1.0),
        ),
        "robot-height-front": (
            (center_x, robot_camera_y, robot_camera_z),
            (center_x, minimum_y, minimum_z + 1.6),
            (0.0, 0.0, 1.0),
        ),
        "elevation-aperture-close-up": (
            (center_x, minimum_y - max(span * 0.32, 4.2), aperture_center_z),
            (center_x, minimum_y, aperture_center_z),
            (0.0, 0.0, 1.0),
        ),
        "cleaning-head-window-close-up": _cleaning_head_window_camera(specification),
        "roof-drainage-close-up": (
            (
                maximum_x + max(span * 0.30, 4.0),
                minimum_y - max(span * 0.30, 4.0),
                maximum_z + house_height * 0.05,
            ),
            (maximum_x - span * 0.18, minimum_y, minimum_z + house_height * 0.72),
            (0.0, 0.0, 1.0),
        ),
        "extension-join-close-up": (
            (
                maximum_x + max(span * 0.32, 4.5),
                maximum_y + max(span * 0.32, 4.5),
                minimum_z + house_height * 0.55,
            ),
            (center_x, maximum_y - span * 0.18, minimum_z + house_height * 0.28),
            (0.0, 0.0, 1.0),
        ),
        "extension-door-detail": extension_door_detail,
        "foundation-join-close-up": (
            (
                minimum_x - max(span * 0.28, 4.0),
                minimum_y - max(span * 0.28, 4.0),
                minimum_z + 1.5,
            ),
            (center_x, minimum_y, minimum_z + 0.35),
            (0.0, 0.0, 1.0),
        ),
    }


def _review_reference_position(
    specification: ResidentialSceneSpec,
) -> tuple[float, float, float]:
    road = next(
        item for item in specification.objects if item.semantic_id == "job_site.road"
    )
    bounds = road.geometry.world_frame_bounds
    return (bounds.minimum.x_m + 1.2, bounds.minimum.y_m + 0.8, 0.15)


def _cleaning_head_window_camera(
    specification: ResidentialSceneSpec,
) -> tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]:
    """Place a near-pane camera at the least-obscured reachable front target."""
    curtain_rank = {
        "bare": 0,
        "open": 1,
        "tied": 2,
        "partly-drawn": 3,
        "closed": 4,
    }

    def visibility_rank(item: SceneObject) -> tuple[int, str]:
        opening_tag = f"opening:{item.semantic_id.removesuffix('.pane')}"
        states = {
            tag.removeprefix("curtain-position:")
            for curtain in specification.objects
            if opening_tag in curtain.tags
            for tag in curtain.tags
            if tag.startswith("curtain-position:")
        }
        rank = min((curtain_rank[run_state] for run_state in states), default=0)
        return (rank, item.semantic_id)

    front_panes = tuple(
        item
        for item in specification.objects
        if item.semantic_id.startswith("house.window.front.")
        and item.semantic_id.endswith(".pane")
    )
    if not front_panes:
        raise ValueError("M8_CLEANING_HEAD_CAMERA_FRONT_PANE_MISSING")
    reachable_panes = tuple(item for item in front_panes if item.reachable is True)
    pane = min(reachable_panes or front_panes, key=visibility_rank)
    bounds = pane.geometry.world_frame_bounds
    center_x_m = (bounds.minimum.x_m + bounds.maximum.x_m) / 2.0
    center_y_m = (bounds.minimum.y_m + bounds.maximum.y_m) / 2.0
    center_z_m = (bounds.minimum.z_m + bounds.maximum.z_m) / 2.0
    return (
        (center_x_m, bounds.minimum.y_m - 1.8, center_z_m),
        (center_x_m, center_y_m + 2.8, bounds.minimum.z_m + 0.65),
        (0.0, 0.0, 1.0),
    )


def _save_runtime_pass(
    image: np.ndarray,
    path: Path,
    view_id: str,
    pass_id: str,
    specification: ResidentialSceneSpec,
    mapping: dict[str, str],
) -> None:
    rendered = Image.fromarray(image.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(rendered)
    draw.text(
        (20, rendered.height - 58),
        "actual 1 m runtime reference",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    draw.text(
        (20, 18),
        f"Genesis runtime | O2 structural house | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    lot = specification.active_lot
    draw.text(
        (20, 38),
        f"lot bounds: {lot.vertices[0].x_m:.1f},{lot.vertices[0].y_m:.1f} to "
        f"{lot.vertices[2].x_m:.1f},{lot.vertices[2].y_m:.1f}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    if pass_id in {"semantic-id", "collision"}:
        draw.text(
            (20, 58),
            f"runtime IDs: {len(mapping)}; full mapping in JSON sidecar",
            fill="white",
            stroke_width=1,
            stroke_fill="black",
        )
    rendered.save(path)


def _save_world_frame_bounds_pass(
    image: np.ndarray,
    path: Path,
    view_id: str,
    specification: ResidentialSceneSpec,
    semantic_ids: tuple[str, ...],
) -> None:
    """Draw the exact compiled AABBs on the corresponding Genesis frame."""
    rendered = Image.fromarray(image.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(rendered)
    draw.text(
        (20, 18),
        f"Genesis runtime | O2 structural house | {view_id} | world-bounds",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    objects = {item.semantic_id: item for item in specification.objects}
    structural_ids = tuple(
        semantic_id
        for semantic_id in semantic_ids
        if semantic_id.startswith(("house.", "rear.extension"))
    )
    priority_ids = (
        "house.foundation.plinth",
        "house.main",
        "house.roof.west",
        "house.roof.east",
        "house.roof.ridge",
        "house.gable.front",
        "house.gable.rear",
        "house.gutter.front",
        "house.gutter.rear",
        "house.downpipe.front.west",
        "house.downpipe.front.east",
        "house.downpipe.rear.west",
        "house.downpipe.rear.east",
        "rear.extension",
        "rear.extension.roof",
        "rear.extension.gutter.rear",
        "rear.extension.downpipe.rear.east",
    )
    ordered_ids = tuple(
        semantic_id for semantic_id in priority_ids if semantic_id in structural_ids
    ) + tuple(
        semantic_id for semantic_id in structural_ids if semantic_id not in priority_ids
    )
    rows = ordered_ids[: min(len(ordered_ids), 26)]
    draw.rectangle((14, 48, 690, 64 + 18 * len(rows)), fill=(0, 0, 0))
    for index, semantic_id in enumerate(rows):
        bounds = objects[semantic_id].geometry.world_frame_bounds
        draw.text(
            (20, 54 + 18 * index),
            f"{semantic_id}: ({bounds.minimum.x_m:.2f}, {bounds.minimum.y_m:.2f}, {bounds.minimum.z_m:.2f}) -> "
            f"({bounds.maximum.x_m:.2f}, {bounds.maximum.y_m:.2f}, {bounds.maximum.z_m:.2f}) m",
            fill="white",
        )
    draw.text(
        (20, rendered.height - 58),
        f"exact compiled AABBs | showing {len(rows)}/{len(structural_ids)} structural entities",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    rendered.save(path)


def _compiled_world_frame_bounds(
    specification: ResidentialSceneSpec, semantic_ids: tuple[str, ...]
) -> dict[str, dict[str, tuple[float, float, float]]]:
    """Serialize every exported entity's exact compiled AABB for machine review."""
    objects = {item.semantic_id: item for item in specification.objects}
    return {
        semantic_id: {
            "minimum_m": (
                bounds.minimum.x_m,
                bounds.minimum.y_m,
                bounds.minimum.z_m,
            ),
            "maximum_m": (
                bounds.maximum.x_m,
                bounds.maximum.y_m,
                bounds.maximum.z_m,
            ),
        }
        for semantic_id in semantic_ids
        for bounds in (objects[semantic_id].geometry.world_frame_bounds,)
    }


def _material_colour(
    material: MountingSurfaceMaterial | None,
) -> tuple[float, float, float]:
    """Keep structural-glass and frame geometry legible in the Genesis review."""
    if material is MountingSurfaceMaterial.GLASS:
        # Deliberately opaque blue in P2 review: it identifies real pane mesh
        # without falsely claiming a P4 transmissive material/UV asset.
        return (0.16, 0.42, 0.58)
    if material is MountingSurfaceMaterial.UPVC:
        return (0.82, 0.84, 0.83)
    if material is MountingSurfaceMaterial.TIMBER:
        return (0.32, 0.16, 0.08)
    if material is MountingSurfaceMaterial.STONE:
        return (0.58, 0.55, 0.49)
    if material is MountingSurfaceMaterial.RENDER:
        return (0.72, 0.60, 0.50)
    if material is MountingSurfaceMaterial.SLATE:
        return (0.14, 0.17, 0.20)
    if material is MountingSurfaceMaterial.BRICK:
        return (0.48, 0.22, 0.14)
    if material is MountingSurfaceMaterial.METAL:
        return (0.22, 0.25, 0.28)
    if material is MountingSurfaceMaterial.INTERIOR_PAINT:
        return (0.73, 0.69, 0.62)
    if material is MountingSurfaceMaterial.TEXTILE:
        return (0.44, 0.16, 0.24)
    if material is MountingSurfaceMaterial.CERAMIC:
        return (0.38, 0.57, 0.58)
    if material is MountingSurfaceMaterial.WARM_LIGHT:
        return (1.0, 0.72, 0.28)
    if material is MountingSurfaceMaterial.TARMAC:
        return (0.14, 0.15, 0.16)
    if material in {MountingSurfaceMaterial.CONCRETE, MountingSurfaceMaterial.PAVING}:
        return (0.43, 0.40, 0.36)
    return (0.64, 0.61, 0.55)


def _semantic_colours(
    semantic_ids: tuple[str, ...],
) -> dict[str, tuple[float, float, float]]:
    palette = (
        (0.85, 0.18, 0.18),
        (0.15, 0.62, 0.22),
        (0.18, 0.34, 0.86),
        (0.92, 0.66, 0.10),
        (0.58, 0.20, 0.72),
    )
    return {
        semantic_id: palette[index % len(palette)]
        for index, semantic_id in enumerate(semantic_ids)
    }


def _collision_colour(role: InteractionRole) -> tuple[float, float, float]:
    if role is InteractionRole.KINEMATIC_VISUAL:
        return (0.10, 0.50, 0.95)
    if role is InteractionRole.DYNAMIC_RIGID:
        return (0.95, 0.25, 0.10)
    return (0.95, 0.82, 0.10)


def _normal_rgb(normal: np.ndarray) -> np.ndarray:
    channels = normal[..., :3]
    if np.issubdtype(channels.dtype, np.integer) or float(np.max(channels)) > 1.5:
        return np.clip(channels, 0, 255).astype(np.uint8)
    return np.clip((channels + 1.0) * 127.5, 0, 255).astype(np.uint8)


def _edge_rgb(normal: np.ndarray) -> np.ndarray:
    encoded = _normal_rgb(normal)
    vertical = np.zeros(encoded.shape[:2], dtype=np.uint8)
    horizontal = np.zeros_like(vertical)
    signed = encoded.astype(np.int16)
    vertical[1:, :] = np.max(np.abs(np.diff(signed, axis=0)), axis=2)
    horizontal[:, 1:] = np.max(np.abs(np.diff(signed, axis=1)), axis=2)
    edge = np.where(np.maximum(vertical, horizontal) > 24, 255, 0).astype(np.uint8)
    return np.repeat(edge[..., None], 3, axis=2)


def _digest_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _scene_spec_digest(specification: ResidentialSceneSpec) -> str:
    return sha256(
        dumps(
            specification.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


# Shared O3+ house-review implementation vocabulary.  These keep every house
# batch on one Genesis camera/pass contract instead of rebuilding a schematic
# or a separate renderer per assembly family.
HouseReviewScene = _Scene
house_camera_poses = _camera_poses
house_collision_colour = _collision_colour
house_edge_rgb = _edge_rgb
house_normal_rgb = _normal_rgb
house_review_reference_position = _review_reference_position
house_semantic_colours = _semantic_colours
house_material_colour = _material_colour
