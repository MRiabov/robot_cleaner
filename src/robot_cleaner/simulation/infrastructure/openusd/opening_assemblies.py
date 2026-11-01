"""O3 doors and rectangular-window assemblies composed with O1/O2 geometry."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
    export_geometry_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.street_base import (
    O1_STREET_BASE_KINDS,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


def export_o3_doors_windows_openusd_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdSidecar:
    """Export the active house tree, including its O3 window and door members."""
    selected = {
        item.semantic_id: item
        for item in specification.objects
        if item.scene_object_type in O1_STREET_BASE_KINDS
        or item.semantic_id == "house.foundation.plinth"
        or item.semantic_id.startswith("house.")
        or item.semantic_id.startswith("rear.extension")
    }
    required = {
        "job_site.road",
        "house.main",
        "house.door.front",
        "house.door.front.threshold",
        "house.window.front.left.pane",
        "house.window.front.left.pane.column.1",
        "house.window.front.left.mullion.center",
        "house.window.front.left.reveal.west",
    }
    if missing := required - set(selected):
        raise ValueError(
            f"O3_DOORS_WINDOWS_STAGE_MISSING_GEOMETRY:{','.join(sorted(missing))}"
        )
    return export_geometry_openusd_stage(
        output_dir,
        "o3-doors-windows.usda",
        {
            semantic_id: item.geometry.shared_geometry
            for semantic_id, item in selected.items()
        },
        {semantic_id: item.interaction_role for semantic_id, item in selected.items()},
    )
