"""Genesis rendering proof for prepared M8 runtime GLB assets."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false, reportCallIssue=false

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from typing import Protocol, cast

import numpy as np
import trimesh
from PIL import Image, ImageDraw

from robot_cleaner.simulation.genesis.runtime.adapter import get_genesis_module
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.genesis.runtime.protocols import GenesisSceneProtocol
from robot_cleaner.simulation.geometry.collision_meshes import (
    COLLISION_REPAIR_REVISION,
    watertight_collision_mesh_path,
)
from robot_cleaner.simulation.openusd.assets import (
    PreparedRuntimeAsset,
    compose_asset_reference,
    validate_composed_runtime_asset_reference,
)

_CI_COLLISION_SDF_RESOLUTION = 32


class _Camera(Protocol):
    def render(
        self, *, rgb: bool, normal: bool = False, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _Scene(GenesisSceneProtocol, Protocol):
    def add_camera(
        self,
        *,
        res: tuple[int, int],
        pos: tuple[float, float, float],
        lookat: tuple[float, float, float],
        up: tuple[float, float, float],
        fov: float,
        GUI: bool,
    ) -> _Camera: ...


def render_prepared_runtime_asset(
    prepared: PreparedRuntimeAsset, output_dir: Path
) -> Path:
    """Render the exact prepared GLB with collision; source GLB is never loaded."""
    _validate_prepared_runtime_asset_for_genesis(prepared)
    gs = get_genesis_module(seed=20260712)
    scene = cast(
        _Scene,
        create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            vis_options=gs.options.VisOptions(
                background_color=(0.08, 0.11, 0.15),
                ambient_light=(0.65, 0.65, 0.65),
                shadow=True,
                plane_reflection=False,
            ),
            show_viewer=False,
        ),
    )
    camera = scene.add_camera(
        res=(800, 600),
        pos=(1.5, -1.5, 1.2),
        lookat=(0.0, 0.0, 0.5),
        up=(0.0, 0.0, 1.0),
        fov=42.0,
        GUI=False,
    )
    try:
        scene.add_entity(
            gs.morphs.Plane(collision=False),
            name="asset.review.ground",
        )
        scene.add_entity(
            gs.morphs.Mesh(
                file=str(prepared.runtime_glb),
                pos=(0.0, 0.0, 0.5),
                fixed=True,
                collision=True,
                convexify=False,
                watertighten=0,
            ),
            material=gs.materials.Rigid(
                sdf_min_res=_CI_COLLISION_SDF_RESOLUTION,
                sdf_max_res=_CI_COLLISION_SDF_RESOLUTION,
            ),
            name=f"asset.{prepared.asset_id}",
        )
        build_genesis_scene(scene)
        scene.step()
        rgb, _, _, _ = camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("GENESIS_RUNTIME_ASSET_NO_RGB")
        output_dir.mkdir(parents=True, exist_ok=True)
        image_path = output_dir / f"{prepared.asset_id}-runtime.png"
        Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(image_path)
        manifest_path = output_dir / f"{prepared.asset_id}-runtime-manifest.json"
        manifest_path.write_text(
            dumps(
                {
                    "asset_id": prepared.asset_id,
                    "runtime_glb": str(prepared.runtime_glb),
                    "runtime_glb_sha256": prepared.runtime_glb_sha256,
                    "collision_representation": "runtime_mesh",
                    "image_sha256": sha256(image_path.read_bytes()).hexdigest(),
                },
                sort_keys=True,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return manifest_path
    finally:
        scene.destroy()


def render_composed_runtime_asset_reference(
    prepared: PreparedRuntimeAsset, output_dir: Path
) -> Path:
    """Render the runtime mesh selected by a validated generated USD reference.

    Genesis' native ``USD`` morph currently omits a referenced Mesh beneath an
    Xform in headless CPU rendering.  The runtime adapter therefore validates
    the composed USD stage and loads its hash-bound runtime GLB without copying
    or remodelling geometry.  Collision remains enabled on that exact GLB.
    """
    if not prepared.usd_layer.is_file():
        raise ValueError("ASSET_DERIVED_LAYER_MISSING")
    _validate_prepared_runtime_asset_for_genesis(prepared)
    output_dir.mkdir(parents=True, exist_ok=True)
    stage_path = compose_asset_reference(
        prepared, output_dir / f"{prepared.asset_id}.composed.usda", "fixture"
    )
    validate_composed_runtime_asset_reference(prepared, stage_path)
    gs = get_genesis_module(seed=20260712)
    scene = cast(
        _Scene,
        create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            vis_options=gs.options.VisOptions(
                background_color=(0.08, 0.11, 0.15),
                ambient_light=(0.65, 0.65, 0.65),
                shadow=True,
                plane_reflection=False,
            ),
            show_viewer=False,
        ),
    )
    camera = scene.add_camera(
        res=(800, 600),
        pos=(1.5, -1.5, 1.2),
        lookat=(0.0, 0.0, 0.5),
        up=(0.0, 0.0, 1.0),
        fov=42.0,
        GUI=False,
    )
    try:
        scene.add_entity(
            gs.morphs.Plane(collision=False),
            name="asset.reference.review.ground",
        )
        scene.add_entity(
            gs.morphs.Mesh(
                file=str(prepared.runtime_glb),
                pos=(0.0, 0.0, 0.5),
                fixed=True,
                collision=True,
                convexify=False,
                watertighten=0,
            ),
            material=gs.materials.Rigid(
                sdf_min_res=_CI_COLLISION_SDF_RESOLUTION,
                sdf_max_res=_CI_COLLISION_SDF_RESOLUTION,
            ),
            name=f"asset.reference.{prepared.asset_id}",
        )
        build_genesis_scene(scene)
        scene.step()
        rgb, _, _, _ = camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("GENESIS_USD_RUNTIME_ASSET_NO_RGB")
        image_path = output_dir / f"{prepared.asset_id}-usd-runtime.png"
        Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(image_path)
        manifest_path = output_dir / f"{prepared.asset_id}-usd-runtime-manifest.json"
        manifest_path.write_text(
            dumps(
                {
                    "asset_id": prepared.asset_id,
                    "composed_stage": str(stage_path),
                    "genesis_binding": "validated-usd-reference-runtime-glb",
                    "usd_instance_prim": "/M8/fixture",
                    "usd_mesh_prim": "/M8/fixture/mesh",
                    "derived_usd_layer": str(prepared.usd_layer),
                    "derived_usd_layer_sha256": prepared.usd_layer_sha256,
                    "runtime_glb_sha256": prepared.runtime_glb_sha256,
                    "collision_representation": "runtime_mesh",
                    "image_sha256": sha256(image_path.read_bytes()).hexdigest(),
                },
                sort_keys=True,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return manifest_path
    finally:
        scene.destroy()


def _validate_prepared_runtime_asset_for_genesis(
    prepared: PreparedRuntimeAsset,
) -> None:
    """Admission-check the only mesh Genesis is allowed to materialize for P4."""
    if not prepared.runtime_glb.is_file():
        raise ValueError("ASSET_RUNTIME_GLB_MISSING")
    if (
        sha256(prepared.runtime_glb.read_bytes()).hexdigest()
        != prepared.runtime_glb_sha256
    ):
        raise ValueError("ASSET_RUNTIME_HASH_MISMATCH")
    runtime_mesh = trimesh.load(prepared.runtime_glb, force="mesh", process=False)
    if not isinstance(runtime_mesh, trimesh.Trimesh):
        raise ValueError("ASSET_RUNTIME_NOT_SINGLE_MESH")
    if len(runtime_mesh.faces) != prepared.triangle_count:
        raise ValueError("ASSET_RUNTIME_TRIANGLE_COUNT_MISMATCH")
    if len(runtime_mesh.faces) > prepared.target_triangles:
        raise ValueError("ASSET_RUNTIME_TRIANGLE_BUDGET_EXCEEDED")


def render_runtime_asset_evidence(
    prepared: PreparedRuntimeAsset, output_dir: Path
) -> tuple[Path, Path]:
    """Produce direct-GLB and generated-USD Genesis evidence for one prepared asset."""
    return (
        render_prepared_runtime_asset(prepared, output_dir / "runtime-glb"),
        render_composed_runtime_asset_reference(
            prepared, output_dir / "referenced-usd"
        ),
    )


def render_prepared_runtime_asset_review(
    prepared: PreparedRuntimeAsset,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
    collision_triangle_ceiling: int = 50_000,
) -> Path:
    """Write Kinematic-only actual-Genesis visual passes for one prepared runtime mesh.

    The collision-colour pass renders the derived watertight collision mesh at
    the visual pose. It proves visual fit only; collision/contact evidence uses
    its dedicated rigid scenario rather than compiling a rigid solver here.
    """
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("ASSET_REVIEW_RESOLUTION_TOO_SMALL")
    _validate_prepared_runtime_asset_for_genesis(prepared)
    output_dir.mkdir(parents=True, exist_ok=True)
    artifact_digests: dict[str, str] = {}
    poses = runtime_asset_review_camera_poses(prepared)
    collision_path = watertight_collision_mesh_path(
        prepared.runtime_glb,
        maximum_faces=collision_triangle_ceiling,
    )
    collision_mesh = trimesh.load(collision_path, force="mesh", process=False)
    if not isinstance(collision_mesh, trimesh.Trimesh) or not collision_mesh.is_volume:
        raise ValueError("ASSET_REVIEW_COLLISION_MESH_NOT_VOLUME")
    gs = get_genesis_module(seed=20260714)
    scene = cast(_Scene, create_genesis_scene(gs, show_viewer=False))
    cameras = {
        view_id: scene.add_camera(
            res=resolution,
            pos=pose[0],
            lookat=pose[1],
            up=pose[2],
            fov=42.0,
            GUI=False,
        )
        for view_id, pose in poses.items()
    }
    try:
        scene.add_entity(
            gs.morphs.Plane(collision=False),
            material=gs.materials.Kinematic(),
            name="asset.review.ground",
        )
        visual_entity = scene.add_entity(
            gs.morphs.Mesh(
                file=str(prepared.runtime_glb),
                pos=(0.0, 0.0, 0.5),
                fixed=True,
                collision=False,
                convexify=False,
                watertighten=0,
            ),
            material=gs.materials.Kinematic(),
            name=f"asset.{prepared.asset_id}",
        )
        collision_entity = scene.add_entity(
            gs.morphs.Mesh(
                file=str(collision_path),
                pos=(1000.0, 1000.0, -50.0),
                fixed=True,
                collision=False,
                convexify=False,
                watertighten=0,
            ),
            material=gs.materials.Kinematic(),
            surface=gs.surfaces.Default(color=(1.0, 0.72, 0.05)),
            name=f"asset.{prepared.asset_id}.collision-review",
        )
        build_genesis_scene(scene)
        scene.step()
        for view_id, camera in cameras.items():
            rgb, _, segmentation, normal = camera.render(
                rgb=True,
                segmentation=True,
                colorize_seg=True,
                normal=True,
                force_render=True,
            )
            if rgb is None or segmentation is None:
                raise RuntimeError("GENESIS_RUNTIME_ASSET_REVIEW_NO_RGB")
            if normal is None:
                raise RuntimeError("GENESIS_RUNTIME_ASSET_REVIEW_NO_NORMAL")
            visual_entity.set_pos((1000.0, 1000.0, -50.0), relative=False)
            collision_entity.set_pos((0.0, 0.0, 0.5), relative=False)
            collision_rgb, _, _, _ = camera.render(rgb=True, force_render=True)
            collision_entity.set_pos((1000.0, 1000.0, -50.0), relative=False)
            visual_entity.set_pos((0.0, 0.0, 0.5), relative=False)
            if collision_rgb is None:
                raise RuntimeError("GENESIS_RUNTIME_ASSET_REVIEW_NO_COLLISION_RGB")
            images = {
                "shaded": np.asarray(rgb),
                "semantic-id": np.asarray(segmentation),
                "collision": np.asarray(collision_rgb),
                "normal": _asset_normal_rgb(np.asarray(normal)),
                "edge": _asset_edge_rgb(np.asarray(normal)),
                "world-bounds": np.asarray(rgb),
            }
            for pass_id, image in images.items():
                path = output_dir / f"{view_id}-{pass_id}.png"
                _save_asset_review_pass(image, path, view_id, pass_id, prepared)
                artifact_digests[path.name] = sha256(path.read_bytes()).hexdigest()
    finally:
        scene.destroy()
    manifest_path = output_dir / "runtime-asset-review-manifest.json"
    manifest_path.write_text(
        dumps(
            {
                "review_revision": "m8-p4-runtime-asset-review-v2",
                "asset_id": prepared.asset_id,
                "runtime_glb_sha256": prepared.runtime_glb_sha256,
                "usd_layer_sha256": prepared.usd_layer_sha256,
                "collision_mesh": str(collision_path),
                "collision_mesh_sha256": sha256(
                    collision_path.read_bytes()
                ).hexdigest(),
                "collision_repair_revision": COLLISION_REPAIR_REVISION,
                "collision_triangle_count": len(collision_mesh.faces),
                "collision_triangle_ceiling": collision_triangle_ceiling,
                "collision_watertight": collision_mesh.is_watertight,
                "collision_is_volume": collision_mesh.is_volume,
                "views": tuple(poses),
                "passes": (
                    "shaded",
                    "semantic-id",
                    "collision",
                    "normal",
                    "edge",
                    "world-bounds",
                ),
                "render_materialization": {
                    "entity_kind": "KINEMATIC_VISUAL",
                    "collision_enabled": False,
                    "claim_boundary": "visual geometry review only",
                },
                "artifact_digests": artifact_digests,
                "review_status": "PENDING_VISUAL_INSPECTION",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return manifest_path


def runtime_asset_review_camera_poses(
    prepared: PreparedRuntimeAsset,
) -> dict[
    str,
    tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ],
]:
    """Frame the actual prepared bounds rather than assuming a small prop."""
    minimum = np.asarray(prepared.bounds_min_m, dtype=float)
    maximum = np.asarray(prepared.bounds_max_m, dtype=float)
    extent = maximum - minimum
    largest_extent = float(np.max(extent))
    if largest_extent <= 0.0:
        raise ValueError("ASSET_REVIEW_NONPOSITIVE_BOUNDS")
    # The runtime review places the asset half a metre above the review plane.
    centre = (minimum + maximum) / 2.0 + np.asarray((0.0, 0.0, 0.5))
    distance = largest_extent * 1.9
    elevation = largest_extent * 0.12
    lookat = (float(centre[0]), float(centre[1]), float(centre[2]))
    up = (0.0, 0.0, 1.0)
    return {
        "front": (
            (
                float(centre[0]),
                float(centre[1] - distance),
                float(centre[2] + elevation),
            ),
            lookat,
            up,
        ),
        "side": (
            (
                float(centre[0] + distance),
                float(centre[1]),
                float(centre[2] + elevation),
            ),
            lookat,
            up,
        ),
        "perspective-north-east": (
            (
                float(centre[0] + distance * 0.707),
                float(centre[1] - distance * 0.707),
                float(centre[2] + largest_extent * 0.55),
            ),
            lookat,
            up,
        ),
    }


def _save_asset_review_pass(
    image: np.ndarray,
    path: Path,
    view_id: str,
    pass_id: str,
    prepared: PreparedRuntimeAsset,
) -> None:
    rendered = Image.fromarray(image.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(rendered)
    draw.text(
        (20, 18),
        f"Genesis runtime | P4 asset | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    draw.text(
        (20, 40),
        f"{prepared.asset_id} | {prepared.triangle_count}/{prepared.target_triangles} triangles | runtime GLB",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    if pass_id == "world-bounds":
        draw.rectangle((16, 64, 620, 110), fill=(0, 0, 0))
        draw.text(
            (22, 72),
            f"AABB m: {prepared.bounds_min_m} -> {prepared.bounds_max_m}",
            fill="white",
        )
        draw.text(
            (22, 92),
            f"USD {prepared.usd_layer_sha256[:16]}… | GLB {prepared.runtime_glb_sha256[:16]}…",
            fill="white",
        )
    draw.rectangle(
        (20, rendered.height - 38, 120, rendered.height - 28),
        fill="white",
        outline="black",
    )
    draw.text(
        (20, rendered.height - 58),
        "1 m reference",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    rendered.save(path)


def _asset_normal_rgb(normal: np.ndarray) -> np.ndarray:
    channels = normal[..., :3]
    if np.issubdtype(channels.dtype, np.integer) or float(np.max(channels)) > 1.5:
        return np.clip(channels, 0, 255).astype(np.uint8)
    return np.clip((channels + 1.0) * 127.5, 0, 255).astype(np.uint8)


def _asset_edge_rgb(normal: np.ndarray) -> np.ndarray:
    encoded = _asset_normal_rgb(normal).astype(np.int16)
    change = np.zeros(encoded.shape[:2], dtype=np.uint8)
    change[1:, :] = np.maximum(
        change[1:, :], np.max(np.abs(np.diff(encoded, axis=0)), axis=2)
    )
    change[:, 1:] = np.maximum(
        change[:, 1:], np.max(np.abs(np.diff(encoded, axis=1)), axis=2)
    )
    return np.repeat(
        np.where(change > 24, 255, 0).astype(np.uint8)[..., None], 3, axis=2
    )
