"""O4 complex glazing OpenUSD stage export."""

from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.opening_assemblies import (
    export_o3_doors_windows_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
    export_geometry_openusd_stage,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


def export_o4_complex_glazing_openusd_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdSidecar:
    """Export the complex-glazing branch emitted by this house grammar instance."""
    # Reuse O3's selection set.  O4 forms are compositional: a conventional
    # two-storey house need not contain the conservatory or gable branch.
    o3 = export_o3_doors_windows_openusd_stage(specification, output_dir / "o3-base")
    by_id = {item.semantic_id: item for item in specification.objects}
    selected = {entry.semantic_id: by_id[entry.semantic_id] for entry in o3.entries}
    return export_geometry_openusd_stage(
        output_dir,
        "o4-complex-glazing.usda",
        {
            identifier: item.geometry.shared_geometry
            for identifier, item in selected.items()
        },
        {identifier: item.interaction_role for identifier, item in selected.items()},
    )
