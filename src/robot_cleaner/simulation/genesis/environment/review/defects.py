"""Actual Genesis adversarial scenes for M8 P3 runtime-review acceptance."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir
from typing import Any, Protocol, cast

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.evaluation.features.policy_qualification.visual_review import (
    ReviewCriterion,
    ReviewVerdict,
)
from robot_cleaner.simulation.genesis.environment.review.contracts import (
    RuntimeReviewEvidenceKind,
)
from robot_cleaner.simulation.genesis.environment.review.runtime import (
    save_rgb_with_scale,
)
from robot_cleaner.simulation.genesis.runtime.adapter import get_genesis_module
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.genesis.runtime.protocols import GenesisSceneProtocol


class RuntimeReviewDefectId(StrEnum):
    """Known physical defects P3 must expose through real runtime pixels."""

    INVERTED_NORMALS = "inverted-normals"
    FLOATING_GEOMETRY = "floating-geometry"
    INTERSECTING_GEOMETRY = "intersecting-geometry"
    WRONG_SCALE = "wrong-scale"
    BAD_COLLISION_FIT = "bad-collision-fit"


class RuntimeReviewDefectResult(BaseModel):
    """One intentionally failed review conclusion tied to a Genesis raster."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    defect_id: RuntimeReviewDefectId
    criterion: ReviewCriterion
    verdict: ReviewVerdict
    evidence_kind: RuntimeReviewEvidenceKind
    pass_id: str
    image_name: str
    image_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime_entity_names: tuple[str, ...]
    observation: str


