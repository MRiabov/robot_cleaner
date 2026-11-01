"""Actual Genesis review of O5 front-garden and access assemblies."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from time import perf_counter
from typing import cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.simulation.genesis.environment.review.street_base import (
    O1_RUNTIME_VIEW_IDS,
    O1ReviewScene,
    build_o1_runtime_scene_specification,
    o1_camera_poses,
    o1_digest_file,
    o1_edge_rgb,
    o1_normal_rgb,
    o1_review_reference_position,
)
from robot_cleaner.simulation.genesis.environment.review.terrain_material import (
    o1_terrain_material_texture,
)
from robot_cleaner.simulation.genesis.geometry.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.genesis.runtime.adapter import (
    release_genesis_review_runtime,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.infrastructure.openusd.front_garden_access import (
    export_o5_front_garden_access_openusd_stage,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.terrain_membership import (
    terrain_region_ids,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
)

O5_RUNTIME_REVIEW_REVISION = "m8-o5-runtime-review-v10"
O5_RUNTIME_VIEW_IDS = (
    *(
        view_id
        for view_id in O1_RUNTIME_VIEW_IDS
        if view_id
        not in {
            "bottom",
            "foundation-entrance-path-join-close-up",
            "side-grade-elevation",
        }
    ),
    "entrance-path-stair-toe-closeup",
    "front-garden-access-closeup",
    "front-gate-closeup",
    "side-gate-closeup",
    "side-gate-secondary-closeup",
)


def render_o5_front_garden_access_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Camera-render O5's real USD meshes in their complete street/house scene.

    This is visual-only review: every scene entity is a Genesis
    KinematicEntity with collision disabled.  Collision measurement remains a
    separate rigid-build responsibility, so review cannot spend its
    time compiling SDFs or accidentally be accepted as a physics measurement.
    """
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O5_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    started = perf_counter()
    specification = build_o1_runtime_scene_specification(seed, profile_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    openusd_stage_dir = output_dir / "openusd-stage"
    sidecar = export_o5_front_garden_access_openusd_stage(
        specification, openusd_stage_dir
    )
    semantic_colours = _semantic_colours(
        tuple(entry.semantic_id for entry in sidecar.entries)
    )
    materials = {item.semantic_id: item.material for item in specification.objects}
    passes = {
        "shaded": {
            entry.semantic_id: _material_colour(materials[entry.semantic_id])
            for entry in sidecar.entries
        },
        "semantic-id": semantic_colours,
        "collision": {
            entry.semantic_id: _collision_colour(entry.interaction_role)
            for entry in sidecar.entries
        },
    }
    poses = _poses(specification)
    digests: dict[str, str] = {}
    mapping: dict[str, str] = {}
    build_duration_s = 0.0
    render_duration_s = 0.0
    release_genesis_review_runtime()
    for pass_id, colours in passes.items():
        scene, mapping = build_usd_fixture_scene(
            openusd_stage_dir / "o5-front-garden-access.usda",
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
            terrain_diffuse_texture=o1_terrain_material_texture(specification),
            terrain_bound_semantic_ids=terrain_region_ids(
                specification.objects
            ).intersection(entry.semantic_id for entry in sidecar.entries),
            visual_only=True,
            review_reference_position=o1_review_reference_position(specification),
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
                        ("world-frame-bounds", np.asarray(rgb), "world-frame-bounds"),
                    ):
                        path = output_dir / f"{view_id}-{name}.png"
                        _save(pixels, path, view_id, label)
                        digests[path.name] = o1_digest_file(path)
            render_duration_s += perf_counter() - render_started
        finally:
            typed.destroy()
            release_genesis_review_runtime()
    overview = output_dir / "o5-front-garden-access.png"
    overview.write_bytes((output_dir / "street-overview-shaded.png").read_bytes())
    digests[overview.name] = o1_digest_file(overview)
    manifest = {
        "review_revision": O5_RUNTIME_REVIEW_REVISION,
        "seed": seed,
        "profile_id": profile_id,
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
        "semantic_colours": semantic_colours,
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
        "claim_limits": (
            "Visual geometry, transforms, materials, visibility, composition, and "
            "camera framing only. Collision, contact, support, stability, navigation, "
            "dynamics, and policy behavior are NOT_EVALUATED."
        ),
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    path = output_dir / "o5-runtime-review-manifest.json"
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
    poses = o1_camera_poses(specification)
    # O1's underside diagnostic is intentionally occluded by the native terrain.
    # It provides no O5 access information, so do not emit a knowingly blank frame.
    poses.pop("bottom", None)
    # The O1 foundation diagnostic looks through the raised-entry enclosure for
    # this profile, while its low side elevation is hidden by the terrain.  O5
    # owns the observable gate/path/stair relationship instead of retaining
    # inherited frames that cannot show the claimed join.
    poses.pop("foundation-entrance-path-join-close-up", None)
    poses.pop("side-grade-elevation", None)
    objects = {item.semantic_id: item for item in specification.objects}
    path = objects["terrain.entrance-path"].geometry.world_frame_bounds
    path_center = (
        (path.minimum.x_m + path.maximum.x_m) / 2.0,
        (path.minimum.y_m + path.maximum.y_m) / 2.0,
        (path.minimum.z_m + path.maximum.z_m) / 2.0,
    )
    front_gate_center = _assembly_center(objects, "access.front-gate")
    stair_toe = objects.get("house.entry.extension.tread.01")
    stair_toe_bounds = (
        stair_toe.geometry.world_frame_bounds if stair_toe is not None else path
    )
    stair_toe_center = (
        (stair_toe_bounds.minimum.x_m + stair_toe_bounds.maximum.x_m) / 2.0,
        stair_toe_bounds.minimum.y_m,
        stair_toe_bounds.minimum.z_m,
    )
    poses["entrance-path-stair-toe-closeup"] = (
        (
            stair_toe_center[0] + 4.2,
            stair_toe_center[1] - 3.0,
            stair_toe_center[2] + 2.2,
        ),
        (
            stair_toe_center[0],
            stair_toe_center[1] + 0.25,
            stair_toe_center[2] + 0.18,
        ),
        (0.0, 0.0, 1.0),
    )
    poses["front-garden-access-closeup"] = (
        (path_center[0] + 8.0, path_center[1] - 12.0, path_center[2] + 4.5),
        (path_center[0] + 1.5, path_center[1] - 3.0, path_center[2] - 0.4),
        (0.0, 0.0, 1.0),
    )
    poses["front-gate-closeup"] = (
        (
            front_gate_center[0] + 3.6,
            front_gate_center[1] - 5.0,
            front_gate_center[2] + 1.9,
        ),
        (
            front_gate_center[0],
            front_gate_center[1],
            front_gate_center[2],
        ),
        (0.0, 0.0, 1.0),
    )
    for view_id, gate_id in (
        ("side-gate-closeup", "access.side-gate"),
        ("side-gate-secondary-closeup", "access.side-gate.secondary"),
    ):
        if gate_id not in objects:
            continue
        side_gate_center = _assembly_center(objects, gate_id)
        poses[view_id] = (
            (
                side_gate_center[0],
                side_gate_center[1] - 6.0,
                side_gate_center[2] + 2.3,
            ),
            (
                side_gate_center[0],
                side_gate_center[1],
                side_gate_center[2] + 0.45,
            ),
            (0.0, 0.0, 1.0),
        )
    return poses


def _assembly_center(
    objects: dict[str, SceneObject], prefix: str
) -> tuple[float, float, float]:
    members = [
        item.geometry.world_frame_bounds
        for semantic_id, item in objects.items()
        if semantic_id == prefix or semantic_id.startswith(f"{prefix}.")
    ]
    if not members:
        raise ValueError(f"O5_RUNTIME_REVIEW_MISSING_ASSEMBLY:{prefix}")
    return (
        (
            min(item.minimum.x_m for item in members)
            + max(item.maximum.x_m for item in members)
        )
        / 2.0,
        (
            min(item.minimum.y_m for item in members)
            + max(item.maximum.y_m for item in members)
        )
        / 2.0,
        (
            min(item.minimum.z_m for item in members)
            + max(item.maximum.z_m for item in members)
        )
        / 2.0,
    )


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


def _material_colour(material: object) -> tuple[float, float, float]:
    text = str(material)
    if "BRICK" in text:
        return (0.48, 0.22, 0.14)
    if "GRASS" in text or "SOIL" in text or "DIRT" in text:
        return (0.20, 0.42, 0.16)
    if "TARMAC" in text:
        return (0.14, 0.15, 0.16)
    if "METAL" in text:
        return (0.22, 0.25, 0.28)
    if "TIMBER" in text:
        return (0.34, 0.20, 0.11)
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
