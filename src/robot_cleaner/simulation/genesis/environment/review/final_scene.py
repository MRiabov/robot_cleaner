"""Integrated O1--O9 Genesis renderer for M8 final visual review."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from math import radians, tan
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from time import perf_counter
from typing import cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.environment.residential.textures import (
    PreparedResidentialTextureCatalog,
    prepared_catalog_digest,
)
from robot_cleaner.simulation.genesis.environment.corpus_capture import (
    _normalize_semantic_ids,
)
from robot_cleaner.simulation.genesis.environment.residential_textures import (
    genesis_review_surface_resolver,
    genesis_review_uv_resolver,
    genesis_terrain_surface,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    O1ReviewScene,
    materialize_o1_runtime_specification,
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
from robot_cleaner.simulation.openusd.backyard_access import (
    O6_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.openusd.imported_assets import load_o8_runtime_meshes
from robot_cleaner.simulation.openusd.neighbourhood_context import (
    export_o9_neighbourhood_stage,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    O8AssetOrigin,
    O8CatalogProfile,
    load_o8_asset_catalog,
    o8_acceptance_status,
)
from robot_cleaner.simulation.openusd.vegetation import (
    load_o7_runtime_meshes,
    load_o7_runtime_textures,
)
from robot_cleaner.simulation.openusd.vegetation_assets import (
    load_o7_vegetation_catalog,
)

M8_FINAL_RENDER_REVISION = "m8-final-o1-o9-genesis-review-v4"
M8_FINAL_VIEW_IDS = (
    "lot-entry",
    "front-garden-traverse",
    "front-facade-normal",
    "front-facade-oblique",
    "cleaning-head-facade",
    "side-access-west",
    "side-access-east",
    "rear-garden-approach",
    "backyard-traverse",
    "rear-facade",
    "frontage-grade",
)

CameraPose = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]


def render_m8_final_scene(
    seed: int,
    profile_id: str,
    frontage_grade_deg: float,
    output_dir: Path,
    *,
    texture_catalog: PreparedResidentialTextureCatalog,
    o7_asset_root: Path,
    o8_asset_root: Path,
    o8_catalog_profile: O8CatalogProfile = O8CatalogProfile.M8_REVIEW,
    resolution: tuple[int, int] = (1280, 720),
    specification: ResidentialSceneSpec | None = None,
    view_ids: tuple[str, ...] | None = None,
    review_outputs: bool = True,
) -> Path:
    """Render one non-flat, fully dressed O1--O9 scene through actual Genesis."""
    if frontage_grade_deg == 0.0:
        raise ValueError("M8_FINAL_RENDER_REQUIRES_NON_FLAT_FRONTAGE_GRADE")
    if resolution[0] < 320 or resolution[1] < 240:
        raise ValueError("M8_FINAL_RENDER_RESOLUTION_TOO_SMALL")
    started = perf_counter()
    if specification is None:
        specification = materialize_o1_runtime_specification(
            seed, profile_id, frontage_grade_deg
        )
    elif (
        specification.seed != seed
        or specification.profile_id != profile_id
        or specification.terrain_profile.frontage_grade_deg != frontage_grade_deg
    ):
        raise ValueError("M8_FINAL_RENDER_SPECIFICATION_IDENTITY_MISMATCH")
    samples = np.asarray(specification.terrain.height_samples, dtype=np.int16)
    if int(np.ptp(samples)) == 0:
        raise RuntimeError("M8_FINAL_RENDER_COMPILED_TERRAIN_IS_FLAT")
    o7_catalog = load_o7_vegetation_catalog(o7_asset_root)
    o8_catalog = load_o8_asset_catalog(o8_asset_root, profile=o8_catalog_profile)
    stage_dir = output_dir / "stage"
    export_started = perf_counter()
    sidecar = export_o9_neighbourhood_stage(
        specification,
        stage_dir,
        o8_asset_root=o8_asset_root,
        o7_asset_root=o7_asset_root,
        catalog_profile=o8_catalog_profile,
    )
    export_s = perf_counter() - export_started
    stage_path = stage_dir / "o9-neighbourhood.usda"
    runtime_meshes = {
        **load_o7_runtime_meshes(o7_asset_root),
        **load_o8_runtime_meshes(o8_asset_root, catalog_profile=o8_catalog_profile),
    }
    runtime_textures = load_o7_runtime_textures(o7_asset_root)
    terrain_bound_ids = O6_TERRAIN_BOUND_SURFACE_IDS.intersection(
        entry.semantic_id for entry in sidecar.entries
    )
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    release_genesis_review_runtime()
    scene, mapping = build_usd_fixture_scene(
        stage_path,
        sidecar,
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
        terrain_bound_semantic_ids=frozenset(terrain_bound_ids),
        runtime_entities=runtime_entities,
        runtime_meshes=runtime_meshes,
        runtime_textures=runtime_textures,
        visual_only=True,
        review_reference_position=o1_review_reference_position(specification),
        review_lighting=True,
    )
    typed = cast(O1ReviewScene, scene)
    output_dir.mkdir(parents=True, exist_ok=True)
    all_poses = m8_final_camera_poses(specification)
    selected_view_ids = view_ids or M8_FINAL_VIEW_IDS
    if len(selected_view_ids) != len(set(selected_view_ids)):
        raise ValueError("M8_FINAL_RENDER_VIEW_DUPLICATE")
    unknown_views = set(selected_view_ids) - set(all_poses)
    if unknown_views:
        raise ValueError(
            "M8_FINAL_RENDER_VIEW_UNKNOWN:" + ",".join(sorted(unknown_views))
        )
    poses = {view_id: all_poses[view_id] for view_id in selected_view_ids}
    digests: dict[str, str] = {}
    build_started = perf_counter()
    try:
        cameras = {
            view_id: typed.add_camera(
                res=resolution,
                pos=pose[0],
                lookat=pose[1],
                up=pose[2],
                fov=_camera_fov(view_id),
                GUI=False,
                far=220.0,
            )
            for view_id, pose in poses.items()
        }
        build_genesis_scene(typed)
        typed.step()
        build_s = perf_counter() - build_started
        if set(type(entity).__name__ for entity in runtime_entities.values()) != {
            "KinematicEntity"
        }:
            raise RuntimeError("M8_FINAL_RENDER_NON_KINEMATIC_ENTITY")
        render_started = perf_counter()
        shaded_paths: list[Path] = []
        dataset_frames: list[dict[str, object]] = []
        for view_id, camera in cameras.items():
            rgb, depth, segmentation, normal = camera.render(
                rgb=True,
                depth=True,
                segmentation=True,
                colorize_seg=False,
                normal=True,
                force_render=True,
            )
            if any(channel is None for channel in (rgb, depth, segmentation, normal)):
                raise RuntimeError("M8_FINAL_RENDER_MISSING_CAMERA_CHANNEL")
            rgb_array = np.asarray(rgb)
            depth_array = np.asarray(depth)
            normal_array = np.asarray(normal)
            semantic_array, semantic_index = _normalize_semantic_ids(
                np.asarray(segmentation),
                _runtime_entity_semantics(runtime_entities),
                getattr(camera, "_visualizer").segmentation_idx_dict,
            )
            if review_outputs:
                for pass_id, pixels in (
                    ("shaded", rgb_array),
                    ("semantic-id", _semantic_preview(semantic_array)),
                    ("normal", o1_normal_rgb(normal_array)),
                    ("edge", o1_edge_rgb(normal_array)),
                ):
                    path = output_dir / f"{view_id}-{pass_id}.png"
                    _save_pass(pixels, path, view_id, pass_id)
                    digests[path.name] = o1_digest_file(path)
                    if pass_id == "shaded":
                        shaded_paths.append(path)
            dataset_frames.append(
                _write_dataset_frame(
                    output_dir,
                    view_id,
                    resolution,
                    poses[view_id],
                    _camera_fov(view_id),
                    rgb_array,
                    depth_array,
                    semantic_array,
                    normal_array,
                    semantic_index,
                )
            )
        render_s = perf_counter() - render_started
    finally:
        typed.destroy()
        release_genesis_review_runtime()
    if review_outputs:
        contact_sheet = output_dir / "m8-final-contact-sheet.png"
        _write_contact_sheet(shaded_paths, contact_sheet)
        digests[contact_sheet.name] = o1_digest_file(contact_sheet)
        overview = output_dir / "m8-final-scene.png"
        overview.write_bytes(shaded_paths[0].read_bytes())
        digests[overview.name] = o1_digest_file(overview)
    origins = {origin.value: 0 for origin in O8AssetOrigin}
    for asset in o8_catalog.values():
        origins[asset.origin.value] += 1
    manifest = {
        "review_revision": M8_FINAL_RENDER_REVISION,
        "seed": seed,
        "profile_id": profile_id,
        "scene_spec_digest": _digest_json(specification.model_dump(mode="json")),
        "stage_inventory_digest": sidecar.stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": selected_view_ids,
        "passes": (
            ("shaded", "semantic-id", "normal", "edge") if review_outputs else ()
        ),
        "camera_poses": poses,
        "dataset_frames": dataset_frames,
        "artifact_digests": digests,
        "terrain": {
            "frontage_grade_deg": specification.terrain_profile.frontage_grade_deg,
            "sample_min": int(samples.min()),
            "sample_max": int(samples.max()),
            "sample_relief": int(np.ptp(samples)),
            "horizontal_scale_m": specification.terrain.horizontal_scale_m,
            "vertical_scale_m": specification.terrain.vertical_scale_m,
            "native_terrain_entity_count": 1,
            "terrain_bound_region_ids": tuple(sorted(terrain_bound_ids)),
        },
        "materials": {
            "prepared_texture_catalog_digest": prepared_catalog_digest(texture_catalog),
            "catalog_revision": texture_catalog.catalog_revision,
            "channels": ("diffuse", "roughness", "normal", "displacement"),
            "geometry_displacement": False,
        },
        "vegetation": {
            "catalog_revision": o7_catalog.catalog_revision,
            "imported_variant_count": len(o7_catalog.assets),
            "runtime_mesh_count": len(load_o7_runtime_meshes(o7_asset_root)),
        },
        "ordinary_assets": {
            "catalog_profile": o8_catalog_profile.value,
            "family_count": len(o8_catalog),
            "origin_counts": origins,
        },
        "runtime": {
            "mapped_entity_count": len(mapping),
            "entity_types": {
                semantic_id: type(entity).__name__
                for semantic_id, entity in sorted(runtime_entities.items())
            },
            "visual_only": True,
            "collision_evidence": False,
        },
        "timings_s": {
            "stage_export": export_s,
            "scene_build_and_first_step": build_s,
            "all_camera_render": render_s,
            "total": perf_counter() - started,
            "peak_rss_kib": getrusage(RUSAGE_SELF).ru_maxrss,
        },
        "claim_boundary": _claim_boundary(o8_catalog_profile),
        "review_status": (
            "PENDING_VISUAL_INSPECTION" if review_outputs else "NOT_REQUESTED"
        ),
        "acceptance_status": o8_acceptance_status(o8_catalog_profile),
    }
    manifest_path = output_dir / "m8-final-review-manifest.json"
    manifest_path.write_text(
        dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest_path


def _claim_boundary(profile: O8CatalogProfile) -> str:
    dataset_boundary = (
        "Dataset frames provide calibrated static RGB/depth and separated "
        "semantic/normal truth; temporal continuity, physics/contact, task truth, "
        "and policy behavior are not evaluated."
    )
    if profile is O8CatalogProfile.M8_REVIEW:
        return (
            "Integrated O1--O9 visual-review candidate using the fail-closed "
            "M8_REVIEW ordinary-asset catalog. Visual composition remains pending "
            f"independent inspection. {dataset_boundary}"
        )
    return (
        "Development-only integrated O1--O9 visual review. The selected O8 catalog "
        f"profile {profile.value} is not M8 acceptance evidence. {dataset_boundary}"
    )


def m8_final_camera_poses(specification: ResidentialSceneSpec) -> dict[str, CameraPose]:
    """Derive lot-local cameras from robot-relevant compiled semantic geometry."""
    objects = {item.semantic_id: item for item in specification.objects}
    house = objects["house.main"].geometry.world_bounds
    rear = objects["garden.rear-ground"].geometry.world_bounds
    entrance = objects["terrain.entrance-path"].geometry.world_bounds
    cx = (house.minimum.x_m + house.maximum.x_m) / 2.0
    house_front_y = house.minimum.y_m
    frontage_z = specification.terrain.height_at_m(cx, house_front_y)
    windows = tuple(
        item.geometry.world_bounds
        for item in specification.objects
        if item.semantic_id.startswith("house.window.front.")
        and item.semantic_id.endswith(".pane")
    )
    left_windows = tuple(
        item for item in windows if (item.minimum.x_m + item.maximum.x_m) / 2.0 < cx
    )
    facade_x = (
        sum((item.minimum.x_m + item.maximum.x_m) / 2.0 for item in left_windows)
        / len(left_windows)
        if left_windows
        else cx
    )
    facade_target = (facade_x, house_front_y, frontage_z + 2.8)
    entrance_x = (entrance.minimum.x_m + entrance.maximum.x_m) / 2.0
    rear_target = (
        (rear.minimum.x_m + rear.maximum.x_m) / 2.0,
        (rear.minimum.y_m + rear.maximum.y_m) / 2.0,
        rear.minimum.z_m + 1.1,
    )
    passage_object = objects.get("access.side-passage")
    passage = (
        passage_object.geometry.world_bounds if passage_object is not None else None
    )
    passage_x = (
        (passage.minimum.x_m + passage.maximum.x_m) / 2.0
        if passage is not None
        else rear_target[0]
    )
    passage_rear_y = house.maximum.y_m + 0.7
    rear_staging_y = min(
        rear.maximum.y_m - 0.5,
        max(passage_rear_y + 0.5, rear.minimum.y_m + 0.8),
    )
    rear_route_target = (
        passage_x,
        (passage_rear_y + rear_staging_y) / 2.0,
        specification.terrain.height_at_m(
            passage_x,
            (passage_rear_y + rear_staging_y) / 2.0,
        )
        + 0.65,
    )
    rear_camera_x = passage_x + (-1.0 if passage_x >= cx else 1.0)
    rear_camera_y = min(rear.maximum.y_m - 0.4, rear_staging_y + 3.0)

    def terrain_z(x_m: float, y_m: float, offset_m: float) -> float:
        return specification.terrain.height_at_m(x_m, y_m) + offset_m

    def passage_entry(semantic_id: str, fallback_side: float) -> CameraPose:
        passage_object = objects.get(semantic_id)
        passage = (
            passage_object.geometry.world_bounds if passage_object is not None else None
        )
        x_m = (
            (passage.minimum.x_m + passage.maximum.x_m) / 2.0
            if passage is not None
            else cx
            + fallback_side * ((house.maximum.x_m - house.minimum.x_m) / 2.0 + 0.75)
        )
        passage_min_y = passage.minimum.y_m if passage is not None else house_front_y
        passage_min_z = (
            passage.minimum.z_m
            if passage is not None
            else specification.terrain.height_at_m(x_m, house_front_y)
        )
        return (
            (
                x_m,
                passage_min_y - 5.0,
                terrain_z(x_m, passage_min_y - 5.0, 1.25),
            ),
            (x_m, passage_min_y + 1.2, passage_min_z + 1.0),
            (0.0, 0.0, 1.0),
        )

    return {
        "lot-entry": (
            (
                entrance_x,
                entrance.minimum.y_m - 1.0,
                terrain_z(entrance_x, entrance.minimum.y_m - 1.0, 1.25),
            ),
            (entrance_x, entrance.maximum.y_m, frontage_z + 1.35),
            (0.0, 0.0, 1.0),
        ),
        "front-garden-traverse": (
            (entrance_x, 2.0, terrain_z(entrance_x, 2.0, 1.2)),
            (entrance_x, house_front_y, frontage_z + 1.3),
            (0.0, 0.0, 1.0),
        ),
        "front-facade-normal": (
            (
                facade_x,
                house_front_y - 5.2,
                terrain_z(facade_x, house_front_y - 5.2, 1.8),
            ),
            facade_target,
            (0.0, 0.0, 1.0),
        ),
        "front-facade-oblique": (
            (
                house.minimum.x_m - 1.5,
                house_front_y - 4.2,
                terrain_z(house.minimum.x_m - 1.5, house_front_y - 4.2, 1.65),
            ),
            facade_target,
            (0.0, 0.0, 1.0),
        ),
        "cleaning-head-facade": (
            (facade_x, house_front_y - 1.4, frontage_z + 2.15),
            (facade_x, house_front_y, frontage_z + 2.15),
            (0.0, 0.0, 1.0),
        ),
        "side-access-west": passage_entry("access.side-passage.secondary", -1.0),
        "side-access-east": passage_entry("access.side-passage", 1.0),
        "rear-garden-approach": (
            (
                rear_camera_x,
                rear_camera_y,
                min(
                    3.8,
                    terrain_z(
                        rear_camera_x,
                        rear_camera_y,
                        2.6,
                    ),
                ),
            ),
            rear_route_target,
            (0.0, 0.0, 1.0),
        ),
        "backyard-traverse": (
            (
                rear_target[0] + 3.0,
                rear_target[1] + 1.5,
                terrain_z(rear_target[0] + 3.0, rear_target[1] + 1.5, 1.25),
            ),
            (rear_target[0], rear.minimum.y_m, rear.minimum.z_m + 1.4),
            (0.0, 0.0, 1.0),
        ),
        "rear-facade": (
            (
                rear_target[0],
                rear.minimum.y_m + 3.2,
                terrain_z(rear_target[0], rear.minimum.y_m + 3.2, 1.8),
            ),
            (cx, house.maximum.y_m, house.minimum.z_m + 2.5),
            (0.0, 0.0, 1.0),
        ),
        "frontage-grade": (
            (
                entrance.maximum.x_m + 2.0,
                entrance.minimum.y_m,
                terrain_z(entrance.maximum.x_m + 2.0, entrance.minimum.y_m, 1.25),
            ),
            (entrance_x, entrance.maximum.y_m, frontage_z + 0.35),
            (0.0, 0.0, 1.0),
        ),
    }


def _camera_fov(view_id: str) -> float:
    if view_id in {"lot-entry", "front-garden-traverse", "rear-garden-approach"}:
        return 58.0
    if view_id == "cleaning-head-facade":
        return 62.0
    return 46.0


def _save_pass(pixels: np.ndarray, path: Path, view_id: str, pass_id: str) -> None:
    image = Image.fromarray(pixels.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.text(
        (18, 16),
        f"M8 O1-O9 | {view_id} | {pass_id}",
        fill="white",
        stroke_width=2,
        stroke_fill="black",
    )
    image.save(path)


def _write_dataset_frame(
    output_dir: Path,
    view_id: str,
    resolution: tuple[int, int],
    pose: CameraPose,
    vertical_fov_deg: float,
    rgb: np.ndarray,
    depth: np.ndarray,
    semantic: np.ndarray,
    normal: np.ndarray,
    semantic_index: dict[int, str],
) -> dict[str, object]:
    frame_dir = output_dir / "dataset" / view_id
    paths = {
        "rgb": frame_dir / "policy" / "rgb.png",
        "depth": frame_dir / "policy" / "depth.npy",
        "semantic": frame_dir / "training-truth" / "semantic.npy",
        "normal": frame_dir / "training-truth" / "normal.npy",
    }
    paths["rgb"].parent.mkdir(parents=True, exist_ok=True)
    paths["semantic"].parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb.astype(np.uint8, copy=False)).save(paths["rgb"])
    for channel, array in (
        ("depth", depth),
        ("semantic", semantic),
        ("normal", normal),
    ):
        np.save(paths[channel], array, allow_pickle=False)
    focal = resolution[1] / (2.0 * tan(radians(vertical_fov_deg) / 2.0))
    return {
        "camera_id": view_id,
        "resolution_px": resolution,
        "site_position_m": pose[0],
        "site_lookat_m": pose[1],
        "site_up": pose[2],
        "vertical_fov_deg": vertical_fov_deg,
        "focal_length_px": (focal, focal),
        "principal_point_px": (
            (resolution[0] - 1) / 2.0,
            (resolution[1] - 1) / 2.0,
        ),
        "near_plane_m": 0.05,
        "far_plane_m": 220.0,
        "semantic_granularity": "STABLE_RUNTIME_SEMANTIC_ID",
        "semantic_index": semantic_index,
        "visible_semantic_labels": tuple(
            sorted(
                semantic_index[int(value)]
                for value in np.unique(semantic)
                if int(value) >= 0
            )
        ),
        "artifacts": {
            channel: {
                "relative_path": path.relative_to(output_dir).as_posix(),
                "digest": o1_digest_file(path),
            }
            for channel, path in paths.items()
        },
    }


def _runtime_entity_semantics(
    runtime_entities: dict[str, RuntimeEntityProtocol],
) -> dict[int, str]:
    labels_by_entity: dict[int, list[str]] = {}
    entities: dict[int, RuntimeEntityProtocol] = {}
    for semantic_id, entity in sorted(runtime_entities.items()):
        entity_index = int(getattr(entity, "idx"))
        labels_by_entity.setdefault(entity_index, []).append(semantic_id)
        entities[entity_index] = entity
    semantics: dict[int, str] = {}
    for entity_index, labels in labels_by_entity.items():
        runtime_name = str(getattr(entities[entity_index], "name", ""))
        semantics[entity_index] = (
            runtime_name if runtime_name in labels else sorted(labels)[0]
        )
    return semantics


def _semantic_preview(semantic: np.ndarray) -> np.ndarray:
    values = semantic.astype(np.int64, copy=False)
    output = np.zeros((*values.shape[:2], 3), dtype=np.uint8)
    visible = values >= 0
    output[..., 0][visible] = (values[visible] * 73 + 41) % 255
    output[..., 1][visible] = (values[visible] * 151 + 83) % 255
    output[..., 2][visible] = (values[visible] * 199 + 127) % 255
    return output


def _write_contact_sheet(paths: list[Path], output_path: Path) -> None:
    images = [Image.open(path).convert("RGB") for path in paths]
    thumb_width = 480
    thumb_height = 270
    columns = 2
    rows = (len(images) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * thumb_width, rows * thumb_height), "black")
    for index, image in enumerate(images):
        image.thumbnail((thumb_width, thumb_height))
        sheet.paste(
            image, ((index % columns) * thumb_width, (index // columns) * thumb_height)
        )
    sheet.save(output_path)


def _digest_json(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
