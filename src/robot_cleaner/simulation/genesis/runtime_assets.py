"""Genesis rendering proof for prepared M8 runtime GLB assets."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false, reportCallIssue=false

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from typing import Protocol, cast

import numpy as np
import trimesh
from PIL import Image
from pxr import Usd, UsdGeom

from robot_cleaner.simulation.genesis.environment import (
    GenesisSceneProtocol,
    get_genesis_module,
)
from robot_cleaner.simulation.openusd.assets import (
    PreparedRuntimeAsset,
    compose_asset_reference,
)


class _Camera(Protocol):
    def render(
        self, *, rgb: bool, force_render: bool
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
        gs.Scene(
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
        scene.add_entity(gs.morphs.Plane(), name="asset.review.ground")
        scene.add_entity(
            gs.morphs.Mesh(
                file=str(prepared.runtime_glb),
                pos=(0.0, 0.0, 0.5),
                fixed=True,
                collision=True,
                convexify=False,
                watertighten=0,
            ),
            name=f"asset.{prepared.asset_id}",
        )
        scene.build()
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
    _validate_composed_runtime_asset_reference(prepared, stage_path)
    gs = get_genesis_module(seed=20260712)
    scene = cast(
        _Scene,
        gs.Scene(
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
        scene.add_entity(gs.morphs.Plane(), name="asset.reference.review.ground")
        scene.add_entity(
            gs.morphs.Mesh(
                file=str(prepared.runtime_glb),
                pos=(0.0, 0.0, 0.5),
                fixed=True,
                collision=True,
                convexify=False,
                watertighten=0,
            ),
            name=f"asset.reference.{prepared.asset_id}",
        )
        scene.build()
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


def _validate_composed_runtime_asset_reference(
    prepared: PreparedRuntimeAsset, stage_path: Path
) -> None:
    """Reject a stage that does not resolve to the prepared runtime mesh facts."""
    stage = Usd.Stage.Open(str(stage_path))
    if stage is None:
        raise RuntimeError("GENESIS_RUNTIME_ASSET_STAGE_OPEN_FAILED")
    instance = stage.GetPrimAtPath("/M8/fixture")
    if not instance.IsValid():
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_INSTANCE_MISSING")
    if (
        instance.GetCustomDataByKey("m8:runtime_glb_sha256")
        != prepared.runtime_glb_sha256
    ):
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_GLB_HASH_MISMATCH")
    if instance.GetCustomDataByKey("m8:usd_layer_sha256") != prepared.usd_layer_sha256:
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_USD_HASH_MISMATCH")
    references = instance.GetMetadata("references")
    if str(prepared.usd_layer) not in str(references):
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_LAYER_MISMATCH")
    mesh = UsdGeom.Mesh(stage.GetPrimAtPath("/M8/fixture/mesh"))
    points = mesh.GetPointsAttr().Get()
    face_counts = mesh.GetFaceVertexCountsAttr().Get()
    if points is None or face_counts is None:
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_MESH_MISSING")
    if (
        len(points) != prepared.vertex_count
        or len(face_counts) != prepared.triangle_count
    ):
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_GEOMETRY_MISMATCH")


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