class RuntimeReviewDefectPortfolio(BaseModel):
    """Machine-readable P3 adversarial evidence, never a review approval."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: str
    evidence_kind: RuntimeReviewEvidenceKind
    results: tuple[RuntimeReviewDefectResult, ...]


class _Camera(Protocol):
    def render(
        self, *, rgb: bool, normal: bool, force_render: bool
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
        far: float,
    ) -> _Camera: ...


RUNTIME_REVIEW_DEFECT_REVISION = "m8-runtime-review-defects-v1"


def render_runtime_review_defect_portfolio(
    output_dir: Path, *, resolution: tuple[int, int] = (640, 480)
) -> Path:
    """Render actual Genesis defect scenes and write their failed review results."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("P3_DEFECT_REVIEW_RESOLUTION_TOO_SMALL")
    output_dir.mkdir(parents=True, exist_ok=True)
    renderers = (
        _render_inverted_normals,
        _render_floating_geometry,
        _render_intersecting_geometry,
        _render_wrong_scale,
        _render_bad_collision_fit,
    )
    results = tuple(renderer(output_dir, resolution) for renderer in renderers)
    portfolio = RuntimeReviewDefectPortfolio(
        revision=RUNTIME_REVIEW_DEFECT_REVISION,
        evidence_kind=RuntimeReviewEvidenceKind.GENESIS_CAMERA,
        results=results,
    )
    path = output_dir / "runtime-review-defects.json"
    path.write_text(portfolio.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path


def render_runtime_review_defect(
    defect_id: RuntimeReviewDefectId,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (640, 480),
) -> RuntimeReviewDefectResult:
    """Render one catalog-addressable defect from the shared scene atlas."""
    renderers = {
        RuntimeReviewDefectId.INVERTED_NORMALS: _render_inverted_normals,
        RuntimeReviewDefectId.FLOATING_GEOMETRY: _render_floating_geometry,
        RuntimeReviewDefectId.INTERSECTING_GEOMETRY: _render_intersecting_geometry,
        RuntimeReviewDefectId.WRONG_SCALE: _render_wrong_scale,
        RuntimeReviewDefectId.BAD_COLLISION_FIT: _render_bad_collision_fit,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    return renderers[defect_id](output_dir, resolution)


def _render_inverted_normals(
    output_dir: Path, resolution: tuple[int, int]
) -> RuntimeReviewDefectResult:
    gs = get_genesis_module(seed=20260714)
    scene = _scene(gs)
    camera = _camera(scene, resolution)
    try:
        scene.add_entity(
            gs.morphs.Box(
                pos=(-3.0, 0.0, 1.0),
                size=(2.0, 2.0, 2.0),
                fixed=True,
                collision=False,
            ),
            surface=gs.surfaces.Default(color=(0.50, 0.68, 0.92)),
            name="p3.defect.outward-normal-reference",
        )
        scene.add_entity(
            gs.morphs.Mesh(
                file=str(_reverse_wound_cube_path()), fixed=True, collision=False
            ),
            surface=gs.surfaces.Default(color=(0.50, 0.68, 0.92)),
            name="p3.defect.inverted-normal-mesh",
        )
        build_genesis_scene(scene)
        scene.step()
        _, _, _, normal = camera.render(rgb=True, normal=True, force_render=True)
        if normal is None:
            raise RuntimeError("P3_DEFECT_NORMAL_PASS_MISSING")
        path = output_dir / "inverted-normals-normal.png"
        save_rgb_with_scale(_normal_rgb(np.asarray(normal)), path, "oblique", "normal")
        return _failed_result(
            RuntimeReviewDefectId.INVERTED_NORMALS,
            ReviewCriterion.NORMALS_TOPOLOGY,
            "normal",
            path,
            (
                "p3.defect.outward-normal-reference",
                "p3.defect.inverted-normal-mesh",
            ),
            "The reverse-wound mesh has opposite Genesis normal colours to the adjacent outward-normal reference box.",
        )
    finally:
        scene.destroy()


def _render_floating_geometry(
    output_dir: Path, resolution: tuple[int, int]
) -> RuntimeReviewDefectResult:
    gs = get_genesis_module(seed=20260714)
    scene = _scene(gs)
    camera = _camera(scene, resolution)
    try:
        _add_ground(scene, gs)
        scene.add_entity(
            gs.morphs.Box(
                pos=(0.0, 0.0, 2.0),
                size=(1.0, 1.0, 1.0),
                fixed=True,
                collision=False,
            ),
            surface=gs.surfaces.Default(color=(0.88, 0.28, 0.18)),
            name="p3.defect.floating-box",
        )
        build_genesis_scene(scene)
        scene.step()
        path = _save_shaded(camera, output_dir, "floating-geometry")
        return _failed_result(
            RuntimeReviewDefectId.FLOATING_GEOMETRY,
            ReviewCriterion.INTERSECTIONS_FLOATING,
            "shaded",
            path,
            ("p3.defect.ground", "p3.defect.floating-box"),
            "The box bottom is 1.50 m above its actual Genesis ground plane.",
        )
    finally:
        scene.destroy()


def _render_intersecting_geometry(
    output_dir: Path, resolution: tuple[int, int]
) -> RuntimeReviewDefectResult:
    gs = get_genesis_module(seed=20260714)
    scene = _scene(gs)
    camera = _camera(scene, resolution)
    try:
        _add_ground(scene, gs)
        for name, position, colour in (
            ("p3.defect.intersecting-west", (-0.35, 0.0, 0.5), (0.86, 0.20, 0.16)),
            ("p3.defect.intersecting-east", (0.35, 0.0, 0.5), (0.15, 0.37, 0.90)),
        ):
            scene.add_entity(
                gs.morphs.Box(
                    pos=position,
                    size=(1.0, 1.0, 1.0),
                    fixed=True,
                    collision=False,
                ),
                surface=gs.surfaces.Default(color=colour),
                name=name,
            )
        build_genesis_scene(scene)
        scene.step()
        path = _save_shaded(camera, output_dir, "intersecting-geometry")
        return _failed_result(
            RuntimeReviewDefectId.INTERSECTING_GEOMETRY,
            ReviewCriterion.INTERSECTIONS_FLOATING,
            "shaded",
            path,
            ("p3.defect.intersecting-west", "p3.defect.intersecting-east"),
            "The two actual Genesis boxes overlap by 0.30 m along X.",
        )
    finally:
        scene.destroy()


def _render_wrong_scale(
    output_dir: Path, resolution: tuple[int, int]
) -> RuntimeReviewDefectResult:
    gs = get_genesis_module(seed=20260714)
    scene = _scene(gs)
    camera = _camera(scene, resolution)
    try:
        _add_ground(scene, gs)
        scene.add_entity(
            gs.morphs.Box(
                pos=(0.0, 0.0, 2.0),
                size=(4.0, 4.0, 4.0),
                fixed=True,
                collision=False,
            ),
            surface=gs.surfaces.Default(color=(0.80, 0.58, 0.12)),
            name="p3.defect.four-metre-box",
        )
        scene.add_entity(
            gs.morphs.Box(
                pos=(-3.0, -2.5, 0.05),
                size=(1.0, 0.08, 0.08),
                fixed=True,
                collision=False,
            ),
            surface=gs.surfaces.Default(color=(1.0, 1.0, 1.0)),
            name="p3.defect.one-metre-reference",
        )
        build_genesis_scene(scene)
        scene.step()
        path = _save_shaded(camera, output_dir, "wrong-scale")
        return _failed_result(
            RuntimeReviewDefectId.WRONG_SCALE,
            ReviewCriterion.PROPORTIONS_SCALE,
            "shaded",
            path,
            ("p3.defect.four-metre-box", "p3.defect.one-metre-reference"),
            "The rendered box is 4.00 m wide beside the actual 1 m reference.",
        )
    finally:
        scene.destroy()


def _render_bad_collision_fit(
    output_dir: Path, resolution: tuple[int, int]
) -> RuntimeReviewDefectResult:
    gs = get_genesis_module(seed=20260714)
    scene = _scene(gs)
    camera = _camera(scene, resolution)
    try:
        _add_ground(scene, gs)
        scene.add_entity(
            gs.morphs.Box(
                pos=(0.0, 0.0, 1.0), size=(2.0, 1.4, 2.0), fixed=True, collision=False
            ),
            surface=gs.surfaces.Default(color=(0.14, 0.45, 0.94)),
            name="p3.defect.visual-volume",
        )
        scene.add_entity(
            gs.morphs.Box(
                pos=(0.85, 0.0, 0.35),
                size=(0.30, 0.30, 0.70),
                fixed=True,
                collision=True,
            ),
            surface=gs.surfaces.Default(color=(0.94, 0.22, 0.12)),
            name="p3.defect.collision-proxy",
        )
        build_genesis_scene(scene)
        scene.step()
        path = _save_shaded(
            camera, output_dir, "bad-collision-fit", pass_id="collision"
        )
        return _failed_result(
            RuntimeReviewDefectId.BAD_COLLISION_FIT,
            ReviewCriterion.COLLISION_PROXY_FIT,
            "collision",
            path,
            ("p3.defect.visual-volume", "p3.defect.collision-proxy"),
            "The red collidable proxy is offset and smaller than the blue visual volume.",
        )
    finally:
        scene.destroy()


def _scene(gs: Any) -> _Scene:
    return cast(
        _Scene,
        create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, 0.0)),
            show_viewer=False,
        ),
    )


