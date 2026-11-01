"""Reusable actual-Genesis portfolio renderer for incremental outdoor batches."""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
from json import dumps
from pathlib import Path
from time import perf_counter
from typing import cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D
from robot_cleaner.simulation.genesis.environment.review.front_garden_access import (
    _collision_colour,
    _semantic_colours,
    _material_colour,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    O1ReviewScene,
    o1_digest_file,
    o1_edge_rgb,
    o1_normal_rgb,
    o1_review_reference_position,
)
from robot_cleaner.simulation.genesis.environment.review.terrain_material import (
    o1_terrain_material_texture,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    release_genesis_review_runtime,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    UsdSidecar,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

CameraPose = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]


def render_outdoor_portfolio(
    specification: ResidentialSceneSpec,
    sidecar: UsdSidecar,
    openusd_stage_path: Path,
    output_dir: Path,
    *,
    review_revision: str,
    title: str,
    manifest_name: str,
    overview_name: str,
    overview_view_id: str,
    poses: dict[str, CameraPose],
    focus_ids: tuple[str, ...],
    resolution: tuple[int, int],
    error_prefix: str,
    runtime_meshes: Mapping[str, Path] | None = None,
    runtime_textures: Mapping[str, Path] | None = None,
    focus_bounds: Mapping[str, Bounds3D] | None = None,
    flat_terrain: bool = False,
    claim_limits: str | None = None,
    view_notices: Mapping[str, str] | None = None,
    pass_excluded_ids: Mapping[str, frozenset[str]] | None = None,
    terrain_bound_semantic_ids: frozenset[str] = frozenset(),
) -> Path:
    """Render shaded and diagnostic passes from the same exported runtime meshes."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError(f"{error_prefix}_RESOLUTION_TOO_SMALL")
    notices = dict(view_notices or {})
    excluded_by_pass = dict(pass_excluded_ids or {})
    unknown_notice_views = notices.keys() - poses.keys()
    if unknown_notice_views:
        unknown = ",".join(sorted(unknown_notice_views))
        raise ValueError(f"{error_prefix}_UNKNOWN_NOTICE_VIEW:{unknown}")
    started = perf_counter()
    output_dir.mkdir(parents=True, exist_ok=True)
    materials = {item.semantic_id: item.material for item in specification.objects}
    identifiers = tuple(entry.semantic_id for entry in sidecar.entries)
    geometry_digests = {
        entry.semantic_id: entry.geometry_digest for entry in sidecar.entries
    }
    compiled_focus_bounds = (
        dict(focus_bounds)
        if focus_bounds is not None
        else {
            semantic_id: next(
                item
                for item in specification.objects
                if item.semantic_id == semantic_id
            ).geometry.world_frame_bounds
            for semantic_id in focus_ids
        }
    )
    semantic_colours = _semantic_colours(identifiers)
    passes = {
        "shaded": _shaded_material_colours(geometry_digests, materials, runtime_meshes),
        "semantic-id": semantic_colours,
        "collision": {
            entry.semantic_id: _collision_colour(entry.interaction_role)
            for entry in sidecar.entries
        },
    }
    digests: dict[str, str] = {}
    mapping: dict[str, str] = {}
    runtime_types: dict[str, str] = {}
    build_duration_s = 0.0
    render_duration_s = 0.0
    release_genesis_review_runtime()
    for pass_id, colours in passes.items():
        excluded_ids = excluded_by_pass.get(pass_id, frozenset())
        runtime_entities: dict[str, RuntimeEntityProtocol] = {}
        scene, mapping = build_usd_fixture_scene(
            openusd_stage_path,
            sidecar,
            build=False,
            material_colours=colours,
            terrain_height_field=(
                np.zeros_like(
                    np.asarray(specification.terrain.height_samples, dtype=np.int16)
                )
                if flat_terrain
                else np.asarray(specification.terrain.height_samples, dtype=np.int16)
            ),
            terrain_profile=specification.terrain_profile,
            terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
            terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
            terrain_position=(
                specification.terrain.origin_x_m,
                specification.terrain.origin_y_m,
                0.0,
            ),
            terrain_colour=(0.20, 0.42, 0.16),
            terrain_diffuse_texture=(
                o1_terrain_material_texture(specification)
                if terrain_bound_semantic_ids
                else None
            ),
            terrain_bound_semantic_ids=terrain_bound_semantic_ids.intersection(
                identifiers
            ),
            runtime_entities=runtime_entities,
            visual_only=True,
            review_reference_position=o1_review_reference_position(specification),
            runtime_meshes=runtime_meshes,
            runtime_textures=runtime_textures,
            selected_semantic_ids=set(identifiers) - set(excluded_ids),
        )
        typed = cast(O1ReviewScene, scene)
        try:
            cameras = {
                view_id: typed.add_camera(
                    res=resolution,
                    pos=pose[0],
                    lookat=pose[1],
                    up=pose[2],
                    fov=_camera_fov(view_id),
                    GUI=False,
                    far=150.0,
                )
                for view_id, pose in poses.items()
            }
            build_started = perf_counter()
            build_genesis_scene(typed)
            build_duration_s += perf_counter() - build_started
            typed.step()
            runtime_types = {
                semantic_id: type(entity).__name__
                for semantic_id, entity in runtime_entities.items()
            }
            if set(runtime_types.values()) != {"KinematicEntity"}:
                raise RuntimeError(f"{error_prefix}_NON_KINEMATIC_REVIEW_ENTITY")
            render_started = perf_counter()
            for view_id, camera in cameras.items():
                rgb, _, _, normal = camera.render(
                    rgb=True, normal=pass_id == "shaded", force_render=True
                )
                if rgb is None:
                    raise RuntimeError(f"{error_prefix}_MISSING_RGB")
                rgb_array = np.asarray(rgb)
                path = output_dir / f"{view_id}-{pass_id}.png"
                _save(
                    rgb_array,
                    path,
                    title,
                    view_id,
                    pass_id,
                    notice=notices.get(view_id),
                )
                digests[path.name] = o1_digest_file(path)
                if pass_id == "shaded":
                    if normal is None:
                        raise RuntimeError(f"{error_prefix}_MISSING_NORMAL")
                    normal_array = np.asarray(normal)
                    for name, pixels in (
                        ("normal", o1_normal_rgb(normal_array)),
                        ("edge", o1_edge_rgb(normal_array)),
                    ):
                        diagnostic_path = output_dir / f"{view_id}-{name}.png"
                        _save(
                            pixels,
                            diagnostic_path,
                            title,
                            view_id,
                            name,
                            notice=notices.get(view_id),
                        )
                        digests[diagnostic_path.name] = o1_digest_file(diagnostic_path)
                    bounds_path = output_dir / f"{view_id}-world-frame-bounds.png"
                    _save_bounds(
                        rgb_array,
                        bounds_path,
                        title,
                        view_id,
                        compiled_focus_bounds,
                        notice=notices.get(view_id),
                    )
                    digests[bounds_path.name] = o1_digest_file(bounds_path)
            render_duration_s += perf_counter() - render_started
        finally:
            typed.destroy()
            release_genesis_review_runtime()
    overview = output_dir / overview_name
    overview.write_bytes((output_dir / f"{overview_view_id}-shaded.png").read_bytes())
    digests[overview.name] = o1_digest_file(overview)
    manifest = {
        "review_revision": review_revision,
        "seed": specification.seed,
        "profile_id": specification.profile_id,
        "scene_spec_digest": sha256(
            dumps(specification.model_dump(mode="json"), sort_keys=True).encode()
        ).hexdigest(),
        "openusd_stage_inventory_digest": sidecar.openusd_stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": tuple(poses),
        "passes": (
            "shaded",
            "semantic-id",
            "collision",
            "normal",
            "edge",
            "world-frame-bounds",
        ),
        "runtime_mapping": mapping,
        "runtime_entity_types": runtime_types,
        "semantic_colours": semantic_colours,
        "compiled_world_frame_bounds": {
            semantic_id: bounds.model_dump(mode="json")
            for semantic_id, bounds in compiled_focus_bounds.items()
        },
        "interaction_roles": {
            entry.semantic_id: entry.interaction_role.value for entry in sidecar.entries
        },
        "artifact_reference_digests": digests,
        "render_build": {
            "entity_type": "KINEMATIC_VISUAL",
            "collision_enabled": False,
            "mapped_entity_count": len(mapping),
            "rigid_entity_count_from_context": 0,
        },
        "timings_s": {
            "build_all_passes": build_duration_s,
            "render_all_views": render_duration_s,
            "total": perf_counter() - started,
        },
        "claim_limits": claim_limits
        or (
            "Visual geometry, transforms, materials, visibility, composition, "
            "semantic identity, and camera framing only. Collision colours show "
            "neutral declared roles; contact, support, dynamics, and policy behavior "
            "are NOT_EVALUATED by this visual-only portfolio."
        ),
        "view_notices": notices,
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    path = output_dir / manifest_name
    path.write_text(dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _camera_fov(view_id: str) -> float:
    if view_id in {"top", "bottom", "job-site-overview"}:
        return 38.0
    if "closeup" in view_id or view_id in {"front", "rear", "left", "right"}:
        return 34.0
    return 44.0


def _outdoor_material_colour(
    semantic_id: str, material: object
) -> tuple[float, float, float]:
    if ".hedge." in semantic_id or ".shrub." in semantic_id:
        return (0.07, 0.22, 0.06)
    if (
        semantic_id.endswith(".root")
        or ".trunk" in semantic_id
        or ".branch." in semantic_id
    ):
        return (0.32, 0.16, 0.07)
    if semantic_id.startswith(("tree.", "vegetation.")):
        return (0.16, 0.40, 0.12)
    return _material_colour(material)


def _shaded_material_colours(
    geometry_digests: Mapping[str, str],
    materials: Mapping[str, object],
    runtime_meshes: Mapping[str, Path] | None,
) -> dict[str, tuple[float, float, float]]:
    """Colour procedural geometry without replacing imported cutout materials."""
    imported_digests = frozenset(runtime_meshes or ())
    colours = {
        semantic_id: _outdoor_material_colour(semantic_id, materials[semantic_id])
        for semantic_id, geometry_digest in geometry_digests.items()
        if semantic_id in materials and geometry_digest not in imported_digests
    }
    colours.update(
        {
            semantic_id: _foliage_core_colour(semantic_id)
            for semantic_id in geometry_digests
            if ".foliage-core" in semantic_id
        }
    )
    return colours


def _foliage_core_colour(semantic_id: str) -> tuple[float, float, float]:
    """Vary neighbouring foliage masses so the fill reads as natural crowns."""
    palette = (
        (0.12, 0.31, 0.08),
        (0.15, 0.36, 0.10),
        (0.10, 0.28, 0.07),
    )
    try:
        index = int(semantic_id.rsplit(".", 1)[1])
    except ValueError:
        index = 1
    return palette[(index - 1) % len(palette)]


def _save(
    pixels: np.ndarray,
    path: Path,
    title: str,
    view_id: str,
    pass_id: str,
    *,
    notice: str | None = None,
) -> None:
    image = Image.fromarray(pixels.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.text(
        (20, 18),
        f"Genesis runtime | {title} | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    draw.text(
        (20, image.height - 58),
        "actual 1 m runtime reference | visual-only kinematic review",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    _draw_notice(draw, image.width, notice)
    image.save(path)


def _save_bounds(
    pixels: np.ndarray,
    path: Path,
    title: str,
    view_id: str,
    focus_bounds: Mapping[str, Bounds3D],
    *,
    notice: str | None = None,
) -> None:
    image = Image.fromarray(pixels.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.rectangle(
        (12, 10, min(image.width - 12, 760), 38 + 18 * len(focus_bounds)), fill="black"
    )
    draw.text(
        (20, 18), f"Genesis runtime | {title} | {view_id} | world-bounds", fill="white"
    )
    for index, (semantic_id, bounds) in enumerate(focus_bounds.items(), start=1):
        draw.text(
            (20, 18 + 18 * index),
            f"{semantic_id}: ({bounds.minimum.x_m:.2f}, {bounds.minimum.y_m:.2f}, {bounds.minimum.z_m:.2f}) -> "
            f"({bounds.maximum.x_m:.2f}, {bounds.maximum.y_m:.2f}, {bounds.maximum.z_m:.2f}) m",
            fill="white",
        )
    _draw_notice(draw, image.width, notice)
    image.save(path)


def _draw_notice(draw: ImageDraw.ImageDraw, width: int, notice: str | None) -> None:
    if notice is None:
        return
    draw.rectangle((12, 48, width - 12, 86), fill=(125, 24, 24))
    draw.text(
        (20, 59),
        notice,
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
