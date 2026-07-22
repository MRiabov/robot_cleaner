"""Actual Genesis review portfolios for the O8 ordinary-asset catalog."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.scene.model.geometry import Bounds3D, Vec3
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.evaluation.artifact_contracts import UsdStageSidecar
from robot_cleaner.simulation.genesis.environment.review.outdoor_portfolio import (
    CameraPose,
    render_outdoor_portfolio,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.openusd.front_garden_access import (
    O5_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.openusd.imported_assets import (
    export_o8_catalog_stage,
    export_o8_imported_assets_stage,
    load_o8_runtime_meshes,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    O8AssetOrigin,
    O8CatalogProfile,
    load_o8_asset_catalog,
)
from robot_cleaner.simulation.openusd.stage import stage_geometry_bounds

O8_LOCAL_FIXTURE_REVIEW_REVISION = "m8-o8-local-fixture-review-v2"
O8_IMPORTED_DEVELOPMENT_REVIEW_REVISION = "m8-o8-imported-development-review-v2"
O8_IMPORTED_ACCEPTANCE_REVIEW_REVISION = "m8-o8-imported-acceptance-review-v1"
_LOCAL_FIXTURE_CLAIM = (
    "NON-ACCEPTANCE PIPELINE EVIDENCE. Project-authored lightweight fixtures prove "
    "catalog, preparation, hash, OpenUSD, material and Genesis render plumbing only. "
    "They do not satisfy M8_RUNTIME, M8_REVIEW, PERCEPTION_EVAL or ENV_012 visual "
    "asset selection and must not be used as realistic-scene acceptance evidence."
)


def render_o8_local_asset_fixtures(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render lightweight local fixtures as explicit non-acceptance diagnostics."""
    specification = materialize_o1_runtime_specification(seed, profile_id)
    return _render_o8_portfolio(
        specification,
        output_dir,
        output_dir / "prepared-catalog",
        review_revision=O8_LOCAL_FIXTURE_REVIEW_REVISION,
        catalog_title="O8 local fixture catalog (non-acceptance)",
        integrated_title="O8 integrated local fixtures (non-acceptance)",
        claim_boundary=_LOCAL_FIXTURE_CLAIM,
        resolution=resolution,
    )


