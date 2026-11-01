"""Actual Genesis-camera review artifacts for O3 door and window assemblies."""

from __future__ import annotations

from hashlib import sha256
from importlib.metadata import version
from json import dumps
from os import environ
from pathlib import Path
from typing import Any, cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D, Vec3
from robot_cleaner.simulation.genesis.environment.review.building_structure import (
    O2_RUNTIME_VIEW_IDS,
    HouseReviewScene,
    house_camera_poses,
    house_collision_colour,
    house_edge_rgb,
    house_material_colour,
    house_normal_rgb,
    house_review_reference_position,
)
from robot_cleaner.simulation.genesis.environment.soiling_texture import (
    FILM_BOTTOM_OPACITY_FRACTION,
    FILM_OPACITY_BY_CLASS,
    FILM_PATTERN_CONTRAST,
    FILM_TEXTURE_SCALE,
    FILM_TOP_ACCUMULATION_POWER,
    FILM_UNIFORM_FLOOR,
    SOILING_OPACITY_PATH,
    film_opacity_textures,
    opacity_after_removed_instances,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.infrastructure.openusd.opening_assemblies import (
    export_o3_doors_windows_openusd_stage,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.openings.models import PaneSoilingClass
from robot_cleaner.simulation.scene.features.openings.soiling import (
    FILM_INSTANCE_COUNT,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec, SceneObject

O3_RUNTIME_REVIEW_REVISION = "m8-o3-runtime-review-v3"
O3_CAMERA_REVISION = "m8-o3-assembly-cameras-v3"
O3_RUNTIME_VIEW_IDS = (
    *O2_RUNTIME_VIEW_IDS,
    "window-closeup",
    "door-closeup",
    "rear-door-closeup",
    "side-door-closeup",
    "integrated-bay-closeup",
    "porch-closeup",
    "soiling-light-film",
    "soiling-moderate-film",
    "soiling-heavy-film",
    "soiling-adhered-spot",
)
_PARTIAL_COMPLETED_PASSES = 2
_TOTAL_CLEANING_PASSES = 5
_PARTIAL_REMOVED_INSTANCES = 4
_HIDDEN_ENTITY_POSITION = (1000.0, 1000.0, -50.0)


def render_o3_doors_windows(seed: int, profile_id: str, output_dir: Path) -> Path:
    """Render the O3 in-scene overview and complete diagnostic portfolio."""
    render_o3_doors_windows_review(seed, profile_id, output_dir)
    return output_dir / "o3-doors-windows.png"


def render_o3_doors_windows_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render the actual compiled O3 USD meshes in neutral and diagnostic passes."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O3_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    specification = ResidentialSceneGenerator().generate(seed, profile_id)
    by_id = {item.semantic_id: item for item in specification.objects}
    required_review_ids = {
        "house.bay.front.pane",
        "house.bay.front.lower.frame.west",
        "house.bay.front.lower.frame.east",
        "house.bay.front.lower.frame.sill",
        "house.bay.side.west.pane",
        "house.bay.side.east.pane",
        "house.bay.foundation",
        "house.bay.roof",
        "house.porch.canopy",
        "house.porch.column.west",
        "house.porch.column.east",
    }
    if missing := required_review_ids - set(by_id):
        raise ValueError(f"O3_RUNTIME_REVIEW_MISSING_FORMS:{','.join(sorted(missing))}")
    openusd_stage_dir = output_dir / "openusd-stage"
    sidecar = export_o3_doors_windows_openusd_stage(specification, openusd_stage_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    passes = {
        "shaded": {
            entry.semantic_id: _o3_material_colour(
                next(
                    item
                    for item in specification.objects
                    if item.semantic_id == entry.semantic_id
                )
            )
            for entry in sidecar.entries
        },
        "collision": {
            entry.semantic_id: house_collision_colour(entry.interaction_role)
            for entry in sidecar.entries
        },
    }
    artifact_reference_digests: dict[str, str] = {}
    runtime_mapping: dict[str, str] = {}
    opacity_textures = film_opacity_textures(specification)
    opacity_variants = _film_opacity_variants(opacity_textures)
    poses = {
        **house_camera_poses(specification),
        "window-closeup": _front_elevation_closeup_pose(
            by_id["house.window.front.left.pane"].geometry.world_frame_bounds,
            outward_xy=(0.0, -1.0),
            distance_m=4.8,
        ),
        "door-closeup": _front_elevation_closeup_pose(
            by_id["house.door.front"].geometry.world_frame_bounds,
            outward_xy=(0.0, -1.0),
            distance_m=5.4,
        ),
        "rear-door-closeup": _front_elevation_closeup_pose(
            by_id["house.door.rear"].geometry.world_frame_bounds,
            outward_xy=(0.0, 1.0),
            # The fixed O3 fixture owns a rear extension. This camera is
            # deliberately inside that visual-only volume so the house/extension
            # interface cannot hide the actual rear-door aperture.
            distance_m=1.35,
        ),
        "side-door-closeup": _front_elevation_closeup_pose(
            by_id["house.door.side.east"].geometry.world_frame_bounds,
            outward_xy=(1.0, 0.0),
            distance_m=5.4,
        ),
        "integrated-bay-closeup": _front_elevation_closeup_pose(
            _combined_bounds(
                tuple(
                    by_id[identifier].geometry.world_frame_bounds
                    for identifier in required_review_ids
                    if identifier.startswith("house.bay.")
                )
            ),
            outward_xy=(0.0, -1.0),
            distance_m=6.4,
            target_z_m=1.35,
        ),
        "porch-closeup": _front_elevation_closeup_pose(
            _combined_bounds(
                tuple(
                    by_id[identifier].geometry.world_frame_bounds
                    for identifier in required_review_ids
                    if identifier.startswith("house.porch.")
                )
            ),
            outward_xy=(0.0, -1.0),
            distance_m=6.2,
            target_z_m=1.35,
        ),
        **_soiling_camera_poses(specification, by_id),
    }
    for pass_id, colours in passes.items():
        runtime_entities: dict[str, RuntimeEntityProtocol] = {}
        scene, mapping = build_usd_fixture_scene(
            openusd_stage_dir / "o3-doors-windows.usda",
            sidecar,
            build=False,
            material_colours=colours,
            material_opacity_textures=(
                opacity_textures if pass_id == "shaded" else None
            ),
            material_opacity_texture_variants=(
                opacity_variants if pass_id == "shaded" else None
            ),
            runtime_entities=runtime_entities,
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
            # Collision is a semantic colour pass here, not a contact measurement.
            visual_only=True,
            review_reference_position=house_review_reference_position(specification),
            review_lighting=True,
        )
        runtime_mapping = mapping
        typed = cast(HouseReviewScene, scene)
        try:
            cameras = {
                view_id: typed.add_camera(
                    res=resolution,
                    pos=pose[0],
                    lookat=pose[1],
                    up=pose[2],
                    fov=(
                        90.0
                        if view_id == "rear-door-closeup"
                        else 42.0
                        if "closeup" not in view_id
                        else 25.0
                    ),
                    GUI=False,
                    far=120.0,
                )
                for view_id, pose in poses.items()
            }
            build_genesis_scene(typed)
            typed.step()
            for view_id, camera in cameras.items():
                rgb, _, segmentation, normal = camera.render(
                    rgb=True,
                    segmentation=pass_id == "shaded",
                    colorize_seg=pass_id == "shaded",
                    normal=pass_id == "shaded",
                    force_render=True,
                )
                if rgb is None:
                    raise RuntimeError("O3_RUNTIME_REVIEW_NO_RGB")
                image_path = output_dir / f"{view_id}-{pass_id}.png"
                _save_runtime_pass(
                    np.asarray(rgb), image_path, view_id, pass_id, mapping
                )
                artifact_reference_digests[image_path.name] = _digest_file(image_path)
                if pass_id == "shaded":
                    if normal is None:
                        raise RuntimeError("O3_RUNTIME_REVIEW_NO_NORMAL_PASS")
                    if segmentation is None:
                        raise RuntimeError("O3_RUNTIME_REVIEW_NO_SEMANTIC_PASS")
                    semantic_path = output_dir / f"{view_id}-semantic-id.png"
                    _save_runtime_pass(
                        np.asarray(segmentation),
                        semantic_path,
                        view_id,
                        "semantic-id",
                        mapping,
                    )
                    artifact_reference_digests[semantic_path.name] = _digest_file(
                        semantic_path
                    )
                    normal_path = output_dir / f"{view_id}-normal.png"
                    _save_runtime_pass(
                        house_normal_rgb(np.asarray(normal)),
                        normal_path,
                        view_id,
                        "normal",
                        mapping,
                    )
                    artifact_reference_digests[normal_path.name] = _digest_file(
                        normal_path
                    )
                    edge_path = output_dir / f"{view_id}-edge.png"
                    _save_runtime_pass(
                        house_edge_rgb(np.asarray(normal)),
                        edge_path,
                        view_id,
                        "edge",
                        mapping,
                    )
                    artifact_reference_digests[edge_path.name] = _digest_file(edge_path)
            if pass_id == "shaded":
                _render_soiling_progress_views(
                    typed,
                    cameras,
                    specification,
                    runtime_entities,
                    mapping,
                    output_dir,
                    artifact_reference_digests,
                )
        finally:
            typed.destroy()
    overview = output_dir / "o3-doors-windows.png"
    overview.write_bytes(
        (output_dir / "perspective-north-east-shaded.png").read_bytes()
    )
    artifact_reference_digests[overview.name] = _digest_file(overview)
    (output_dir / "o3-doors-windows-mapping.json").write_text(
        dumps(runtime_mapping, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    manifest = {
        "review_revision": O3_RUNTIME_REVIEW_REVISION,
        "camera_revision": O3_CAMERA_REVISION,
        "preview_mode": "FAST_KINEMATIC_VISUAL",
        "operability_claim": "NOT_EVALUATED_O4_SIDE_HUNG_SECTIONS_REQUIRED",
        "claim_limits": (
            "Geometry, transforms, materials, visibility, composition and camera "
            "framing only; collision colours are semantic diagnostics and do not "
            "prove contact, support, dynamics, navigation or policy behavior."
        ),
        "genesis_version": version("genesis-world"),
        "renderer_backend": environ.get("PYOPENGL_PLATFORM", "unspecified"),
        "seed": seed,
        "profile_id": profile_id,
        "scene_spec_digest": _scene_spec_digest(specification),
        "openusd_stage_inventory_digest": sidecar.openusd_stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": O3_RUNTIME_VIEW_IDS,
        "passes": ("shaded", "semantic-id", "collision", "normal", "edge"),
        "runtime_mapping": runtime_mapping,
        "pane_surface_count": len(specification.pane_surfaces),
        "target_pane_count": len(specification.job_specification.target_pane_ids),
        "target_window_ids": sorted(
            {surface.window_id for surface in specification.pane_surfaces}
        ),
        "approach_window_ids": sorted(
            {pose.window_id for pose in specification.approach_poses}
        ),
        "required_review_ids": sorted(required_review_ids),
        "pane_soiling": [
            item.model_dump(mode="json") for item in specification.pane_soiling
        ],
        "soiling_texture": {
            "asset_id": "ambientcg-fingerprints009",
            "source": "https://ambientcg.com/view?id=Fingerprints009",
            "license": "CC0-1.0",
            "sha256": _digest_file(SOILING_OPACITY_PATH),
            "film_opacity_by_class": {
                key.value: value for key, value in FILM_OPACITY_BY_CLASS.items()
            },
            "vertical_accumulation": {
                "top_fraction": 1.0,
                "bottom_fraction": FILM_BOTTOM_OPACITY_FRACTION,
                "falloff_power": FILM_TOP_ACCUMULATION_POWER,
                "direction": "PANE_LOCAL_TOP_TO_BOTTOM",
            },
            "texture_instances_per_pane": FILM_INSTANCE_COUNT,
            "source_scale_divisor": FILM_TEXTURE_SCALE,
            "uniform_floor": FILM_UNIFORM_FLOOR,
            "pattern_contrast": FILM_PATTERN_CONTRAST,
        },
        "soiling_progress_views": {
            "partial_completed_passes": _PARTIAL_COMPLETED_PASSES,
            "total_passes": _TOTAL_CLEANING_PASSES,
            "partial_removed_instances": _PARTIAL_REMOVED_INSTANCES,
            "instances_per_pane": FILM_INSTANCE_COUNT,
            "removal_granularity": "INDIVIDUAL_TEXTURE_INSTANCE",
            "removal_order": "PANE_LOCAL_LEFT_TO_RIGHT_TEXTURE_INSTANCES",
        },
        "semantic_colours": "GENESIS_COLORIZED_SEGMENTATION",
        "artifact_reference_digests": artifact_reference_digests,
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    manifest_path = output_dir / "o3-runtime-review-manifest.json"
    manifest_path.write_text(
        dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest_path


def _front_elevation_closeup_pose(
    bounds: Bounds3D,
    *,
    outward_xy: tuple[float, float],
    distance_m: float,
    target_z_m: float | None = None,
) -> tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]:
    center_x_m = (bounds.minimum.x_m + bounds.maximum.x_m) / 2.0
    center_y_m = (bounds.minimum.y_m + bounds.maximum.y_m) / 2.0
    center_z_m = (
        target_z_m
        if target_z_m is not None
        else (bounds.minimum.z_m + bounds.maximum.z_m) / 2.0
    )
    return (
        (
            center_x_m + outward_xy[0] * distance_m,
            center_y_m + outward_xy[1] * distance_m,
            center_z_m + 0.15,
        ),
        (center_x_m, center_y_m, center_z_m),
        (0.0, 0.0, 1.0),
    )


def _combined_bounds(bounds: tuple[Bounds3D, ...]) -> Bounds3D:
    if not bounds:
        raise ValueError("O3_RUNTIME_REVIEW_EMPTY_BOUNDS")
    return Bounds3D(
        minimum=Vec3(
            x_m=min(item.minimum.x_m for item in bounds),
            y_m=min(item.minimum.y_m for item in bounds),
            z_m=min(item.minimum.z_m for item in bounds),
        ),
        maximum=Vec3(
            x_m=max(item.maximum.x_m for item in bounds),
            y_m=max(item.maximum.y_m for item in bounds),
            z_m=max(item.maximum.z_m for item in bounds),
        ),
    )


def _film_opacity_variants(
    opacity_textures: dict[str, tuple[np.ndarray, float]],
) -> dict[str, tuple[tuple[str, np.ndarray, float], ...]]:
    """Prepare one continuous partial-clean mask for each film entity."""
    return {
        visual_id: (
            (
                _partial_variant_id(visual_id),
                opacity_after_removed_instances(
                    mask, completed_instances=_PARTIAL_REMOVED_INSTANCES
                ),
                opacity,
            ),
        )
        for visual_id, (mask, opacity) in opacity_textures.items()
    }


def _render_soiling_progress_views(
    scene: HouseReviewScene,
    cameras: dict[str, Any],
    specification: ResidentialSceneSpec,
    runtime_entities: dict[str, RuntimeEntityProtocol],
    mapping: dict[str, str],
    output_dir: Path,
    artifact_reference_digests: dict[str, str],
) -> None:
    """Show repeatable film removal after partial and complete pass sets."""
    for soiling_class in FILM_OPACITY_BY_CLASS:
        view_id = f"soiling-{soiling_class.value.lower().replace('_', '-')}"
        assignments = tuple(
            item
            for item in specification.pane_soiling
            if item.soiling_class is soiling_class
        )
        for label, completed_passes in (
            ("partial", _PARTIAL_COMPLETED_PASSES),
            ("complete", _TOTAL_CLEANING_PASSES),
        ):
            objects_by_id = {item.semantic_id: item for item in specification.objects}
            for assignment in assignments:
                visual_id = assignment.visual_scene_object_ids[0]
                geometry = objects_by_id[visual_id].geometry
                if not isinstance(geometry, BoxGeometry):
                    raise ValueError(f"O3_SOILING_FILM_BOX_REQUIRED:{visual_id}")
                variant = runtime_entities[_partial_variant_id(visual_id)]
                if completed_passes == _PARTIAL_COMPLETED_PASSES:
                    runtime_entities[visual_id].set_pos(
                        _HIDDEN_ENTITY_POSITION, zero_velocity=True, relative=False
                    )
                    variant.set_pos(
                        (
                            geometry.center_x_m,
                            geometry.center_y_m,
                            geometry.center_z_m,
                        ),
                        zero_velocity=True,
                        relative=False,
                    )
                else:
                    variant.set_pos(
                        _HIDDEN_ENTITY_POSITION, zero_velocity=True, relative=False
                    )
            scene.step()
            rgb, _, _, _ = cameras[view_id].render(rgb=True, force_render=True)
            if rgb is None:
                raise RuntimeError("O3_SOILING_PROGRESS_REVIEW_NO_RGB")
            path = output_dir / f"{view_id}-{label}-shaded.png"
            _save_runtime_pass(
                np.asarray(rgb), path, f"{view_id}-{label}", "shaded", mapping
            )
            artifact_reference_digests[path.name] = _digest_file(path)


def _partial_variant_id(visual_id: str) -> str:
    return f"{visual_id}.opacity-variant.partial"


def _soiling_camera_poses(
    specification: ResidentialSceneSpec, by_id: dict[str, SceneObject]
) -> dict[
    str,
    tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ],
]:
    """Frame one complete dirty window for each generated job condition quota."""
    poses = {}
    for soiling_class in PaneSoilingClass:
        assignments = tuple(
            item
            for item in specification.pane_soiling
            if item.soiling_class is soiling_class
        )
        window_ids = {item.window_id for item in assignments}
        if len(window_ids) != 1:
            raise ValueError(f"O3_SOILING_WINDOW_STRATUM_INVALID:{soiling_class.value}")
        window_id = window_ids.pop()
        bounds = _combined_bounds(
            tuple(
                by_id[visual_id].geometry.world_frame_bounds
                for item in assignments
                for visual_id in item.visual_scene_object_ids
            )
        )
        poses[f"soiling-{soiling_class.value.lower().replace('_', '-')}"] = (
            _front_elevation_closeup_pose(
                bounds,
                outward_xy=_window_outward_xy(window_id),
                distance_m=4.0,
            )
        )
    return poses


def _window_outward_xy(window_id: str) -> tuple[float, float]:
    if ".front." in f"{window_id}.":
        return (0.0, -1.0)
    if ".rear." in f"{window_id}.":
        return (0.0, 1.0)
    if ".side.east." in f"{window_id}.":
        return (1.0, 0.0)
    if ".side.west." in f"{window_id}.":
        return (-1.0, 0.0)
    raise ValueError(f"O3_SOILING_WINDOW_FACADE_INVALID:{window_id}")


def _save_runtime_pass(
    image: np.ndarray, path: Path, view_id: str, pass_id: str, mapping: dict[str, str]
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
        f"Genesis runtime | O3 door/window | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    if pass_id in {"semantic-id", "collision"}:
        draw.text(
            (20, 38),
            f"runtime IDs: {len(mapping)} mapped; see o3-doors-windows-mapping.json",
            fill="white",
            stroke_width=1,
            stroke_fill="black",
        )
    # These review artifacts are pixel measurements, so PNG remains lossless.  The
    # lower compression effort avoids spending more CI time encoding 61 large
    # images than Genesis spends rendering them.
    rendered.save(path, compress_level=1)


def _o3_material_colour(item: SceneObject) -> tuple[float, float, float]:
    """Use readable low-resolution glass and frame materials for O3 inspection."""
    soiling_colours = {
        "pane-soiling-light_film": (0.55, 0.50, 0.36),
        "pane-soiling-moderate_film": (0.44, 0.36, 0.22),
        "pane-soiling-heavy_film": (0.31, 0.24, 0.13),
        "pane-soiling-adhered_spot": (0.20, 0.16, 0.09),
    }
    for tag, colour in soiling_colours.items():
        if tag in item.tags:
            return colour
    material = item.material
    if material is MountingSurfaceMaterial.GLASS:
        return (0.16, 0.42, 0.58)
    if material is MountingSurfaceMaterial.UPVC:
        return (0.82, 0.84, 0.83)
    if material is MountingSurfaceMaterial.TIMBER:
        return (0.32, 0.16, 0.08)
    if material is MountingSurfaceMaterial.STONE:
        return (0.58, 0.55, 0.49)
    return house_material_colour(material)


def _digest_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _scene_spec_digest(specification: ResidentialSceneSpec) -> str:
    return sha256(
        dumps(
            specification.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()
