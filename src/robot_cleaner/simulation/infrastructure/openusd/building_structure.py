"""O2 structural-house geometry composed with the merged O1 street base."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
    export_geometry_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.street_base import (
    O1_STREET_BASE_KINDS,
)
from robot_cleaner.simulation.scene.features.interior_dressing.interior_background import (
    validate_interior_background,
)
from robot_cleaner.simulation.scene.models import (
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)

_O2_KINDS = frozenset(
    {
        SceneObjectType.HOUSE,
        SceneObjectType.ELEVATION_WALL,
        # Apertures are physical house-shell members, not optional decorative
        # assets.  O2 must carry them through USD so Genesis can show and
        # inspect the real glazing and entrance assembly.
        SceneObjectType.PANE,
        SceneObjectType.DOOR,
        SceneObjectType.WINDOW_FRAME,
        SceneObjectType.WINDOW_SILL,
        SceneObjectType.STEP,
        SceneObjectType.ROOF,
        SceneObjectType.ROOF_RIDGE,
        SceneObjectType.ROOF_FASCIA,
        SceneObjectType.ROOF_SOFFIT,
        SceneObjectType.GABLE,
        SceneObjectType.CHIMNEY,
        SceneObjectType.GUTTER,
        SceneObjectType.DOWNPIPE,
        SceneObjectType.EXTENSION,
        SceneObjectType.INTERIOR_BACKDROP,
        SceneObjectType.CURTAIN,
        SceneObjectType.LAMP,
        SceneObjectType.INTERIOR_DECOR,
    }
)


def export_o2_house_structural_openusd_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdSidecar:
    """Export only O1 ground plus O2 house structure through the common OpenUSD seam."""
    selected = {
        item.semantic_id: item
        for item in specification.objects
        if _is_o1_structural_context(item)
        or (
            item.owner == "property_owner"
            and item.scene_object_type in _O2_KINDS
            and item.semantic_id.startswith(("house.", "rear.extension"))
        )
        # Only architectural entrance rails belong in the structural-house
        # pass.  Generic frontage/job site edge railings are reviewed by their
        # owning job site scene object batch.
        or "entrance-handrail" in item.tags
        or "settlement-attachment" in item.tags
        or item.semantic_id.startswith("house.adjoining.west.")
        or item.semantic_id == "house.foundation.plinth"
    }
    required = {
        "job_site.road",
        "terrain.entrance-path",
        "house.main",
        "house.roof.west",
    }
    if missing := required - set(selected):
        raise ValueError(
            f"O2_STRUCTURAL_STAGE_MISSING_GEOMETRY:{','.join(sorted(missing))}"
        )
    _validate_structural_relationships(selected)
    validate_interior_background(selected.values())
    return export_geometry_openusd_stage(
        output_dir,
        "o2-house-structural.usda",
        {
            semantic_id: item.geometry.shared_geometry
            for semantic_id, item in selected.items()
        },
        {semantic_id: item.interaction_role for semantic_id, item in selected.items()},
    )


def _is_o1_structural_context(item: SceneObject) -> bool:
    """Keep later garden/access objects out of the O2 review atlas slot."""
    return item.scene_object_type in O1_STREET_BASE_KINDS and (
        item.semantic_id.startswith(("job_site.", "reference."))
        or item.semantic_id in {"terrain.driveway", "terrain.entrance-path"}
    )


def _validate_structural_relationships(objects: dict[str, SceneObject]) -> None:
    """Refuse with a reason on O2 attachment geometry before USD or Genesis exists."""
    house = objects["house.main"].geometry.world_frame_bounds
    foundation = objects.get("house.foundation.plinth")
    if foundation is None or not _same_supported_footprint(
        house, foundation.geometry.world_frame_bounds
    ):
        raise ValueError("O2_STRUCTURAL_FOUNDATION_JOIN_INVALID")

    roofs = tuple(
        item.geometry.world_frame_bounds
        for item in objects.values()
        if item.scene_object_type is SceneObjectType.ROOF
        and item.semantic_id.startswith("house.roof.")
    )
    if not roofs or not _bounds_union_covers_plan(roofs, house):
        raise ValueError("O2_STRUCTURAL_ROOF_PLAN_EXTENT_INVALID")

    extension = objects.get("rear.extension")
    extension_roof = objects.get("rear.extension.roof")
    if extension is not None:
        extension_bounds = extension.geometry.world_frame_bounds
        if (
            not house.maximum.y_m - 0.30
            <= extension_bounds.minimum.y_m
            <= (house.maximum.y_m + 0.20)
        ):
            raise ValueError("O2_STRUCTURAL_EXTENSION_JOIN_INVALID")
        if extension_roof is None or not _bounds_covers_plan(
            extension_roof.geometry.world_frame_bounds,
            extension_bounds,
            tolerance_m=0.05,
        ):
            raise ValueError("O2_STRUCTURAL_EXTENSION_ROOF_PLAN_EXTENT_INVALID")

    _validate_drainage(objects, roofs)


def _validate_drainage(
    objects: dict[str, SceneObject], roof_bounds: tuple[Bounds3D, ...]
) -> None:
    gutters = tuple(
        item
        for item in objects.values()
        if item.scene_object_type is SceneObjectType.GUTTER
        and item.semantic_id.startswith("house.gutter.")
    )
    roof_min_z_m = min(bounds.minimum.z_m for bounds in roof_bounds)
    roof_max_z_m = max(bounds.maximum.z_m for bounds in roof_bounds)
    for gutter in gutters:
        bounds = gutter.geometry.world_frame_bounds
        if (
            bounds.minimum.z_m > roof_max_z_m + 0.05
            or bounds.maximum.z_m < roof_min_z_m - 0.05
        ):
            raise ValueError("O2_STRUCTURAL_DRAINAGE_JOIN_INVALID")
    for downpipe in (
        item
        for item in objects.values()
        if item.scene_object_type is SceneObjectType.DOWNPIPE
        and item.semantic_id.startswith("house.downpipe.")
    ):
        elevation = "front" if ".front." in downpipe.semantic_id else "rear"
        candidates = tuple(
            gutter.geometry.world_frame_bounds
            for gutter in gutters
            if f".{elevation}" in gutter.semantic_id
        )
        pipe = downpipe.geometry.world_frame_bounds
        if not candidates or not any(
            pipe.maximum.z_m >= gutter.minimum.z_m
            and pipe.minimum.x_m <= gutter.maximum.x_m
            and pipe.maximum.x_m >= gutter.minimum.x_m
            and pipe.minimum.y_m <= gutter.maximum.y_m + 0.05
            and pipe.maximum.y_m >= gutter.minimum.y_m - 0.05
            for gutter in candidates
        ):
            raise ValueError("O2_STRUCTURAL_DRAINAGE_JOIN_INVALID")


def _same_supported_footprint(house: Bounds3D, foundation: Bounds3D) -> bool:
    return (
        _bounds_covers_plan(foundation, house)
        and abs(foundation.maximum.z_m - house.maximum.z_m) <= 1.0e-6
    )


def _bounds_union_covers_plan(bounds: tuple[Bounds3D, ...], target: Bounds3D) -> bool:
    return _intervals_cover(
        tuple((item.minimum.x_m, item.maximum.x_m) for item in bounds),
        target.minimum.x_m,
        target.maximum.x_m,
    ) and _intervals_cover(
        tuple((item.minimum.y_m, item.maximum.y_m) for item in bounds),
        target.minimum.y_m,
        target.maximum.y_m,
    )


def _intervals_cover(
    intervals: tuple[tuple[float, float], ...], minimum: float, maximum: float
) -> bool:
    cursor = minimum
    for start, end in sorted(intervals):
        if end < cursor:
            continue
        if start > cursor + 1.0e-6:
            return False
        cursor = max(cursor, end)
        if cursor >= maximum:
            return True
    return False


def _bounds_covers_plan(
    bounds: Bounds3D, target: Bounds3D, *, tolerance_m: float = 0.0
) -> bool:
    return (
        bounds.minimum.x_m <= target.minimum.x_m + tolerance_m
        and bounds.maximum.x_m >= target.maximum.x_m - tolerance_m
        and bounds.minimum.y_m <= target.minimum.y_m + tolerance_m
        and bounds.maximum.y_m >= target.maximum.y_m - tolerance_m
    )
