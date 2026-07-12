"""Actual Genesis-camera review artifacts for the generated M8 P2 runtime fixture."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from typing import Protocol, cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.domain.procedural_environment import InteractionRole
from robot_cleaner.simulation.genesis.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.openusd.stage import export_fixture_stage


RUNTIME_REVIEW_REVISION = "m8-runtime-review-v1"
RUNTIME_VIEW_IDS = (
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
        self,
        *,
        rgb: bool,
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

    def step(self) -> None: ...

    def build(self) -> None: ...

    def destroy(self) -> None: ...


def render_runtime_fixture_review(
    output_dir: Path,
    *,
    scene_id: str = "p1-fixture",
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Write shaded, semantic, collision, normal, and edge passes from Genesis meshes."""
    if scene_id != "p1-fixture":
        raise ValueError("RUNTIME_REVIEW_UNKNOWN_SCENE")
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    stage_dir = output_dir / "stage"
    sidecar = export_fixture_stage(stage_dir)
    runtime_manifest: dict[str, object] = {
        "review_revision": RUNTIME_REVIEW_REVISION,
        "scene_id": scene_id,
        "stage_inventory_digest": sidecar.stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": RUNTIME_VIEW_IDS,
        "passes": ("shaded", "semantic-id", "collision", "normal", "edge"),
        "eligibility": {
            "MATERIAL_UV": "NOT_APPLICABLE: neutral P2 fixture has no UV/material catalog",
            "TRANSPARENCY_GLASS": "NOT_APPLICABLE: neutral P2 fixture has no glass",
            "LOD_TRANSITION": "NOT_APPLICABLE: P2 fixture has no LOD chain",
            "LIGHTING": "NOT_APPLICABLE: P2 fixture uses diagnostic lighting only",
        },
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    semantic_colours = _semantic_colours(
        tuple(entry.semantic_id for entry in sidecar.entries)
    )
    passes = {
        "shaded": {entry.semantic_id: (0.48, 0.58, 0.72) for entry in sidecar.entries},
        "semantic-id": semantic_colours,
        "collision": {
            entry.semantic_id: _collision_colour(entry.interaction_role)
            for entry in sidecar.entries
        },
    }
    artifact_digests: dict[str, str] = {}
    for pass_id, colours in passes.items():
        scene, mapping = build_usd_fixture_scene(
            stage_dir / "p1-fixture.usda",
            sidecar,
            surface_colours=colours,
            build=False,
        )
        try:
            typed_scene = cast(_Scene, scene)
            cameras = {
                view_id: typed_scene.add_camera(
                    res=resolution,
                    pos=pose[0],
                    lookat=(0.0, 0.0, 1.0),
                    up=pose[1],
                    fov=38.0,
                    GUI=False,
                    far=100.0,
                )
                for view_id, pose in _camera_poses().items()
            }
            typed_scene.build()
            typed_scene.step()
            for view_id, camera in cameras.items():
                rgb, _, _, normal = camera.render(
                    rgb=True, normal=pass_id == "shaded", force_render=True
                )
                if rgb is None:
                    raise RuntimeError("GENESIS_RUNTIME_REVIEW_NO_RGB")
                image_path = output_dir / f"{view_id}-{pass_id}.png"
                _save_rgb_with_scale(np.asarray(rgb), image_path, view_id, pass_id)
                artifact_digests[image_path.name] = _digest_file(image_path)
                if pass_id == "shaded":
                    if normal is None:
                        raise RuntimeError("GENESIS_RUNTIME_REVIEW_NO_NORMAL_PASS")
                    normal_path = output_dir / f"{view_id}-normal.png"
                    _save_normal(np.asarray(normal), normal_path, view_id)
                    artifact_digests[normal_path.name] = _digest_file(normal_path)
                    edge_path = output_dir / f"{view_id}-edge.png"
                    _save_edge(np.asarray(normal), edge_path, view_id)
                    artifact_digests[edge_path.name] = _digest_file(edge_path)
            runtime_manifest["runtime_mapping"] = mapping
        finally:
            scene.destroy()
    runtime_manifest["semantic_colours"] = semantic_colours
    runtime_manifest["artifact_digests"] = artifact_digests
    manifest_path = output_dir / "runtime-review-manifest.json"
    manifest_path.write_text(dumps(runtime_manifest, indent=2, sort_keys=True) + "\n")
    return manifest_path


def _camera_poses() -> dict[
    str, tuple[tuple[float, float, float], tuple[float, float, float]]
]:
    return {
        "front": ((0.0, -12.0, 2.5), (0.0, 0.0, 1.0)),
        "rear": ((0.0, 12.0, 2.5), (0.0, 0.0, 1.0)),
        "left": ((-12.0, 0.0, 2.5), (0.0, 0.0, 1.0)),
        "right": ((12.0, 0.0, 2.5), (0.0, 0.0, 1.0)),
        "top": ((0.0, 0.0, 14.0), (0.0, 1.0, 0.0)),
        "bottom": ((0.0, 0.0, -10.0), (0.0, -1.0, 0.0)),
        "perspective-north-east": ((10.0, -10.0, 8.0), (0.0, 0.0, 1.0)),
        "perspective-south-west": ((-10.0, 10.0, 7.0), (0.0, 0.0, 1.0)),
    }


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
        semantic_id: palette[index] for index, semantic_id in enumerate(semantic_ids)
    }


def _collision_colour(role: InteractionRole) -> tuple[float, float, float]:
    if role is InteractionRole.KINEMATIC_VISUAL:
        return (0.10, 0.50, 0.95)
    if role is InteractionRole.DYNAMIC_RIGID:
        return (0.95, 0.25, 0.10)
    return (0.95, 0.82, 0.10)


def _save_rgb_with_scale(
    image: np.ndarray, path: Path, view_id: str, pass_id: str
) -> None:
    rendered = Image.fromarray(image.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(rendered)
    _, height = rendered.size
    draw.rectangle((20, height - 38, 120, height - 28), fill="white", outline="black")
    draw.text(
        (20, height - 58),
        "1 m reference",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    draw.text(
        (20, 18),
        f"Genesis runtime | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    rendered.save(path)


def _save_normal(normal: np.ndarray, path: Path, view_id: str) -> None:
    encoded = _normal_rgb(normal)
    _save_rgb_with_scale(encoded, path, view_id, "normal")


def _save_edge(normal: np.ndarray, path: Path, view_id: str) -> None:
    encoded = _normal_rgb(normal)
    vertical = np.zeros(encoded.shape[:2], dtype=np.uint8)
    horizontal = np.zeros_like(vertical)
    signed = encoded.astype(np.int16)
    vertical[1:, :] = np.max(np.abs(np.diff(signed, axis=0)), axis=2)
    horizontal[:, 1:] = np.max(np.abs(np.diff(signed, axis=1)), axis=2)
    changes = np.maximum(vertical, horizontal)
    edge = np.where(changes > 24, 255, 0).astype(np.uint8)
    _save_rgb_with_scale(np.repeat(edge[..., None], 3, axis=2), path, view_id, "edge")


def _normal_rgb(normal: np.ndarray) -> np.ndarray:
    """Preserve Genesis' already-encoded normals or encode its float-vector form."""
    channels = normal[..., :3]
    if np.issubdtype(channels.dtype, np.integer) or float(np.max(channels)) > 1.5:
        return np.clip(channels, 0, 255).astype(np.uint8)
    return np.clip((channels + 1.0) * 127.5, 0, 255).astype(np.uint8)


def _digest_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
