"""Actual Genesis review portfolios for the O8 ordinary-asset catalog."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.domain.scene_geometry import Bounds3D, Vec3
from robot_cleaner.simulation.artifact_contracts import UsdStageSidecar
from robot_cleaner.simulation.genesis.environment.review.outdoor_portfolio import (
    CameraPose,
    render_outdoor_portfolio,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.openusd.imported_assets import (
    export_o8_catalog_stage,
    export_o8_imported_assets_stage,
    load_o8_runtime_meshes,
)
from robot_cleaner.simulation.openusd.stage import stage_geometry_bounds

O8_RUNTIME_REVIEW_REVISION = "m8-o8-runtime-review-v1"


def render_o8_ordinary_assets_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render every isolated prepared GLB and one integrated dense-clutter site."""
    specification = materialize_o1_runtime_specification(seed, profile_id)
    catalog_stage_dir = output_dir / "catalog" / "stage"
    catalog_root = output_dir / "prepared-catalog"
    catalog_sidecar = export_o8_catalog_stage(
        catalog_stage_dir, asset_root=catalog_root
    )
    catalog_stage = catalog_stage_dir / "o8-asset-catalog.usda"
    catalog_bounds = _bounds(catalog_stage, catalog_sidecar)
    render_outdoor_portfolio(
        specification,
        catalog_sidecar,
        catalog_stage,
        output_dir / "catalog",
        review_revision=O8_RUNTIME_REVIEW_REVISION,
        title="O8 prepared asset catalog",
        manifest_name="o8-catalog-review-manifest.json",
        overview_name="o8-asset-catalog.png",
        overview_view_id="catalog-overview",
        poses=_catalog_poses(catalog_bounds),
        focus_ids=tuple(catalog_bounds),
        focus_bounds=catalog_bounds,
        resolution=resolution,
        error_prefix="O8_CATALOG_REVIEW",
        runtime_meshes=load_o8_runtime_meshes(catalog_root),
        flat_terrain=True,
    )
    stage_dir = output_dir / "integrated" / "stage"
    sidecar = export_o8_imported_assets_stage(
        specification, stage_dir, asset_root=catalog_root
    )
    stage = stage_dir / "o8-imported-assets.usda"
    integrated_ids = tuple(
        item.semantic_id
        for item in specification.objects
        if item.semantic_id == "vehicle.customer"
        or item.semantic_id.startswith("clutter.")
    )
    return render_outdoor_portfolio(
        specification,
        sidecar,
        stage,
        output_dir / "integrated",
        review_revision=O8_RUNTIME_REVIEW_REVISION,
        title="O8 integrated ordinary assets",
        manifest_name="o8-runtime-review-manifest.json",
        overview_name="o8-ordinary-assets.png",
        overview_view_id="dense-clutter",
        poses=_integrated_poses(specification),
        focus_ids=integrated_ids,
        resolution=resolution,
        error_prefix="O8_RUNTIME_REVIEW",
        runtime_meshes=load_o8_runtime_meshes(catalog_root),
    )


def _bounds(stage: Path, sidecar: UsdStageSidecar) -> dict[str, Bounds3D]:
    return {
        semantic_id: Bounds3D(
            minimum=Vec3(x_m=minimum[0], y_m=minimum[1], z_m=minimum[2]),
            maximum=Vec3(x_m=maximum[0], y_m=maximum[1], z_m=maximum[2]),
        )
        for semantic_id, (minimum, maximum) in stage_geometry_bounds(
            stage, sidecar
        ).items()
    }


def _catalog_poses(bounds_by_id: dict[str, Bounds3D]) -> dict[str, CameraPose]:
    poses: dict[str, CameraPose] = {
        "catalog-overview": ((24.0, -35.0, 24.0), (0.0, 0.0, 0.65), (0.0, 0.0, 1.0))
    }
    for semantic_id, bounds in bounds_by_id.items():
        family = semantic_id.removeprefix("catalog.")
        target = (
            (bounds.minimum.x_m + bounds.maximum.x_m) / 2.0,
            (bounds.minimum.y_m + bounds.maximum.y_m) / 2.0,
            (bounds.minimum.z_m + bounds.maximum.z_m) / 2.0,
        )
        extent = max(
            bounds.maximum.x_m - bounds.minimum.x_m,
            bounds.maximum.y_m - bounds.minimum.y_m,
            bounds.maximum.z_m - bounds.minimum.z_m,
            0.5,
        )
        poses[f"closeup-{family}"] = (
            (target[0] + extent * 1.5, target[1] - extent * 2.5, target[2] + extent),
            target,
            (0.0, 0.0, 1.0),
        )
    return poses


def _integrated_poses(specification: ResidentialSceneSpec) -> dict[str, CameraPose]:
    clutter = tuple(
        item.geometry.world_bounds
        for item in specification.objects
        if item.semantic_id.startswith("clutter.")
    )
    centre = (
        sum((item.minimum.x_m + item.maximum.x_m) / 2.0 for item in clutter)
        / len(clutter),
        sum((item.minimum.y_m + item.maximum.y_m) / 2.0 for item in clutter)
        / len(clutter),
        0.8,
    )
    return {
        "site-overview": ((19.0, -17.0, 16.0), (6.0, 8.0, 2.4), (0.0, 0.0, 1.0)),
        "front-drive": ((10.0, -7.0, 5.0), (3.2, 3.6, 0.8), (0.0, 0.0, 1.0)),
        "dense-clutter": (
            (centre[0] - 5.5, centre[1] + 5.5, centre[2] + 3.5),
            centre,
            (0.0, 0.0, 1.0),
        ),
        "rear-context": ((1.0, 22.0, 8.0), centre, (0.0, 0.0, 1.0)),
    }
