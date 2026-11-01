"""Compile exact O3 rectangular-pane truth from architectural geometry."""

from __future__ import annotations

from math import cos, isclose, radians, sin

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.shared.geometry.primitives.primitives import Transform3D, Vec3
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.openings.models import (
    PaneCleanability,
    ResidentialPaneSurface,
)
from robot_cleaner.simulation.scene.features.openings.surfaces import (
    PaneSurfaceOutline,
)
from robot_cleaner.simulation.scene.features.openings.window_grid import (
    rectangular_window_grid,
    window_grid_weights,
)
from robot_cleaner.simulation.scene.models import SceneObject, SceneObjectType


def compile_o3_pane_surfaces(
    objects: tuple[SceneObject, ...],
) -> tuple[ResidentialPaneSurface, ...]:
    """Return repeatable exact truth for ordinary rectangular O3 windows.

    O4 projected, shaped, open, and decorative glazing stays outside this
    authority even when it is represented by a box. This prevents an O4 tag or
    the legacy ``reachable`` field from entering the counted job attempts.
    """
    surfaces = (
        _compile_rectangular_pane_surface(item)
        for item in objects
        if item.scene_object_type is SceneObjectType.PANE
        and item.semantic_id.startswith("house.window.")
        and "cleanable" in item.tags
        and "complex-glazing" not in item.tags
        and "non-target" not in item.tags
    )
    return tuple(sorted(surfaces, key=lambda item: item.pane_id))


def invalid_o3_window_partitions(
    objects: tuple[SceneObject, ...],
) -> tuple[str, ...]:
    """Return assemblies whose panes and physical members do not close the opening."""
    by_id = {item.semantic_id: item for item in objects}
    window_ids = sorted(
        {
            item.semantic_id.split(".pane", maxsplit=1)[0]
            for item in objects
            if item.scene_object_type is SceneObjectType.PANE
            and item.semantic_id.startswith("house.window.")
            and "cleanable" in item.tags
            and "complex-glazing" not in item.tags
        }
    )
    return tuple(
        window_id
        for window_id in window_ids
        if not _window_partition_matches(window_id, objects, by_id)
    )


def _window_partition_matches(
    window_id: str,
    objects: tuple[SceneObject, ...],
    by_id: dict[str, SceneObject],
) -> bool:
    panes = tuple(
        item
        for item in objects
        if item.scene_object_type is SceneObjectType.PANE
        and item.semantic_id.startswith(f"{window_id}.pane")
    )
    edges = tuple(
        by_id.get(f"{window_id}.frame.{edge}")
        for edge in ("west", "east", "bottom", "top")
    )
    resolved_edges = tuple(edge for edge in edges if edge is not None)
    if not panes or len(resolved_edges) != len(edges):
        return False
    if not all(
        isinstance(item.geometry, BoxGeometry) for item in (*panes, *resolved_edges)
    ):
        return False
    elevation = _elevation_from_tags(panes[0])
    lateral_axis = "y" if elevation in {"east", "west"} else "x"
    west, east, bottom, _top = edges
    assert west is not None and east is not None and bottom is not None
    assert isinstance(west.geometry, BoxGeometry)
    assert isinstance(east.geometry, BoxGeometry)
    assert isinstance(bottom.geometry, BoxGeometry)
    clear_width_m = _lateral_size(bottom.geometry, lateral_axis) - 2.0 * _lateral_size(
        west.geometry, lateral_axis
    )
    clear_height_m = west.geometry.size_z_m - 2.0 * bottom.geometry.size_z_m
    variant_tags = {tag for tag in panes[0].tags if tag in _GRID_VARIANTS}
    if len(variant_tags) != 1:
        return False
    variant = variant_tags.pop()
    column_weights, row_weights = window_grid_weights(variant)
    grid = rectangular_window_grid(
        clear_width_m,
        clear_height_m,
        column_weights=column_weights,
        row_weights=row_weights,
        mullion_width_m=0.075,
        transom_height_m=0.075,
    )
    center_lateral_m = _lateral_center(bottom.geometry, lateral_axis)
    center_z_m = west.geometry.center_z_m
    actual_cells = sorted(
        (
            _lateral_center(item.geometry, lateral_axis) - center_lateral_m,
            item.geometry.center_z_m - center_z_m,
            _lateral_size(item.geometry, lateral_axis),
            item.geometry.size_z_m,
        )
        for item in panes
        if isinstance(item.geometry, BoxGeometry)
    )
    expected_cells = sorted(
        (
            cell.center_u_m,
            cell.center_v_m,
            cell.width_m,
            cell.height_m,
        )
        for cell in grid.cells
    )
    if len(panes) != len(grid.cells) or not all(
        isclose(actual, expected, rel_tol=0.0, abs_tol=1e-6)
        for actual_cell, expected_cell in zip(actual_cells, expected_cells, strict=True)
        for actual, expected in zip(actual_cell, expected_cell, strict=True)
    ):
        return False
    mullions = tuple(
        item for item in objects if item.semantic_id.startswith(f"{window_id}.mullion.")
    )
    transoms = tuple(
        item for item in objects if item.semantic_id.startswith(f"{window_id}.transom.")
    )
    return len(mullions) == len(grid.mullions) and len(transoms) == len(grid.transoms)


