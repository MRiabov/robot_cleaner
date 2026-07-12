"""Actual Genesis rendering for O2's compiled structural house stage."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, cast

import numpy as np
from PIL import Image

from robot_cleaner.domain.surface_material import SurfaceMaterial
from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.genesis.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.openusd.o2 import export_o2_house_structural_stage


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


def render_o2_house_structural(seed: int, profile_id: str, output_dir: Path) -> Path:
    """Render the same O2 stage Genesis materializes, not a reconstructed shell."""
    specification = ResidentialSceneGenerator().generate(seed, profile_id)
    sidecar = export_o2_house_structural_stage(specification, output_dir / "stage")
    scene, mapping = build_usd_fixture_scene(
        output_dir / "stage" / "o2-house-structural.usda",
        sidecar,
        build=False,
        surface_colours={
            entry.semantic_id: _colour(
                next(
                    item.material
                    for item in specification.objects
                    if item.semantic_id == entry.semantic_id
                )
            )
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
        review_reference_position=(-8.0, -5.5, 0.15),
    )
    typed = cast(_Scene, scene)
    poses = {
        "front": ((6.0, -14.0, 7.0), (6.0, 9.0, 3.0), (0.0, 0.0, 1.0)),
        "rear": ((6.0, 28.0, 7.0), (6.0, 9.0, 3.0), (0.0, 0.0, 1.0)),
        "left": ((-14.0, 9.0, 7.0), (6.0, 9.0, 3.0), (0.0, 0.0, 1.0)),
        "right": ((26.0, 9.0, 7.0), (6.0, 9.0, 3.0), (0.0, 0.0, 1.0)),
        "top": ((6.0, 9.0, 25.0), (6.0, 9.0, 3.0), (0.0, 1.0, 0.0)),
        "bottom": ((6.0, 9.0, -15.0), (6.0, 9.0, 3.0), (0.0, -1.0, 0.0)),
        "perspective-north-east": (
            (18.0, -18.0, 11.0),
            (6.0, 9.0, 3.0),
            (0.0, 0.0, 1.0),
        ),
        "perspective-south-west": (
            (-8.0, 25.0, 11.0),
            (6.0, 9.0, 3.0),
            (0.0, 0.0, 1.0),
        ),
    }
    cameras = {
        view: typed.add_camera(
            res=(960, 720),
            pos=pose[0],
            lookat=pose[1],
            up=pose[2],
            fov=42.0,
            GUI=False,
            far=120.0,
        )
        for view, pose in poses.items()
    }
    try:
        typed.build()
        typed.step()
        output_dir.mkdir(parents=True, exist_ok=True)
        for view, camera in cameras.items():
            rgb, _, _, _ = camera.render(rgb=True, force_render=True)
            if rgb is None:
                raise RuntimeError("O2_RUNTIME_REVIEW_NO_RGB")
            Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(
                output_dir / f"{view}-shaded.png"
            )
        target = output_dir / "perspective-north-east-shaded.png"
        (output_dir / "o2-house-structural.png").write_bytes(target.read_bytes())
        (output_dir / "o2-house-structural-mapping.json").write_text(
            "\n".join(f"{key}:{value}" for key, value in sorted(mapping.items()))
            + "\n",
            encoding="utf-8",
        )
        return target
    finally:
        typed.destroy()


def _colour(material: SurfaceMaterial | None) -> tuple[float, float, float]:
    if material is SurfaceMaterial.SLATE:
        return (0.14, 0.17, 0.20)
    if material is SurfaceMaterial.BRICK:
        return (0.48, 0.22, 0.14)
    if material is SurfaceMaterial.METAL:
        return (0.22, 0.25, 0.28)
    if material is SurfaceMaterial.TARMAC:
        return (0.14, 0.15, 0.16)
    if material in {SurfaceMaterial.CONCRETE, SurfaceMaterial.PAVING}:
        return (0.43, 0.40, 0.36)
    return (0.64, 0.61, 0.55)