def render_o8_imported_development_assets(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    asset_root: Path,
    catalog_profile: O8CatalogProfile = O8CatalogProfile.QUICK_PIPELINE_REVIEW,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render the exact prepared catalog selected by an explicit review profile."""
    if catalog_profile not in {
        O8CatalogProfile.QUICK_PIPELINE_REVIEW,
        O8CatalogProfile.M8_REVIEW,
    }:
        raise ValueError(
            f"O8_VISUAL_REVIEW_PROFILE_UNSUPPORTED:{catalog_profile.value}"
        )
    catalog = load_o8_asset_catalog(asset_root, profile=catalog_profile)
    imported_count = sum(
        asset.origin is O8AssetOrigin.IMPORTED_CC0 for asset in catalog.values()
    )
    fixture_count = len(catalog) - imported_count
    fixture_families = tuple(
        family.value
        for family, asset in catalog.items()
        if asset.origin is O8AssetOrigin.PROJECT_AUTHORED_FIXTURE
    )
    specification = materialize_o1_runtime_specification(seed, profile_id)
    if catalog_profile is O8CatalogProfile.M8_REVIEW:
        claim = (
            f"M8 O8 VISUAL-ACCEPTANCE CANDIDATE: {imported_count} imported CC0 "
            f"families and {fixture_count} local fixtures selected by M8_REVIEW. "
            "Kinematic render previews evaluate appearance and placement only; "
            "contact, support, dynamics and policy behavior are NOT_EVALUATED."
        )
        review_revision = O8_IMPORTED_ACCEPTANCE_REVIEW_REVISION
        catalog_title = "O8 imported M8_REVIEW acceptance catalog"
        integrated_title = "O8 integrated M8_REVIEW acceptance assets"
        catalog_notices = None
        integrated_notices = None
    else:
        claim = (
            f"DEVELOPMENT VISUAL EVIDENCE: {imported_count} imported CC0 families "
            f"and {fixture_count} local gap fixtures. Local fixtures remain "
            "ineligible for M8 acceptance. Kinematic render previews evaluate "
            "appearance and placement only; loose-object dynamics and robot-push "
            "response are NOT_EVALUATED."
        )
        review_revision = O8_IMPORTED_DEVELOPMENT_REVIEW_REVISION
        catalog_title = "O8 imported development catalog"
        integrated_title = "O8 integrated imported development assets"
        catalog_notices = {
            "catalog-overview": (
                "MIXED DEVELOPMENT VIEW — CONTAINS LOCAL NON-ACCEPTANCE FIXTURES"
            ),
            **{
                f"closeup-{family}": ("LOCAL FIXTURE — NON-ACCEPTANCE PIPELINE ASSET")
                for family in fixture_families
            },
        }
        integrated_notices = {
            view_id: ("MIXED DEVELOPMENT VIEW — CONTAINS LOCAL NON-ACCEPTANCE FIXTURES")
            for view_id in _integrated_poses(specification)
        }
    return _render_o8_portfolio(
        specification,
        output_dir,
        asset_root,
        review_revision=review_revision,
        catalog_title=catalog_title,
        integrated_title=integrated_title,
        claim_boundary=claim,
        catalog_profile=catalog_profile,
        catalog_view_notices=catalog_notices,
        integrated_view_notices=integrated_notices,
        resolution=resolution,
    )


def _render_o8_portfolio(
    specification: ResidentialSceneSpec,
    output_dir: Path,
    catalog_root: Path,
    *,
    review_revision: str,
    catalog_title: str,
    integrated_title: str,
    claim_boundary: str,
    catalog_profile: O8CatalogProfile = O8CatalogProfile.QUICK_PIPELINE_REVIEW,
    resolution: tuple[int, int],
    catalog_view_notices: dict[str, str] | None = None,
    integrated_view_notices: dict[str, str] | None = None,
) -> Path:
    catalog_stage_dir = output_dir / "catalog" / "stage"
    catalog_sidecar = export_o8_catalog_stage(
        catalog_stage_dir,
        asset_root=catalog_root,
        catalog_profile=catalog_profile,
    )
    catalog_stage = catalog_stage_dir / "o8-asset-catalog.usda"
    catalog_bounds = _bounds(catalog_stage, catalog_sidecar)
    render_outdoor_portfolio(
        specification,
        catalog_sidecar,
        catalog_stage,
        output_dir / "catalog",
        review_revision=review_revision,
        title=catalog_title,
        manifest_name="o8-catalog-review-manifest.json",
        overview_name="o8-asset-catalog.png",
        overview_view_id="catalog-overview",
        poses=_catalog_poses(catalog_bounds),
        focus_ids=tuple(catalog_bounds),
        focus_bounds=catalog_bounds,
        resolution=resolution,
        error_prefix="O8_CATALOG_REVIEW",
        runtime_meshes=load_o8_runtime_meshes(
            catalog_root,
            catalog_profile=catalog_profile,
        ),
        flat_terrain=True,
        claim_boundary=claim_boundary,
        view_notices=catalog_view_notices,
    )
    stage_dir = output_dir / "integrated" / "stage"
    sidecar = export_o8_imported_assets_stage(
        specification,
        stage_dir,
        asset_root=catalog_root,
        catalog_profile=catalog_profile,
    )
    stage = stage_dir / "o8-imported-assets.usda"
    integrated_ids = tuple(
        item.semantic_id
        for item in specification.objects
        if item.semantic_id == "vehicle.customer"
        or item.semantic_id.startswith("clutter.")
        or item.semantic_id.startswith("front.clutter.")
    )
    return render_outdoor_portfolio(
        specification,
        sidecar,
        stage,
        output_dir / "integrated",
        review_revision=review_revision,
        title=integrated_title,
        manifest_name="o8-runtime-review-manifest.json",
        overview_name="o8-ordinary-assets.png",
        overview_view_id="dense-clutter",
        poses=_integrated_poses(specification),
        focus_ids=integrated_ids,
        resolution=resolution,
        error_prefix="O8_RUNTIME_REVIEW",
        runtime_meshes=load_o8_runtime_meshes(
            catalog_root,
            catalog_profile=catalog_profile,
        ),
        claim_boundary=claim_boundary,
        view_notices=integrated_view_notices,
        terrain_bound_semantic_ids=O5_TERRAIN_BOUND_SURFACE_IDS,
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
        if item.semantic_id.startswith(("clutter.", "front.clutter."))
    )
    rear_clutter = tuple(
        item.geometry.world_bounds
        for item in specification.objects
        if item.semantic_id.startswith("clutter.")
    )
    centre = _clutter_centre(clutter)
    rear_centre = _clutter_centre(rear_clutter)
    return {
        "site-overview": ((19.0, -17.0, 16.0), (6.0, 8.0, 2.4), (0.0, 0.0, 1.0)),
        "front-drive": ((10.0, -7.0, 5.0), (3.2, 3.6, 0.8), (0.0, 0.0, 1.0)),
        "dense-clutter": (
            (
                rear_centre[0] - 5.5,
                rear_centre[1] + 5.5,
                rear_centre[2] + 3.5,
            ),
            rear_centre,
            (0.0, 0.0, 1.0),
        ),
        "rear-context": ((1.0, 22.0, 8.0), centre, (0.0, 0.0, 1.0)),
    }


def _clutter_centre(bounds: tuple[Bounds3D, ...]) -> tuple[float, float, float]:
    if not bounds:
        raise ValueError("O8_INTEGRATED_REVIEW_CLUTTER_REQUIRED")
    return (
        sum((item.minimum.x_m + item.maximum.x_m) / 2.0 for item in bounds)
        / len(bounds),
        sum((item.minimum.y_m + item.maximum.y_m) / 2.0 for item in bounds)
        / len(bounds),
        0.8,
    )
