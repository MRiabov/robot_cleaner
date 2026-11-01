"""Compile reference-derived decorative bars inside fixed glazing units."""

from __future__ import annotations

from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)

_GRIDDED_ASSEMBLIES = {
    "dublin-operable-windows": ("house.window.front.centre-west",),
    "tralee-reference-07": ("house.window.front.centre-west",),
}
_BAR_FACE_WIDTH_M = 0.025
_BAR_DEPTH_M = 0.012


def compile_between_glass_window_grids(
    objects: list[SceneObject], profile_id: str
) -> list[SceneObject]:
    """Add Georgian-style visual bars without creating extra pane surfaces.

    These are bars encapsulated by the glazing unit, rather than structural
    mullions or exterior astragals.  They therefore inherit the pane as their
    semantic parent but remain visual-only, non-colliding, and non-cleanable.
    """
    assembly_ids = _GRIDDED_ASSEMBLIES.get(profile_id, ())
    if not assembly_ids:
        return objects

    compiled = list(objects)
    panes = tuple(
        item
        for item in objects
        if item.scene_object_type is SceneObjectType.PANE
        and any(
            item.semantic_id.startswith(f"{assembly_id}.pane")
            for assembly_id in assembly_ids
        )
    )
    for pane in panes:
        geometry = _box(pane)
        vertical_count = 1 if geometry.size_x_m >= 0.42 else 0
        horizontal_count = 3 if geometry.size_z_m >= 1.0 else 2
        for index in range(vertical_count):
            compiled.append(
                _grid_member(
                    pane,
                    f"vertical.{index}",
                    geometry.center_x_m,
                    geometry.center_z_m,
                    _BAR_FACE_WIDTH_M,
                    geometry.size_z_m,
                )
            )
        for index in range(horizontal_count):
            fraction = (index + 1) / (horizontal_count + 1)
            compiled.append(
                _grid_member(
                    pane,
                    f"horizontal.{index}",
                    geometry.center_x_m,
                    geometry.center_z_m
                    - geometry.size_z_m / 2.0
                    + geometry.size_z_m * fraction,
                    geometry.size_x_m,
                    _BAR_FACE_WIDTH_M,
                )
            )
    return compiled


def _grid_member(
    pane: SceneObject,
    suffix: str,
    center_x_m: float,
    center_z_m: float,
    size_x_m: float,
    size_z_m: float,
) -> SceneObject:
    geometry = _box(pane)
    # Genesis's diagnostic glass material is deliberately opaque.  Put the
    # non-physical visual proxy 1 mm ahead of its front face so the encapsulated
    # pattern remains reviewable without changing its collision/cleaning class.
    visual_plane_y_m = (
        geometry.center_y_m - geometry.size_y_m / 2.0 - _BAR_DEPTH_M / 2.0 - 0.001
    )
    return _scene_object(
        f"{pane.semantic_id}.decorative-grid.{suffix}",
        SceneObjectType.WINDOW_FRAME,
        center_x_m,
        visual_plane_y_m,
        center_z_m,
        size_x_m,
        min(_BAR_DEPTH_M, geometry.size_y_m),
        size_z_m,
        MountingSurfaceMaterial.UPVC,
        parent_id=pane.semantic_id,
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        owner=pane.owner,
        tags=(
            "decorative-window-member",
            "between-glass-grid",
            "non-colliding-grid",
            "georgian-grid",
        ),
    )


def _box(item: SceneObject) -> BoxGeometry:
    if not isinstance(item.geometry, BoxGeometry):
        raise ValueError("O4_DECORATIVE_GRID_REQUIRES_BOX_PANE")
    return item.geometry
