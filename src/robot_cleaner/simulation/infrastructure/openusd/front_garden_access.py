"""O5 front-garden and access geometry composed with the reviewed house scene."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.complex_glazing import (
    export_o4_complex_glazing_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdStageSidecar,
    export_geometry_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.street_base import (
    O1_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

O5_TERRAIN_BOUND_SURFACE_IDS = O1_TERRAIN_BOUND_SURFACE_IDS | frozenset(
    {
        "garden.bed",
        "garden.lawn.front",
        "access.side-passage",
        "terrain.entrance-path",
        "terrain.front-gate-path",
    }
)
"""Frontage regions whose visible surface is the one native terrain.

The neutral boxes retain stable ownership and bounds for compilation, but they
must not become raised visual slabs or duplicate ground entities in Genesis.
Paths and passages are at-grade material regions painted into the terrain;
landings, pavers, steps, and edging remain explicit structural/decorative
objects above it.
"""

_O5_PREFIXES = (
    "access.",
    "boundary.",
    "garden.bed",
    "garden.lawn",
    "garden.lightwell",
    "garden.planter.front",
    "garden.retaining-edge",
    "terrain.front-gate-path",
)
_O5_REQUIRED_IDS = frozenset(
    {
        "access.front-gate",
        "boundary.front-wall",
        "boundary.west.front-wall",
        "garden.bed",
        "garden.retaining-edge",
        "terrain.entrance-path",
        "terrain.front-gate-path",
    }
)


def export_o5_front_garden_access_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdStageSidecar:
    """Export the complete front-access assembly with its O1--O4 context.

    O5 is deliberately an integrated stage: a gate, retaining edge, boundary,
    path, and driveway are only reviewable when their owning house facade and
    the public street remain visible.  Rear structures, vegetation, vehicles,
    and clutter stay out of this selection; those are owned by O6--O8.
    """
    o4 = export_o4_complex_glazing_stage(specification, output_dir / "o4-context")
    by_id = {item.semantic_id: item for item in specification.objects}
    selected_ids = {entry.semantic_id for entry in o4.entries}
    selected_ids.update(
        identifier
        for identifier in by_id
        if identifier.startswith(_O5_PREFIXES)
        and not identifier.startswith("access.side-passage.")
    )
    if missing := _O5_REQUIRED_IDS - selected_ids:
        raise ValueError(
            "O5_FRONT_GARDEN_ACCESS_STAGE_MISSING_GEOMETRY:" + ",".join(sorted(missing))
        )
    return export_geometry_stage(
        output_dir,
        "o5-front-garden-access.usda",
        {
            identifier: by_id[identifier].geometry.shared_geometry
            for identifier in sorted(selected_ids)
        },
        {
            identifier: by_id[identifier].interaction_role
            for identifier in sorted(selected_ids)
        },
    )
