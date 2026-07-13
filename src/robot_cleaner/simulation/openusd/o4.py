"""O4 complex glazing stage export."""

from pathlib import Path

from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.simulation.openusd.o3 import export_o3_doors_windows_stage
from robot_cleaner.simulation.openusd.stage import (
    UsdStageSidecar,
    export_geometry_stage,
)


def export_o4_complex_glazing_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdStageSidecar:
    """Export the compiled house including bay and conservatory glazing members."""
    # Reuse O3's selection boundary, but make required O4 geometry explicit.
    o3 = export_o3_doors_windows_stage(specification, output_dir / "o3-base")
    by_id = {item.semantic_id: item for item in specification.objects}
    required = {
        "house.conservatory.rear.pane.1",
        "house.conservatory.rear.mullion.1",
        "house.window.gable.front.pane.triangle",
    }
    if missing := required - set(by_id):
        raise ValueError(
            f"O4_COMPLEX_GLAZING_STAGE_MISSING_GEOMETRY:{','.join(sorted(missing))}"
        )
    selected = {entry.semantic_id: by_id[entry.semantic_id] for entry in o3.entries}
    return export_geometry_stage(
        output_dir,
        "o4-complex-glazing.usda",
        {
            identifier: item.geometry.shared_geometry
            for identifier, item in selected.items()
        },
        {identifier: item.interaction_role for identifier, item in selected.items()},
    )
