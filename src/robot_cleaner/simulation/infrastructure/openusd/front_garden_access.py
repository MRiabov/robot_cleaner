"""O5 front-garden and access geometry composed with the reviewed house scene."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.complex_glazing import (
    export_o4_complex_glazing_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
    export_geometry_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.street_base import (
    O1_NATIVE_TERRAIN_REGION_IDS,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

O5_NATIVE_TERRAIN_REGION_IDS = O1_NATIVE_TERRAIN_REGION_IDS | frozenset(
    {
        "garden.bed",
        "garden.lawn.front",
        "access.side-passage",
        "terrain.entrance-path",
        "terrain.front-gate-path",
    }
)
"""Frontage regions whose visible face is the one native terrain.

The neutral boxes retain stable ownership and bounds for compilation, but they
must not become raised visual slabs or duplicate ground entities in the backend.
Paths and passages are at-grade material regions painted into the terrain;
landings, pavers, steps, and edging remain explicit structural/decorative
objects above it.
"""

_O5_PREFIXES = (
    "access.",
    "job_site_edge.",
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
        "job_site_edge.front-wall",
        "job_site_edge.west.front-wall",
        "garden.bed",
        "garden.retaining-edge",
        "terrain.entrance-path",
        "terrain.front-gate-path",
    }
)


def export_o5_front_garden_access_openusd_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdSidecar:
    """Export the complete front-access assembly with its O1--O4 context.

    O5 is deliberately an integrated OpenUSD stage: a gate, retaining edge, job
    site edge, path, and driveway are only reviewable beside their owning house
    front elevation and the public street.  Rear structures, vegetation,
    vehicles, and clutter stay out of this selection; those are owned by O6--O8.
    """
    o4 = export_o4_complex_glazing_openusd_stage(
        specification, output_dir / "o4-context"
    )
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
            "O5_FRONT_GARDEN_ACCESS_OPENUSD_STAGE_MISSING_GEOMETRY:"
            + ",".join(sorted(missing))
        )
    return export_geometry_openusd_stage(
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
