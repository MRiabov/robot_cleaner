"""Integrated O1--O9 Genesis renderer for M8 final visual review."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from time import perf_counter
from typing import cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.simulation.environment.residential_texture_catalog import (
    PreparedResidentialTextureCatalog,
    prepared_catalog_digest,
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
from robot_cleaner.simulation.openusd.front_garden_access import (
    O5_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.openusd.imported_assets import load_o8_runtime_meshes
from robot_cleaner.simulation.openusd.neighbourhood_context import (
    export_o9_neighbourhood_stage,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    O8AssetOrigin,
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

M8_FINAL_RENDER_REVISION = "m8-final-o1-o9-genesis-review-v1"
M8_FINAL_VIEW_IDS = (
    "site-overview",
    "street-context",
    "front-facade-normal",
    "front-oblique-west",
    "front-oblique-east",
    "robot-height-approach",
    "cleaning-head-facade",
    "side-access-west",
    "side-access-east",
    "backyard",
    "terrain-profile",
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
    resolution: tuple[int, int] = (1280, 720),
) -> Path:
    """Render one non-flat, fully dressed O1--O9 scene through actual Genesis."""
    if frontage_grade_deg == 0.0:
        raise ValueError("M8_FINAL_RENDER_REQUIRES_NON_FLAT_FRONTAGE_GRADE")
    if resolution[0] < 320 or resolution[1] < 240:
        raise ValueError("M8_FINAL_RENDER_RESOLUTION_TOO_SMALL")
    started = perf_counter()
    specification = materialize_o1_runtime_specification(
        seed, profile_id, frontage_grade_deg
    )
    samples = np.asarray(specification.terrain.height_samples, dtype=np.int16)
    if int(np.ptp(samples)) == 0:
        raise RuntimeError("M8_FINAL_RENDER_COMPILED_TERRAIN_IS_FLAT")
    o7_catalog = load_o7_vegetation_catalog(o7_asset_root)
    o8_catalog = load_o8_asset_catalog(
        o8_asset_root, profile=O8CatalogProfile.QUICK_PIPELINE_REVIEW
    )
    stage_dir = output_dir / "stage"
    export_started = perf_counter()
    sidecar = export_o9_neighbourhood_stage(
        specification,
        stage_dir,
        o8_asset_root=o8_asset_root,
        o7_asset_root=o7_asset_root,
    )
    export_s = perf_counter() - export_started
    stage_path = stage_dir / "o9-neighbourhood.usda"
    runtime_meshes = {
        **load_o7_runtime_meshes(o7_asset_root),
        **load_o8_runtime_meshes(
            o8_asset_root, catalog_profile=O8CatalogProfile.QUICK_PIPELINE_REVIEW
        ),
    }
    runtime_textures = load_o7_runtime_textures(o7_asset_root)
    terrain_bound_ids = (
        O1_TERRAIN_BOUND_SURFACE_IDS | O5_TERRAIN_BOUND_SURFACE_IDS
    ).intersection(entry.semantic_id for entry in sidecar.entries)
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
    poses = m8_final_camera_poses(specification)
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
        for view_id, camera in cameras.items():
            rgb, _, segmentation, normal = camera.render(
                rgb=True,
                segmentation=True,
                colorize_seg=True,
                normal=True,
                force_render=True,
            )
            if rgb is None or segmentation is None or normal is None:
                raise RuntimeError("M8_FINAL_RENDER_MISSING_CAMERA_CHANNEL")
            for pass_id, pixels in (
                ("shaded", np.asarray(rgb)),
                ("semantic-id", np.asarray(segmentation)),
                ("normal", o1_normal_rgb(np.asarray(normal))),
                ("edge", o1_edge_rgb(np.asarray(normal))),
            ):
                path = output_dir / f"{view_id}-{pass_id}.png"
                _save_pass(pixels, path, view_id, pass_id)
                digests[path.name] = o1_digest_file(path)
                if pass_id == "shaded":
                    shaded_paths.append(path)
        render_s = perf_counter() - render_started
    finally:
        typed.destroy()
        release_genesis_review_runtime()
    contact_sheet = output_dir / "m8-final-contact-sheet.png"
    _write_contact_sheet(shaded_paths, contact_sheet)
    digests[contact_sheet.name] = o1_digest_file(contact_sheet)
    overview = output_dir / "m8-final-scene.png"
    overview.write_bytes((output_dir / "site-overview-shaded.png").read_bytes())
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
        "views": M8_FINAL_VIEW_IDS,
        "passes": ("shaded", "semantic-id", "normal", "edge"),
        "camera_poses": poses,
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
            "catalog_profile": O8CatalogProfile.QUICK_PIPELINE_REVIEW.value,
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
        "claim_boundary": (
            "Near-final integrated O1--O9 visual review using the current shipped "
            "development asset locks. Visual composition is pending inspection; "
            "the QUICK_PIPELINE_REVIEW O8 catalog may contain project fixtures and "
            "is not M8 acceptance evidence. Physics/contact are not evaluated."
        ),
        "review_status": "PENDING_VISUAL_INSPECTION",
        "acceptance_status": "BLOCKED_BY_O8_REVIEW_ASSET_CATALOG",
    }
    manifest_path = output_dir / "m8-final-review-manifest.json"
    manifest_path.write_text(
        dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest_path


def m8_final_camera_poses(specification: ResidentialSceneSpec) -> dict[str, CameraPose]:
    """Derive the documented whole-site review cameras from compiled bounds."""
    bounds = tuple(item.geometry.world_bounds for item in specification.objects)
    min_x = min(item.minimum.x_m for item in bounds)
    max_x = max(item.maximum.x_m for item in bounds)
    min_y = min(item.minimum.y_m for item in bounds)
    max_z = max(item.maximum.z_m for item in bounds)
    customer = tuple(
        item.geometry.world_bounds
        for item in specification.objects
        if item.owner == "customer"
    )
    house_min_x = min(item.minimum.x_m for item in customer)
    house_max_x = max(item.maximum.x_m for item in customer)
    house_min_y = min(item.minimum.y_m for item in customer)
    house_max_y = max(item.maximum.y_m for item in customer)
    cx = (house_min_x + house_max_x) / 2.0
    cy = (house_min_y + house_max_y) / 2.0
    target = (cx, cy, 3.0)
    frontage_z = specification.terrain.height_at_m(cx, house_min_y)
    return {
        "site-overview": (
            (max_x + 16.0, min_y - 20.0, max_z + 24.0),
            target,
            (0.0, 0.0, 1.0),
        ),
        "street-context": (
            (cx, min_y - 7.0, 7.0),
            (cx, house_min_y + 4.0, 2.8),
            (0.0, 0.0, 1.0),
        ),
        "front-facade-normal": (
            (cx, house_min_y - 12.0, frontage_z + 4.0),
            (cx, house_min_y, frontage_z + 3.0),
            (0.0, 0.0, 1.0),
        ),
        "front-oblique-west": (
            (house_min_x - 10.0, house_min_y - 11.0, frontage_z + 6.5),
            target,
            (0.0, 0.0, 1.0),
        ),
        "front-oblique-east": (
            (house_max_x + 10.0, house_min_y - 11.0, frontage_z + 6.5),
            target,
            (0.0, 0.0, 1.0),
        ),
        "robot-height-approach": (
            (
                cx,
                house_min_y - 8.0,
                specification.terrain.height_at_m(cx, house_min_y - 8.0) + 1.2,
            ),
            (cx, house_min_y, frontage_z + 1.5),
            (0.0, 0.0, 1.0),
        ),
        "cleaning-head-facade": (
            (cx + 2.2, house_min_y - 3.0, frontage_z + 2.0),
            (cx + 2.2, house_min_y, frontage_z + 2.0),
            (0.0, 0.0, 1.0),
        ),
        "side-access-west": (
            (house_min_x - 5.0, cy - 3.0, frontage_z + 2.2),
            (house_min_x, cy + 4.0, frontage_z + 1.2),
            (0.0, 0.0, 1.0),
        ),
        "side-access-east": (
            (house_max_x + 5.0, cy - 3.0, frontage_z + 2.2),
            (house_max_x, cy + 4.0, frontage_z + 1.2),
            (0.0, 0.0, 1.0),
        ),
        "backyard": (
            (cx + 10.0, house_max_y + 15.0, frontage_z + 9.0),
            (cx, house_max_y + 5.0, frontage_z + 1.5),
            (0.0, 0.0, 1.0),
        ),
        "terrain-profile": ((min_x - 4.0, cy, 5.0), (max_x, cy, 1.0), (0.0, 0.0, 1.0)),
    }


def _camera_fov(view_id: str) -> float:
    if view_id == "site-overview":
        return 54.0
    if view_id in {"robot-height-approach", "cleaning-head-facade"}:
        return 58.0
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
