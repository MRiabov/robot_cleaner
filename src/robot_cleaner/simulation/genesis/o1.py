"""Actual Genesis rendering for compiled O1 terrain and street-base geometry."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, cast

import numpy as np
from PIL import Image

from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.genesis.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.openusd.o1 import export_o1_street_base_stage


class _Camera(Protocol):
    def render(
        self, *, rgb: bool, force_render: bool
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
    """Render native height field and the same compiled street USD entities Genesis loads."""
    specification = ResidentialSceneGenerator().generate(seed, profile_id)
    sidecar = export_o1_street_base_stage(specification, output_dir / "stage")
    scene, mapping = build_usd_fixture_scene(
        output_dir / "stage" / "o1-street-base.usda",
        sidecar,
        build=False,
        surface_colours={
            entry.semantic_id: _surface_colour(entry.semantic_id)
            for entry in sidecar.entries
        },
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
    )
    typed = cast(_Scene, scene)
    road = next(
        item for item in specification.objects if item.semantic_id == "site.road"
    )
    road_box = road.geometry
    camera = typed.add_camera(
        res=(960, 720),
        pos=(road_box.center_x_m + 16.0, road_box.center_y_m - 16.0, 12.0),
        lookat=(road_box.center_x_m, road_box.center_y_m + 6.0, 0.0),
        up=(0.0, 0.0, 1.0),
        fov=45.0,
        GUI=False,
        far=100.0,
    )
    try:
        typed.build()
        typed.step()
        rgb, _, _, _ = camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("O1_RUNTIME_REVIEW_NO_RGB")
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / "o1-street-base.png"
        Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(target)
        (output_dir / "o1-street-base-mapping.json").write_text(
            str(mapping) + "\n", encoding="utf-8"
        )
        return target
    finally:
        typed.destroy()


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
