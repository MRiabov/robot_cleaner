"""O6 side, rear, and backyard stage export."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.front_garden_access import (
    O5_TERRAIN_BOUND_SURFACE_IDS,
    export_o5_front_garden_access_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdStageSidecar,
    export_geometry_stage,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

_O6_IDS = frozenset(
    {
        "garden.deck",
        "garden.rear-ground",
        "garden.retaining-edge",
        "garden.water-exclusion",
        "boundary.west.rear-wall",
        "rear.shed",
        "rear.greenhouse",
        "rear.utility",
    }
)
_O6_PREFIXES = (
    "access.side-passage",
    "access.rear-door-landing",
    "boundary.rear.",
    "garden.deck",
    "garden.raised-bed",
    "garden.rear-ground",
    "garden.water-exclusion",
    "rear.",
)

O6_TERRAIN_BOUND_SURFACE_IDS = O5_TERRAIN_BOUND_SURFACE_IDS | frozenset(
    {"garden.rear-ground"}
)


def export_o6_backyard_access_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdStageSidecar:
    """Export O6 geometry with the complete O1--O5 property context visible."""
    o5 = export_o5_front_garden_access_stage(specification, output_dir / "o5-context")
    by_id = {item.semantic_id: item for item in specification.objects}
    selected_ids = {entry.semantic_id for entry in o5.entries} | _O6_IDS
    selected_ids.update(
        identifier for identifier in by_id if identifier.startswith(_O6_PREFIXES)
    )
    if missing := _O6_IDS - set(by_id):
        raise ValueError(
            "O6_BACKYARD_STAGE_MISSING_GEOMETRY:" + ",".join(sorted(missing))
        )
    return export_geometry_stage(
        output_dir,
        "o6-backyard-access.usda",
        {
            identifier: by_id[identifier].geometry.shared_geometry
            for identifier in sorted(selected_ids)
        },
        {
            identifier: by_id[identifier].interaction_role
            for identifier in sorted(selected_ids)
        },
    )