def _compile_rectangular_pane_surface(pane: SceneObject) -> ResidentialPaneSurface:
    geometry = pane.geometry
    if not isinstance(geometry, BoxGeometry):
        raise ValueError(f"O3_RECTANGULAR_PANE_GEOMETRY_REQUIRED:{pane.semantic_id}")
    elevation = _elevation_from_tags(pane)
    yaw_deg = _elevation_yaw_deg(elevation)
    width_m = geometry.size_y_m if elevation in {"east", "west"} else geometry.size_x_m
    half_width_m = width_m / 2.0
    half_height_m = geometry.size_z_m / 2.0
    outward_normal = _outward_normal(yaw_deg)
    job_site_edge = PaneSurfaceOutline(
        pane_id=pane.semantic_id,
        vertices=(
            PanePoint(x_m=-half_width_m, y_m=-half_height_m),
            PanePoint(x_m=half_width_m, y_m=-half_height_m),
            PanePoint(x_m=half_width_m, y_m=half_height_m),
            PanePoint(x_m=-half_width_m, y_m=half_height_m),
        ),
        transform=Transform3D(
            translation=Vec3(
                x_m=geometry.center_x_m,
                y_m=geometry.center_y_m,
                z_m=geometry.center_z_m,
            ),
            roll_deg=90.0,
            yaw_deg=yaw_deg,
        ),
        outward_normal=outward_normal,
    )
    return ResidentialPaneSurface(
        pane_id=pane.semantic_id,
        window_id=pane.semantic_id.split(".pane", maxsplit=1)[0],
        elevation_id=f"house.elevation.{elevation}",
        pane_surface_outline=job_site_edge,
        approach_vector=outward_normal,
        cleanability=PaneCleanability.CLEANABLE,
    )


def _elevation_from_tags(pane: SceneObject) -> str:
    facades = tuple(
        tag.removesuffix("-glazing")
        for tag in pane.tags
        if tag.endswith("-glazing")
        and tag.removesuffix("-glazing") in {"front", "rear", "east", "west"}
    )
    if len(facades) != 1:
        raise ValueError(f"O3_PANE_ELEVATION_OWNERSHIP_INVALID:{pane.semantic_id}")
    return facades[0]


def _elevation_yaw_deg(elevation: str) -> float:
    return {"front": 0.0, "east": 90.0, "rear": 180.0, "west": -90.0}[elevation]


def _outward_normal(yaw_deg: float) -> Vec3:
    yaw_rad = radians(yaw_deg)
    return Vec3(x_m=sin(yaw_rad), y_m=-cos(yaw_rad), z_m=0.0)


def _lateral_center(geometry: BoxGeometry, axis: str) -> float:
    return geometry.center_y_m if axis == "y" else geometry.center_x_m


def _lateral_size(geometry: BoxGeometry, axis: str) -> float:
    return geometry.size_y_m if axis == "y" else geometry.size_x_m


_GRID_VARIANTS = {
    "two-over-two",
    "three-light",
    "picture-with-sidelights",
    "four-light",
    "sash-two-part",
    "toplight-over-pair",
    "three-row",
    "unequal-vertical-narrow-east",
    "unequal-vertical-narrow-west",
}
