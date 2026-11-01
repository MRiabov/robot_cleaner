"""Actual Genesis review of O6 side, rear, and backyard assemblies."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from time import perf_counter
from typing import cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.simulation.genesis.environment.review.front_garden_access import (
    _material_colour,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    O1ReviewScene,
    build_o1_runtime_scene_specification,
    o1_digest_file,
    o1_edge_rgb,
    o1_normal_rgb,
    o1_review_reference_position,
)
from robot_cleaner.simulation.genesis.geometry.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.genesis.runtime.adapter import (
    release_genesis_review_runtime,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.infrastructure.openusd.backyard_access import (
    export_o6_backyard_access_openusd_stage,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

O6_RUNTIME_REVIEW_REVISION = "m8-o6-runtime-review-v3"
O6_RUNTIME_VIEW_IDS = (
    "job-site-overview",
    "side-access",
    "side-access-west-entry",
    "side-access-east-entry",
    "backyard-oblique",
    "rear-elevation",
    "robot-height",
    "overhead",
)


def render_o6_backyard_access_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render O6's real USD meshes as visual-only Genesis entities."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O6_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    started = perf_counter()
    specification = build_o1_runtime_scene_specification(seed, profile_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    openusd_stage_dir = output_dir / "openusd-stage"
    sidecar = export_o6_backyard_access_openusd_stage(specification, openusd_stage_dir)
    materials = {item.semantic_id: item.material for item in specification.objects}
    colours = {
        entry.semantic_id: _o6_material_colour(
            entry.semantic_id, materials[entry.semantic_id]
        )
        for entry in sidecar.entries
    }
    poses = _poses(specification)
    digests: dict[str, str] = {}
    release_genesis_review_runtime()
    scene, mapping = build_usd_fixture_scene(
        openusd_stage_dir / "o6-backyard-access.usda",
        sidecar,
        build=False,
        material_colours=colours,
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
        terrain_colour=(0.20, 0.42, 0.16),
        visual_only=True,
        review_reference_position=o1_review_reference_position(specification),
    )
    typed = cast(O1ReviewScene, scene)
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
                far=140.0,
            )
            for view_id, pose in poses.items()
        }
        build_genesis_scene(typed)
        build_duration_s = perf_counter() - build_started
        typed.step()
        render_started = perf_counter()
        for view_id, camera in cameras.items():
            rgb, _, _, normal = camera.render(rgb=True, normal=True, force_render=True)
            if rgb is None or normal is None:
                raise RuntimeError("O6_RUNTIME_REVIEW_MISSING_RENDER_PASS")
            for pass_id, pixels in (
                ("shaded", np.asarray(rgb)),
                ("normal", o1_normal_rgb(np.asarray(normal))),
                ("edge", o1_edge_rgb(np.asarray(normal))),
            ):
                path = output_dir / f"{view_id}-{pass_id}.png"
                _save(pixels, path, view_id, pass_id)
                digests[path.name] = o1_digest_file(path)
        render_duration_s = perf_counter() - render_started
    finally:
        typed.destroy()
        release_genesis_review_runtime()
    overview = output_dir / "o6-backyard-access.png"
    overview.write_bytes((output_dir / "backyard-oblique-shaded.png").read_bytes())
    digests[overview.name] = o1_digest_file(overview)
    manifest = {
        "review_revision": O6_RUNTIME_REVIEW_REVISION,
        "seed": seed,
        "profile_id": profile_id,
        "scene_spec_digest": sha256(
            dumps(specification.model_dump(mode="json"), sort_keys=True).encode()
        ).hexdigest(),
        "openusd_stage_inventory_digest": sidecar.openusd_stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": tuple(poses),
        "passes": ("shaded", "normal", "edge"),
        "runtime_mapping": mapping,
        "artifact_reference_digests": digests,
        "render_build": {
            "entity_type": "KINEMATIC_VISUAL",
            "collision_enabled": False,
            "mapped_entity_count": len(mapping),
            "rigid_entity_count_from_context": 0,
        },
        "timings_s": {
            "build": build_duration_s,
            "render_all_views": render_duration_s,
            "total": perf_counter() - started,
        },
        "claim_limits": (
            "Visual geometry, transforms, materials, visibility, composition, and "
            "camera framing only. Collision, contact, support, stability, navigation, "
            "dynamics, and policy behavior are NOT_EVALUATED."
        ),
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    path = output_dir / "o6-runtime-review-manifest.json"
    path.write_text(dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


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
    by_id = {item.semantic_id: item for item in specification.objects}
    house = by_id["house.main"].geometry.world_frame_bounds
    passage = by_id["access.side-passage"].geometry.world_frame_bounds
    rear = by_id["garden.rear-ground"].geometry.world_frame_bounds
    target = (
        (rear.minimum.x_m + rear.maximum.x_m) / 2.0,
        (rear.minimum.y_m + rear.maximum.y_m) / 2.0,
        1.1,
    )
    passage_target = (
        (passage.minimum.x_m + passage.maximum.x_m) / 2.0,
        (passage.minimum.y_m + passage.maximum.y_m) / 2.0,
        0.9,
    )
    passage_width_m = passage.maximum.x_m - passage.minimum.x_m
    plan_x_m = passage_target[0]
    side_access_up = (0.0, 1.0, 0.0)
    if passage_width_m < 0.20:
        # A blocked-strip proxy lies almost exactly on its edge wall.  Do
        # not place the camera inside that wall or the flush house.  Use a high
        # exterior oblique so their adjacency remains visible without relying
        # on Genesis's singular straight-down camera orientation.
        house_center_x_m = (house.minimum.x_m + house.maximum.x_m) / 2.0
        house_direction = 1.0 if house_center_x_m > plan_x_m else -1.0
        side_access_camera = (
            passage_target[0] - house_direction * 2.5,
            passage.minimum.y_m - 4.0,
            passage.minimum.z_m + 3.4,
        )
        side_access_target = (
            passage_target[0],
            passage.minimum.y_m + 0.75,
            passage.minimum.z_m + 1.0,
        )
        side_access_up = (0.0, 0.0, 1.0)
    # Any oblique is occluded by either the house or the outer edge on a
    # genuinely narrow passage.  A passage-local plan view is the only camera
    # that exposes the complete gate-to-rear strip, protrusions, and terminal
    # steps consistently across ordinary and party-wall topologies.
    else:
        side_access_camera = (
            plan_x_m,
            passage_target[1],
            14.0,
        )
        side_access_target = (
            plan_x_m,
            passage_target[1],
            0.0,
        )
    garden_door_prefix = "rear.extension.wall.garden-facing.door.1"
    rear_access_members = tuple(
        item.geometry.world_frame_bounds
        for item in specification.objects
        if item.semantic_id.startswith(garden_door_prefix)
    )
    if not rear_access_members:
        rear_access_members = (by_id["house.door.rear"].geometry.world_frame_bounds,)
    rear_elevation_target = (
        (
            min(bounds.minimum.x_m for bounds in rear_access_members)
            + max(bounds.maximum.x_m for bounds in rear_access_members)
        )
        / 2.0,
        max(bounds.maximum.y_m for bounds in rear_access_members),
        (
            min(bounds.minimum.z_m for bounds in rear_access_members)
            + max(bounds.maximum.z_m for bounds in rear_access_members)
        )
        / 2.0,
    )
    poses = {
        "job-site-overview": (
            (target[0] - 13.0, target[1] + 16.0, 12.0),
            target,
            (0.0, 0.0, 1.0),
        ),
        "side-access": (
            side_access_camera,
            side_access_target,
            side_access_up,
        ),
        "backyard-oblique": (
            (target[0] + 10.0, target[1] + 9.0, 7.0),
            target,
            (0.0, 0.0, 1.0),
        ),
        "rear-elevation": (
            (
                rear_elevation_target[0] - 3.0,
                rear.maximum.y_m + 0.20,
                rear_elevation_target[2] + 2.4,
            ),
            rear_elevation_target,
            (0.0, 0.0, 1.0),
        ),
        "robot-height": (
            (
                rear_elevation_target[0] - 1.0,
                rear.maximum.y_m - 0.35,
                rear.minimum.z_m + 1.1,
            ),
            (
                rear_elevation_target[0],
                rear_elevation_target[1],
                rear.minimum.z_m + 0.8,
            ),
            (0.0, 0.0, 1.0),
        ),
        "overhead": (
            (target[0], target[1], 27.0),
            (target[0], target[1], 0.0),
            (0.0, 1.0, 0.0),
        ),
    }
    for access in specification.access_plan.backyard_accesses:
        access_passage = by_id[access.passage_id].geometry.world_frame_bounds
        entry_target = (
            (access_passage.minimum.x_m + access_passage.maximum.x_m) / 2.0,
            access_passage.minimum.y_m + 0.55,
            1.15,
        )
        poses[f"side-access-{access.side.value.lower()}-entry"] = (
            (entry_target[0], entry_target[1] - 7.0, 2.7),
            entry_target,
            (0.0, 0.0, 1.0),
        )
    return poses


def _camera_fov(view_id: str) -> float:
    if view_id == "overhead":
        return 35.0
    if view_id == "robot-height":
        return 52.0
    if view_id == "rear-elevation":
        return 55.0
    if view_id == "side-access":
        return 38.0
    if view_id.startswith("side-access-"):
        return 52.0
    return 44.0


def _o6_material_colour(
    semantic_id: str, material: object
) -> tuple[float, float, float]:
    """Give visually distinct finishes to the dense O6 fixture portfolio."""
    garden_door_prefix = "rear.extension.wall.garden-facing.door."
    if (
        semantic_id == "house.door.rear.glazing"
        or semantic_id.startswith(garden_door_prefix)
        and "glazing" in semantic_id
    ):
        return (0.20, 0.42, 0.50)
    if semantic_id.startswith(("house.door.rear", garden_door_prefix)):
        return (0.23, 0.16, 0.10)
    if semantic_id.startswith("rear.greenhouse"):
        return (0.30, 0.58, 0.66)
    if semantic_id.startswith("garden.water-exclusion"):
        return (0.12, 0.38, 0.64)
    if semantic_id.startswith(
        (
            "rear.shed",
            "garden.pergola",
            "garden.raised-bed",
            "garden.storage",
            "garden.compost",
            "garden.deck.board",
        )
    ):
        return (0.44, 0.27, 0.12)
    if semantic_id.startswith("garden.clothesline"):
        return (0.24, 0.27, 0.29)
    if semantic_id.startswith(("rear.utility", "garden.utility")):
        return (0.34, 0.38, 0.40)
    if semantic_id.startswith("garden.deck.paving"):
        return (0.48, 0.46, 0.42)
    return _material_colour(material)


def _save(pixels: np.ndarray, path: Path, view_id: str, pass_id: str) -> None:
    image = Image.fromarray(pixels.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.text(
        (20, 18),
        f"Genesis runtime | O6 side/rear/backyard | {view_id} | {pass_id}",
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
    image.save(path)
