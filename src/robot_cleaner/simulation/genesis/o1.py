"""Actual Genesis-camera review artifacts for O1 terrain and street-base geometry."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from typing import Protocol, cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.domain.procedural_environment import (
    InteractionRole,
    ResidentialSceneSpec,
)
from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.genesis.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.openusd.o1 import export_o1_street_base_stage
from robot_cleaner.simulation.openusd.o1_evidence import collect_o1_terrain_evidence


O1_RUNTIME_REVIEW_REVISION = "m8-o1-runtime-review-v1"
O1_RUNTIME_VIEW_IDS = (
    "front",
    "rear",
    "left",
    "right",
    "top",
    "bottom",
    "perspective-north-east",
    "perspective-south-west",
)


class _Camera(Protocol):
    def render(
        self, *, rgb: bool, normal: bool, force_render: bool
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


def render_o1_street_base(seed: int, profile_id: str, output_dir: Path) -> Path:
    """Write the canonical O1 in-scene Genesis render and full review portfolio."""
    render_o1_street_base_review(seed, profile_id, output_dir)
    return output_dir / "o1-street-base.png"


def render_o1_street_base_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render O1's runtime meshes in all required views and diagnostic passes."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O1_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    specification = ResidentialSceneGenerator().generate(seed, profile_id)
    stage_dir = output_dir / "stage"
    sidecar = export_o1_street_base_stage(specification, stage_dir)
    evidence = collect_o1_terrain_evidence(specification)
    output_dir.mkdir(parents=True, exist_ok=True)
    semantic_colours = _semantic_colours(
        tuple(entry.semantic_id for entry in sidecar.entries)
    )
    passes = {
        "shaded": {
            entry.semantic_id: _surface_colour(entry.semantic_id)
            for entry in sidecar.entries
        },
        "semantic-id": semantic_colours,
        "collision": {
            entry.semantic_id: _collision_colour(entry.interaction_role)
            for entry in sidecar.entries
        },
    }
    poses = _camera_poses(specification)
    reference_position = _review_reference_position(specification)
    artifact_digests: dict[str, str] = {}
    runtime_mapping: dict[str, str] = {}
    for pass_id, colours in passes.items():
        scene, mapping = build_usd_fixture_scene(
            stage_dir / "o1-street-base.usda",
            sidecar,
            build=False,
            surface_colours=colours,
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
            review_reference_position=reference_position,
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
                    fov=45.0,
                    GUI=False,
                    far=120.0,
                )
                for view_id, pose in poses.items()
            }
            typed.build()
            typed.step()
            for view_id, camera in cameras.items():
                rgb, _, _, normal = camera.render(
                    rgb=True, normal=pass_id == "shaded", force_render=True
                )
                if rgb is None:
                    raise RuntimeError("O1_RUNTIME_REVIEW_NO_RGB")
                image_path = output_dir / f"{view_id}-{pass_id}.png"
                _save_runtime_pass(
                    np.asarray(rgb),
                    image_path,
                    view_id,
                    pass_id,
                    specification,
                    sidecar_entries=tuple(mapping),
                )
                artifact_digests[image_path.name] = _digest_file(image_path)
                if pass_id == "shaded":
                    if normal is None:
                        raise RuntimeError("O1_RUNTIME_REVIEW_NO_NORMAL_PASS")
                    normal_path = output_dir / f"{view_id}-normal.png"
                    _save_runtime_pass(
                        _normal_rgb(np.asarray(normal)),
                        normal_path,
                        view_id,
                        "normal",
                        specification,
                        sidecar_entries=tuple(mapping),
                    )
                    artifact_digests[normal_path.name] = _digest_file(normal_path)
                    edge_path = output_dir / f"{view_id}-edge.png"
                    _save_runtime_pass(
                        _edge_rgb(np.asarray(normal)),
                        edge_path,
                        view_id,
                        "edge",
                        specification,
                        sidecar_entries=tuple(mapping),
                    )
                    artifact_digests[edge_path.name] = _digest_file(edge_path)
        finally:
            typed.destroy()
    canonical = output_dir / "perspective-south-west-shaded.png"
    (output_dir / "o1-street-base.png").write_bytes(canonical.read_bytes())
    artifact_digests["o1-street-base.png"] = _digest_file(
        output_dir / "o1-street-base.png"
    )
    (output_dir / "o1-street-base-mapping.json").write_text(
        dumps(runtime_mapping, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    evidence_path = output_dir / "o1-terrain-evidence.json"
    evidence_path.write_text(
        evidence.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    manifest = {
        "review_revision": O1_RUNTIME_REVIEW_REVISION,
        "seed": seed,
        "profile_id": profile_id,
        "stage_inventory_digest": sidecar.stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": O1_RUNTIME_VIEW_IDS,
        "passes": ("shaded", "semantic-id", "collision", "normal", "edge"),
        "runtime_mapping": runtime_mapping,
        "semantic_colours": semantic_colours,
        "artifact_digests": artifact_digests,
        "terrain_evidence": evidence_path.name,
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    manifest_path = output_dir / "o1-runtime-review-manifest.json"
    manifest_path.write_text(dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest_path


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
    reviewed = [
        item.geometry.world_bounds
        for item in specification.objects
        if item.semantic_id
        in {
            "site.road",
            "site.kerb",
            "site.verge",
            "site.footpath",
            "site.driveway.crossing",
            "terrain.driveway",
            "terrain.entrance-path",
            "site.drain.frontage",
            "house.foundation.plinth",
        }
    ]
    minimum_x = min(bounds.minimum.x_m for bounds in reviewed)
    maximum_x = max(bounds.maximum.x_m for bounds in reviewed)
    minimum_y = min(bounds.minimum.y_m for bounds in reviewed)
    maximum_y = max(bounds.maximum.y_m for bounds in reviewed)
    center_x = (minimum_x + maximum_x) / 2.0
    center_y = (minimum_y + maximum_y) / 2.0
    span = max(maximum_x - minimum_x, maximum_y - minimum_y)
    distance = max(span * 0.9, 15.0)
    target = (center_x, center_y, 0.2)
    return {
        "front": ((center_x, minimum_y - distance, 14.0), target, (0.0, 0.0, 1.0)),
        "rear": ((center_x, maximum_y + distance, 14.0), target, (0.0, 0.0, 1.0)),
        "left": ((minimum_x - distance, center_y, 14.0), target, (0.0, 0.0, 1.0)),
        "right": ((maximum_x + distance, center_y, 14.0), target, (0.0, 0.0, 1.0)),
        "top": ((center_x, center_y, distance * 1.35), target, (0.0, 1.0, 0.0)),
        "bottom": ((center_x, center_y, -distance), target, (0.0, -1.0, 0.0)),
        "perspective-north-east": (
            (maximum_x + distance * 0.65, minimum_y - distance * 0.65, distance * 0.55),
            target,
            (0.0, 0.0, 1.0),
        ),
        "perspective-south-west": (
            (minimum_x - distance * 0.65, maximum_y + distance * 0.65, distance * 0.55),
            target,
            (0.0, 0.0, 1.0),
        ),
    }


def _review_reference_position(
    specification: ResidentialSceneSpec,
) -> tuple[float, float, float]:
    road = next(
        item for item in specification.objects if item.semantic_id == "site.road"
    )
    bounds = road.geometry.world_bounds
    return (bounds.minimum.x_m + 1.2, bounds.minimum.y_m + 0.8, 0.15)


def _save_runtime_pass(
    image: np.ndarray,
    path: Path,
    view_id: str,
    pass_id: str,
    specification: ResidentialSceneSpec,
    *,
    sidecar_entries: tuple[str, ...],
) -> None:
    rendered = Image.fromarray(image.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(rendered)
    _, height = rendered.size
    draw.text(
        (20, height - 58),
        "actual 1 m runtime reference",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    draw.text(
        (20, 18),
        f"Genesis runtime | O1 | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    lot = specification.active_lot
    terrain_case = next(
        decision.removeprefix("terrain_case:")
        for decision in specification.generation_decisions
        if decision.startswith("terrain_case:")
    )
    draw.text(
        (20, 38),
        f"lot bounds: {lot.vertices[0].x_m:.1f},{lot.vertices[0].y_m:.1f} to "
        f"{lot.vertices[2].x_m:.1f},{lot.vertices[2].y_m:.1f} | terrain: {terrain_case}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    if pass_id in {"semantic-id", "collision"}:
        draw.text(
            (20, 58),
            "runtime IDs: " + ", ".join(sidecar_entries),
            fill="white",
            stroke_width=1,
            stroke_fill="black",
        )
    rendered.save(path)


def _surface_colour(semantic_id: str) -> tuple[float, float, float]:
    if semantic_id == "site.road":
        return (0.14, 0.15, 0.16)
    if "verge" in semantic_id:
        return (0.20, 0.42, 0.16)
    if "drain" in semantic_id:
        return (0.18, 0.22, 0.25)
    if "driveway" in semantic_id:
        return (0.42, 0.40, 0.36)
    if "foundation" in semantic_id:
        return (0.42, 0.37, 0.31)
    return (0.62, 0.60, 0.54)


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