def _camera(scene: _Scene, resolution: tuple[int, int]) -> _Camera:
    return scene.add_camera(
        res=resolution,
        pos=(6.5, -8.0, 5.5),
        lookat=(0.0, 0.0, 0.8),
        up=(0.0, 0.0, 1.0),
        fov=42.0,
        GUI=False,
        far=100.0,
    )


def _add_ground(scene: _Scene, gs: Any) -> None:
    scene.add_entity(
        gs.morphs.Box(
            pos=(0.0, 0.0, -0.05),
            size=(12.0, 12.0, 0.10),
            fixed=True,
            collision=False,
        ),
        surface=gs.surfaces.Default(color=(0.25, 0.29, 0.34)),
        name="p3.defect.ground",
    )


def _save_shaded(
    camera: _Camera, output_dir: Path, stem: str, *, pass_id: str = "shaded"
) -> Path:
    rgb, _, _, _ = camera.render(rgb=True, normal=False, force_render=True)
    if rgb is None:
        raise RuntimeError("P3_DEFECT_SHADED_PASS_MISSING")
    path = output_dir / f"{stem}-{pass_id}.png"
    save_rgb_with_scale(np.asarray(rgb), path, "oblique", pass_id)
    return path


def _failed_result(
    defect_id: RuntimeReviewDefectId,
    criterion: ReviewCriterion,
    pass_id: str,
    path: Path,
    runtime_entity_names: tuple[str, ...],
    observation: str,
) -> RuntimeReviewDefectResult:
    return RuntimeReviewDefectResult(
        defect_id=defect_id,
        criterion=criterion,
        verdict=ReviewVerdict.FAIL,
        evidence_kind=RuntimeReviewEvidenceKind.GENESIS_CAMERA,
        pass_id=pass_id,
        image_name=path.name,
        image_sha256=sha256(path.read_bytes()).hexdigest(),
        runtime_entity_names=runtime_entity_names,
        observation=observation,
    )


def _reverse_wound_cube_path() -> Path:
    path = Path(gettempdir()) / "robot-cleaner" / "m8-p3" / "reverse-wound-cube.obj"
    if path.is_file():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(
            (
                "v -1 -1 0",
                "v -1 -1 2",
                "v -1 1 0",
                "v -1 1 2",
                "v 1 -1 0",
                "v 1 -1 2",
                "v 1 1 0",
                "v 1 1 2",
                "f 1 3 7 5",
                "f 2 6 8 4",
                "f 1 5 6 2",
                "f 3 4 8 7",
                "f 1 2 4 3",
                "f 5 7 8 6",
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def _normal_rgb(normal: np.ndarray) -> np.ndarray:
    channels = normal[..., :3]
    if np.issubdtype(channels.dtype, np.integer) or float(np.max(channels)) > 1.5:
        return np.clip(channels, 0, 255).astype(np.uint8)
    return np.clip((channels + 1.0) * 127.5, 0, 255).astype(np.uint8)
