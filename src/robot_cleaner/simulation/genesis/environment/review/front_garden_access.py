"""Actual Genesis review of O5 front-garden and access assemblies."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from time import perf_counter
from typing import cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.domain.procedural_environment import (
    InteractionRole,
    ResidentialSceneSpec,
)
from robot_cleaner.domain.surface_material import SurfaceMaterial
from robot_cleaner.simulation.environment.residential_texture_catalog import (
    PreparedResidentialTextureCatalog,
    TextureChannel,
    prepared_catalog_digest,
)
from robot_cleaner.simulation.genesis.environment.residential_textures import (
    genesis_review_surface_resolver,
    genesis_review_uv_resolver,
    genesis_terrain_surface,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    O1_RUNTIME_VIEW_IDS,
    O1ReviewScene,
    materialize_o1_runtime_specification,
    o1_camera_poses,
    o1_digest_file,
    o1_edge_rgb,
    o1_normal_rgb,
    o1_review_reference_position,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    release_genesis_review_runtime,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.openusd.front_garden_access import (
    export_o5_front_garden_access_stage,
)
from robot_cleaner.simulation.openusd.grass_model import (
    GRASS_MODEL_TAG,
    PreparedGrassModel,
)
from robot_cleaner.simulation.openusd.street_base import O1_TERRAIN_BOUND_SURFACE_IDS

O5_RUNTIME_REVIEW_REVISION = "m8-o5-runtime-review-v8"
O5_RUNTIME_VIEW_IDS = (
    *(view_id for view_id in O1_RUNTIME_VIEW_IDS if view_id != "bottom"),
    "front-garden-access-closeup",
    "grass-model-closeup",
    "side-gate-closeup",
)


def render_o5_front_garden_access_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
    texture_catalog: PreparedResidentialTextureCatalog | None = None,
    grass_model: PreparedGrassModel | None = None,
    grass_closeup_only: bool = False,
) -> Path:
    """Camera-render O5's real USD meshes in their complete street/house scene.

    This is visual-only review: every environment entity is a Genesis
    KinematicEntity with collision disabled.  Collision evidence remains a
    separate rigid-materialization responsibility, so review cannot spend its
    time compiling SDFs or accidentally be accepted as physics evidence.
    """
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O5_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    started = perf_counter()
    specification = materialize_o1_runtime_specification(seed, profile_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    stage_dir = output_dir / "stage"
    sidecar = export_o5_front_garden_access_stage(
        specification, stage_dir, grass_model=grass_model
    )
    semantic_colours = _semantic_colours(
        tuple(entry.semantic_id for entry in sidecar.entries)
    )
    grass_ids = frozenset(
        item.semantic_id
        for item in specification.objects
        if GRASS_MODEL_TAG in item.tags
    )
    if grass_ids:
        grass_semantic_colour = semantic_colours[min(grass_ids)]
        semantic_colours.update(
            (semantic_id, grass_semantic_colour) for semantic_id in grass_ids
        )
    materials = {item.semantic_id: item.material for item in specification.objects}
    passes = {
        "shaded": {
            entry.semantic_id: _surface_colour(materials[entry.semantic_id])
            for entry in sidecar.entries
        },
        "semantic-id": semantic_colours,
        "collision": {
            entry.semantic_id: _collision_colour(entry.interaction_role)
            for entry in sidecar.entries
        },
    }
    poses = _poses(specification)
    if grass_closeup_only:
        passes = {"shaded": passes["shaded"]}
        poses = {"grass-model-closeup": poses["grass-model-closeup"]}
    digests: dict[str, str] = {}
    mapping: dict[str, str] = {}
    shaded_runtime_types: dict[str, str] = {}
    shaded_unique_runtime_entity_count = 0
    grass_unique_runtime_entity_count = 0
    build_duration_s = 0.0
    render_duration_s = 0.0
    release_genesis_review_runtime()
    for pass_id, colours in passes.items():
        runtime_entities: dict[str, RuntimeEntityProtocol] = {}
        active_texture_catalog = texture_catalog if pass_id == "shaded" else None
        scene, mapping = build_usd_fixture_scene(
            stage_dir / "o5-front-garden-access.usda",
            sidecar,
            build=False,
            runtime_entities=runtime_entities,
            runtime_meshes=(
                {grass_model.asset.runtime_glb_sha256: grass_model.asset.runtime_glb}
                if grass_model is not None
                else None
            ),
            runtime_mesh_instance_batches=(grass_ids,)
            if grass_model is not None
            else (),
            surface_colours=colours,
            surface_resolver=(
                genesis_review_surface_resolver(specification, active_texture_catalog)
                if active_texture_catalog is not None
                else None
            ),
            review_uv_resolver=(
                genesis_review_uv_resolver(specification, active_texture_catalog)
                if active_texture_catalog is not None
                else None
            ),
            terrain_height_field=np.asarray(
                specification.terrain.height_samples, dtype=np.int16
            ),
            terrain_profile=specification.terrain_profile,
            terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
            terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
            terrain_position=(
                specification.terrain.origin_x_m,
                specification.terrain.origin_y_m,
                0.0,
            ),
            terrain_colour=(
                (0.20, 0.42, 0.16) if active_texture_catalog is None else None
            ),
            terrain_surface_resolver=(
                (
                    lambda gs: genesis_terrain_surface(
                        gs, specification, active_texture_catalog
                    )
                )
                if active_texture_catalog is not None
                else None
            ),
            terrain_bound_semantic_ids=O1_TERRAIN_BOUND_SURFACE_IDS.intersection(
                entry.semantic_id for entry in sidecar.entries
            ),
            visual_only=True,
            review_reference_position=o1_review_reference_position(specification),
            review_lighting=True,
        )
        typed = cast(O1ReviewScene, scene)
        try:
            cameras = {
                view_id: typed.add_camera(
                    res=resolution,
                    pos=pose[0],
                    lookat=pose[1],
                    up=pose[2],
                    fov=35.0 if "closeup" in view_id else 45.0,
                    GUI=False,
                    far=120.0,
                )
                for view_id, pose in poses.items()
            }
            build_started = perf_counter()
            build_genesis_scene(typed)
            build_duration_s += perf_counter() - build_started
            if pass_id == "shaded":
                shaded_runtime_types = {
                    semantic_id: type(entity).__name__
                    for semantic_id, entity in sorted(runtime_entities.items())
                }
                shaded_unique_runtime_entity_count = len(
                    {id(entity) for entity in runtime_entities.values()}
                )
                grass_unique_runtime_entity_count = len(
                    {id(runtime_entities[semantic_id]) for semantic_id in grass_ids}
                )
                _validate_grass_model_runtime(
                    specification, grass_model, shaded_runtime_types
                )
            typed.step()
            render_started = perf_counter()
            for view_id, camera in cameras.items():
                rgb, _, _, normal = camera.render(
                    rgb=True, normal=pass_id == "shaded", force_render=True
                )
                if rgb is None:
                    raise RuntimeError("O5_RUNTIME_REVIEW_NO_RGB")
                image_path = output_dir / f"{view_id}-{pass_id}.png"
                _save(np.asarray(rgb), image_path, view_id, pass_id)
                digests[image_path.name] = o1_digest_file(image_path)
                if pass_id == "shaded":
                    if normal is None:
                        raise RuntimeError("O5_RUNTIME_REVIEW_NO_NORMAL_PASS")
                    for name, pixels, label in (
                        ("normal", o1_normal_rgb(np.asarray(normal)), "normal"),
                        ("edge", o1_edge_rgb(np.asarray(normal)), "edge"),
                        ("world-bounds", np.asarray(rgb), "world-bounds"),
                    ):
                        path = output_dir / f"{view_id}-{name}.png"
                        _save(pixels, path, view_id, label)
                        digests[path.name] = o1_digest_file(path)
            render_duration_s += perf_counter() - render_started
        finally:
            typed.destroy()
            release_genesis_review_runtime()
    overview = output_dir / "o5-front-garden-access.png"
    overview_source = (
        output_dir / "grass-model-closeup-shaded.png"
        if grass_closeup_only
        else output_dir / "street-overview-shaded.png"
    )
    overview.write_bytes(overview_source.read_bytes())
    digests[overview.name] = o1_digest_file(overview)
    manifest = {
        "review_revision": O5_RUNTIME_REVIEW_REVISION,
        "seed": seed,
        "profile_id": profile_id,
        "scene_spec_digest": sha256(
            dumps(specification.model_dump(mode="json"), sort_keys=True).encode()
        ).hexdigest(),
        "stage_inventory_digest": sidecar.stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": tuple(poses),
        "passes": (
            ("shaded", "normal", "edge", "world-bounds")
            if grass_closeup_only
            else (
                "shaded",
                "semantic-id",
                "collision",
                "normal",
                "edge",
                "world-bounds",
            )
        ),
        "focused_grass_closeup_only": grass_closeup_only,
        "runtime_mapping": mapping,
        "semantic_colours": semantic_colours,
        "artifact_digests": digests,
        "render_materialization": {
            "entity_kind": "KINEMATIC_VISUAL",
            "collision_enabled": False,
            "mapped_entity_count": len(mapping),
            "unique_runtime_entity_count": shaded_unique_runtime_entity_count,
            "rigid_entity_count_from_context": 0,
        },
        "professional_grass_texture": _grass_texture_record(
            specification, texture_catalog
        ),
        "professional_grass_model": _grass_model_record(
            specification,
            grass_model,
            shaded_runtime_types,
            grass_unique_runtime_entity_count,
        ),
        "timings_s": {
            "build_all_passes": build_duration_s,
            "render_all_views": render_duration_s,
            "total": perf_counter() - started,
        },
        "claim_boundary": (
            "Visual geometry, transforms, materials, visibility, composition, and "
            "camera framing only. Collision, contact, support, stability, navigation, "
            "dynamics, and policy behavior are NOT_EVALUATED."
        ),
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    path = output_dir / "o5-runtime-review-manifest.json"
    path.write_text(dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _validate_grass_model_runtime(
    specification: ResidentialSceneSpec,
    grass_model: PreparedGrassModel | None,
    runtime_types: dict[str, str],
) -> None:
    grass_ids = {
        item.semantic_id
        for item in specification.objects
        if GRASS_MODEL_TAG in item.tags
    }
    if grass_model is None:
        if grass_ids & set(runtime_types):
            raise RuntimeError("O5_GRASS_MODEL_RENDERED_WITHOUT_PREPARED_ASSET")
        return
    if not grass_ids or any(
        runtime_types.get(identifier) != "KinematicEntity" for identifier in grass_ids
    ):
        raise RuntimeError("O5_GRASS_MODEL_NOT_KINEMATIC_VISUAL")


def _grass_model_record(
    specification: ResidentialSceneSpec,
    grass_model: PreparedGrassModel | None,
    runtime_types: dict[str, str],
    unique_runtime_entity_count: int,
) -> dict[str, object] | None:
    if grass_model is None:
        return None
    grass_ids = tuple(
        item.semantic_id
        for item in specification.objects
        if GRASS_MODEL_TAG in item.tags
    )
    return {
        "catalog_revision": grass_model.catalog_revision,
        "polyhaven_id": grass_model.polyhaven_id,
        "source_page": grass_model.source_page,
        "authors": grass_model.authors,
        "license_id": grass_model.license_id,
        "alpha_url": grass_model.alpha_url,
        "alpha_md5": grass_model.alpha_md5,
        "source_node_names": grass_model.source_node_names,
        "scatter_seed": grass_model.scatter_seed,
        "imported_tufts_per_tile": grass_model.tile_tuft_count,
        "instance_scale_range": (
            grass_model.instance_scale_min,
            grass_model.instance_scale_max,
        ),
        "tile_triangle_count": grass_model.asset.triangle_count,
        "lawn_model_instance_count": len(grass_ids),
        "genesis_instance_strategy": "MeshSet",
        "unique_runtime_entity_count": unique_runtime_entity_count,
        "runtime_glb_sha256": grass_model.asset.runtime_glb_sha256,
        "usd_layer_sha256": grass_model.asset.usd_layer_sha256,
        "interaction_role": InteractionRole.KINEMATIC_VISUAL.value,
        "collision_enabled": False,
        "runtime_entity_types": {
            identifier: runtime_types[identifier] for identifier in grass_ids
        },
    }


def _grass_texture_record(
    specification: ResidentialSceneSpec,
    texture_catalog: PreparedResidentialTextureCatalog | None,
) -> dict[str, object] | None:
    """Record the exact visual-only grass source without implying geometry."""
    if texture_catalog is None:
        return None
    grass = texture_catalog.for_material(SurfaceMaterial.GRASS)
    lawn = next(
        item
        for item in specification.objects
        if item.semantic_id == "garden.lawn.front"
    )
    return {
        "catalog_revision": texture_catalog.catalog_revision,
        "prepared_catalog_digest": prepared_catalog_digest(texture_catalog),
        "texture_set_id": grass.texture_set_id,
        "polyhaven_id": grass.polyhaven_id,
        "source_page": grass.source_page,
        "authors": grass.authors,
        "license_id": grass.license_id,
        "physical_size_m": grass.physical_size_m,
        "visual_size_m": grass.visual_size_m,
        "prepared_channel_sha256": {
            channel.value: grass.channel(channel).sha256 for channel in TextureChannel
        },
        "lawn_semantic_id": lawn.semantic_id,
        "lawn_interaction_role": lawn.interaction_role.value,
        "geometry_displacement": False,
        "height_effect": "VISUAL_NORMAL_ONLY",
        "additional_collision_geometry": False,
        "physical_material_and_collision_changed": False,
    }


def _poses(
    specification: ResidentialSceneSpec,
) -> dict[
    str,
    tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ],
]:
    poses = o1_camera_poses(specification)
    # O1's underside diagnostic is intentionally occluded by the native terrain.
    # It provides no O5 access evidence, so do not emit a knowingly blank frame.
    poses.pop("bottom", None)
    objects = {item.semantic_id: item for item in specification.objects}
    path = objects["terrain.entrance-path"].geometry.world_bounds
    gate = objects["access.side-gate"].geometry.world_bounds
    lawn = objects["garden.lawn.front"].geometry.world_bounds
    path_center = (
        (path.minimum.x_m + path.maximum.x_m) / 2.0,
        (path.minimum.y_m + path.maximum.y_m) / 2.0,
        (path.minimum.z_m + path.maximum.z_m) / 2.0,
    )
    gate_center = (
        (gate.minimum.x_m + gate.maximum.x_m) / 2.0,
        (gate.minimum.y_m + gate.maximum.y_m) / 2.0,
        (gate.minimum.z_m + gate.maximum.z_m) / 2.0,
    )
    poses["front-garden-access-closeup"] = (
        (path_center[0] + 8.0, path_center[1] - 12.0, path_center[2] + 4.5),
        (path_center[0] + 1.5, path_center[1] - 3.0, path_center[2] - 0.4),
        (0.0, 0.0, 1.0),
    )
    lawn_center = (
        (lawn.minimum.x_m + lawn.maximum.x_m) / 2.0,
        (lawn.minimum.y_m + lawn.maximum.y_m) / 2.0,
        lawn.maximum.z_m,
    )
    poses["grass-model-closeup"] = (
        (lawn_center[0] + 2.4, lawn_center[1] - 2.2, lawn_center[2] + 0.65),
        (lawn_center[0], lawn_center[1], lawn_center[2] + 0.08),
        (0.0, 0.0, 1.0),
    )
    poses["side-gate-closeup"] = (
        (gate_center[0], gate_center[1] - 6.0, gate_center[2] + 2.3),
        (gate_center[0], gate_center[1], gate_center[2] + 0.45),
        (0.0, 0.0, 1.0),
    )
    return poses


def _save(pixels: np.ndarray, path: Path, view_id: str, pass_id: str) -> None:
    image = Image.fromarray(pixels.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.text(
        (20, 18),
        f"Genesis runtime | O5 front garden/access | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    draw.text(
        (20, image.height - 58),
        "actual 1 m runtime reference",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    image.save(path)


def _surface_colour(material: object) -> tuple[float, float, float]:
    text = str(material)
    if "BRICK" in text:
        return (0.48, 0.22, 0.14)
    if "GRASS" in text or "SOIL" in text or "DIRT" in text:
        return (0.20, 0.42, 0.16)
    if "TARMAC" in text:
        return (0.14, 0.15, 0.16)
    if "METAL" in text:
        return (0.22, 0.25, 0.28)
    return (0.55, 0.52, 0.46)


def _semantic_colours(
    identifiers: tuple[str, ...],
) -> dict[str, tuple[float, float, float]]:
    palette = (
        (0.85, 0.18, 0.18),
        (0.15, 0.62, 0.22),
        (0.18, 0.34, 0.86),
        (0.92, 0.66, 0.10),
        (0.58, 0.20, 0.72),
    )
    return {
        identifier: palette[index % len(palette)]
        for index, identifier in enumerate(identifiers)
    }


def _collision_colour(role: InteractionRole) -> tuple[float, float, float]:
    return (
        (0.10, 0.50, 0.95)
        if role is InteractionRole.KINEMATIC_VISUAL
        else (0.95, 0.82, 0.10)
    )
