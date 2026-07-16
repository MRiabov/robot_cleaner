"""O2 structural-house geometry composed with the merged O1 street base."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.domain.procedural_environment import (
    ResidentialSceneSpec,
    SceneObjectKind,
)
from robot_cleaner.simulation.openusd.stage import (
    UsdStageSidecar,
    export_geometry_stage,
)
from robot_cleaner.simulation.openusd.street_base import O1_STREET_BASE_KINDS

_O2_KINDS = frozenset(
    {
        SceneObjectKind.HOUSE,
        SceneObjectKind.FACADE,
        # Apertures are physical house-shell members, not optional decorative
        # assets.  O2 must carry them through USD so Genesis can show and
        # inspect the real glazing and entrance assembly.
        SceneObjectKind.PANE,
        SceneObjectKind.DOOR,
        SceneObjectKind.WINDOW_FRAME,
        SceneObjectKind.WINDOW_SILL,
        SceneObjectKind.STEP,
        SceneObjectKind.ROOF,
        SceneObjectKind.ROOF_RIDGE,
        SceneObjectKind.ROOF_FASCIA,
        SceneObjectKind.ROOF_SOFFIT,
        SceneObjectKind.GABLE,
        SceneObjectKind.CHIMNEY,
        SceneObjectKind.GUTTER,
        SceneObjectKind.DOWNPIPE,
        SceneObjectKind.EXTENSION,
    }
)


def export_o2_house_structural_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdStageSidecar:
    """Export only O1 ground plus O2 house structure through the common USD boundary."""
    selected = {
        item.semantic_id: item
        for item in specification.objects
        if item.kind in O1_STREET_BASE_KINDS
        or (item.owner == "customer" and item.kind in _O2_KINDS)
        or "settlement-attachment" in item.tags
        or item.semantic_id == "house.foundation.plinth"
    }
    required = {
        "site.road",
        "terrain.entrance-path",
        "house.main",
        "house.roof.west",
    }
    if missing := required - set(selected):
        raise ValueError(
            f"O2_STRUCTURAL_STAGE_MISSING_GEOMETRY:{','.join(sorted(missing))}"
        )
    return export_geometry_stage(
        output_dir,
        "o2-house-structural.usda",
        {
            semantic_id: item.geometry.shared_geometry
            for semantic_id, item in selected.items()
        },
        {semantic_id: item.interaction_role for semantic_id, item in selected.items()},
    )
