"""O9 neighbourhood context composed over the complete imported O8 OpenUSD stage."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.imported_assets import (
    export_o8_imported_assets_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    append_geometry_to_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8CatalogProfile,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    UsdSidecar,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

O9_NEIGHBOURHOOD_OPENUSD_STAGE_REVISION = "m8-o9-neighbourhood-openusd-stage-v1"


def export_o9_neighbourhood_openusd_stage(
    specification: ResidentialSceneSpec,
    output_dir: Path,
    *,
    o8_asset_root: Path,
    o7_asset_root: Path | None = None,
    catalog_profile: O8CatalogProfile = O8CatalogProfile.QUICK_SCENE_REVIEW,
) -> UsdSidecar:
    """Compose all O1--O9 objects while preserving imported asset references."""
    o8_dir = output_dir / "o8-context"
    o8 = export_o8_imported_assets_openusd_stage(
        specification,
        o8_dir,
        asset_root=o8_asset_root,
        vegetation_asset_root=o7_asset_root,
        catalog_profile=catalog_profile,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    openusd_stage_path = output_dir / "o9-neighbourhood.usda"
    openusd_stage_path.write_bytes((o8_dir / "o8-imported-assets.usda").read_bytes())
    existing_ids = {entry.semantic_id for entry in o8.entries}
    existing_source_ids = existing_ids | {
        semantic_id.removeprefix("asset.")
        for semantic_id in existing_ids
        if semantic_id.startswith("asset.")
    }
    context = {
        item.semantic_id: item
        for item in specification.objects
        if item.semantic_id not in existing_source_ids
        and {"neighbourhood", "street-context"}.intersection(item.tags)
    }
    if not context:
        raise ValueError("O9_NEIGHBOURHOOD_OPENUSD_STAGE_MISSING_CONTEXT")
    return append_geometry_to_openusd_stage(
        openusd_stage_path,
        o8,
        output_dir / "o9-neighbourhood.sidecar.json",
        {
            semantic_id: item.geometry.shared_geometry
            for semantic_id, item in context.items()
        },
        {semantic_id: item.interaction_role for semantic_id, item in context.items()},
        export_revision=O9_NEIGHBOURHOOD_OPENUSD_STAGE_REVISION,
    )
