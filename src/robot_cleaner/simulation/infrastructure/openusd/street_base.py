"""O1 street/base geometry compiled through the common OpenUSD delivery seam."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.shared.geometry.primitives.primitives import (
    OrientedBox,
    Transform3D,
    Vec3,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
    export_geometry_openusd_stage,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec, SceneObjectType

O1_STREET_BASE_KINDS = frozenset(
    {
        SceneObjectType.ROAD,
        SceneObjectType.FOOTPATH,
        SceneObjectType.DRAIN,
        SceneObjectType.DRIVEWAY,
        SceneObjectType.PATH,
        SceneObjectType.LAWN,
    }
)

# These broad, traversable finishes are material regions on the authoritative
# native height field. Their neutral boxes retain ownership/bounds metadata,
# but Genesis must not create a second raised slab over the same terrain.
O1_NATIVE_TERRAIN_REGION_IDS = frozenset(
    {
        "job_site.road",
        "reference.street.side-road",
        "reference.access.side-drive",
        "reference.garden.lawn",
        "reference.terrain.gravel",
        "job_site.driveway.crossing",
        "terrain.driveway",
    }
)


def export_o1_street_base_openusd_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdSidecar:
    """Export street/lot base primitives while the height field remains native Genesis terrain."""
    selected = {
        item.semantic_id: item
        for item in specification.objects
        if item.scene_object_type in O1_STREET_BASE_KINDS
        or item.semantic_id == "house.foundation.plinth"
        or item.semantic_id.startswith("job_site.grade.")
    }
    if "job_site.road" not in selected or "terrain.entrance-path" not in selected:
        raise ValueError("O1_STREET_BASE_MISSING_REQUIRED_GEOMETRY")
    geometry = {
        semantic_id: _oriented_box(item.geometry)
        for semantic_id, item in selected.items()
        if isinstance(item.geometry, BoxGeometry)
    }
    if len(geometry) != len(selected):
        raise ValueError("O1_UNSUPPORTED_BASE_GEOMETRY")
    return export_geometry_openusd_stage(
        output_dir,
        "o1-street-base.usda",
        geometry,
        {semantic_id: item.interaction_role for semantic_id, item in selected.items()},
    )


def _oriented_box(box: BoxGeometry) -> OrientedBox:
    return OrientedBox(
        size_x_m=box.size_x_m,
        size_y_m=box.size_y_m,
        size_z_m=box.size_z_m,
        transform=Transform3D(
            translation=Vec3(
                x_m=box.center_x_m, y_m=box.center_y_m, z_m=box.center_z_m
            ),
            roll_deg=box.roll_deg,
            pitch_deg=box.pitch_deg,
            yaw_deg=box.yaw_deg,
        ),
    )
