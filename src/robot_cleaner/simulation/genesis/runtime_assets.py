"""Genesis rendering proof for prepared M8 runtime GLB assets."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from typing import Protocol, cast

import numpy as np
from PIL import Image

from robot_cleaner.simulation.genesis.environment import (
    GenesisSceneProtocol,
    get_genesis_module,
)
from robot_cleaner.simulation.openusd.assets import PreparedRuntimeAsset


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
    if not prepared.runtime_glb.is_file():
        raise ValueError("ASSET_RUNTIME_GLB_MISSING")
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
        pos=(2.5, -2.5, 1.8),
        lookat=(0.0, 0.0, 0.0),
        up=(0.0, 0.0, 1.0),
        fov=42.0,
        GUI=False,
    )
    try:
        scene.add_entity(gs.morphs.Plane(), name="asset.review.ground")
        scene.add_entity(
            gs.morphs.Mesh(file=str(prepared.runtime_glb), fixed=True, collision=True),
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
