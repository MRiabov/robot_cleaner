"""Repeatable visual window-soiling proxies and exact pane-local truth."""

from __future__ import annotations

from hashlib import sha256

from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.openings.models import (
    PaneSoilingClass,
    PaneSoilingRegion,
    ResidentialPaneSoiling,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)

_SOILING_CLASSES = (
    PaneSoilingClass.LIGHT_FILM,
    PaneSoilingClass.MODERATE_FILM,
    PaneSoilingClass.HEAVY_FILM,
    PaneSoilingClass.ADHERED_SPOT,
)
_REGION_SIZES = {
    # Film is a distributed field of bounded deposits rather than one opaque
    # rectangle. Counts remain below the window-aggregate member budget.
    PaneSoilingClass.LIGHT_FILM: (
        (0.10, 0.14),
        (0.08, 0.11),
        (0.07, 0.09),
    ),
    PaneSoilingClass.MODERATE_FILM: (
        (0.14, 0.19),
        (0.12, 0.16),
        (0.10, 0.14),
        (0.08, 0.12),
    ),
    PaneSoilingClass.HEAVY_FILM: (
        (0.18, 0.24),
        (0.16, 0.21),
        (0.14, 0.18),
        (0.12, 0.16),
        (0.10, 0.14),
    ),
    PaneSoilingClass.ADHERED_SPOT: ((0.18, 0.22),),
}
_SEVERITIES = {
    PaneSoilingClass.LIGHT_FILM: 0.25,
    PaneSoilingClass.MODERATE_FILM: 0.50,
    PaneSoilingClass.HEAVY_FILM: 0.80,
    PaneSoilingClass.ADHERED_SPOT: 0.95,
}
_EXTRA_PASSES = {
    PaneSoilingClass.LIGHT_FILM: 1,
    PaneSoilingClass.MODERATE_FILM: 1,
    PaneSoilingClass.HEAVY_FILM: 2,
    PaneSoilingClass.ADHERED_SPOT: 2,
}
_VISUAL_THICKNESS_M = 0.004
_VISUAL_OFFSET_M = 0.001
FILM_INSTANCE_COUNT = 10


def compile_window_soiling(
    objects: list[SceneObject], seed: int
) -> tuple[list[SceneObject], tuple[ResidentialPaneSoiling, ...]]:
    """Add four dirty-window severity classes while retaining clean negative examples."""
    cleanable_panes = tuple(
        item
        for item in objects
        if item.scene_object_type is SceneObjectType.PANE
        and item.semantic_id.startswith("house.window.")
        and "cleanable" in item.tags
        and "complex-glazing" not in item.tags
        and "non-target" not in item.tags
    )
    panes_by_window: dict[str, list[SceneObject]] = {}
    for pane in cleanable_panes:
        panes_by_window.setdefault(_window_id(pane.semantic_id), []).append(pane)
    if len(panes_by_window) <= len(_SOILING_CLASSES):
        raise ValueError("PANE_SOILING_CLEAN_WINDOW_EXAMPLE_MISSING")

    elevated_window_pool = tuple(
        sorted(
            panes_by_window,
            key=lambda window_id: min(
                pane.geometry.world_frame_bounds.minimum.z_m
                for pane in panes_by_window[window_id]
            ),
            reverse=True,
        )[: len(_SOILING_CLASSES)]
    )
    selected_windows = tuple(
        sorted(
            elevated_window_pool,
            key=lambda window_id: _digest(seed, window_id),
        )[: len(_SOILING_CLASSES)]
    )
    generated_objects = list(objects)
    assignments: list[ResidentialPaneSoiling] = []
    for window_id, soiling_class in zip(
        selected_windows, _SOILING_CLASSES, strict=True
    ):
        for pane in sorted(
            panes_by_window[window_id], key=lambda item: item.semantic_id
        ):
            regions = tuple(
                _region(
                    seed,
                    pane.semantic_id,
                    width,
                    height,
                    index,
                    len(_REGION_SIZES[soiling_class]),
                )
                for index, (width, height) in enumerate(_REGION_SIZES[soiling_class])
            )
            visuals = (
                tuple(
                    _adhered_visual_scene_object(pane, region, soiling_class, index)
                    for index, region in enumerate(regions)
                )
                if soiling_class is PaneSoilingClass.ADHERED_SPOT
                else _film_visual_objects(pane, soiling_class)
            )
            generated_objects.extend(visuals)
            assignments.append(
                ResidentialPaneSoiling(
                    generation_seed=seed,
                    pane_id=pane.semantic_id,
                    window_id=window_id,
                    soiling_class=soiling_class,
                    severity=_SEVERITIES[soiling_class],
                    regions=regions,
                    extra_pass_count=_EXTRA_PASSES[soiling_class],
                    extra_scrub_required=(
                        soiling_class is PaneSoilingClass.ADHERED_SPOT
                    ),
                    visual_scene_object_ids=tuple(
                        visual.semantic_id for visual in visuals
                    ),
                )
            )
    return generated_objects, tuple(sorted(assignments, key=lambda item: item.pane_id))


def _region(
    seed: int,
    pane_id: str,
    width: float,
    height: float,
    region_index: int,
    region_count: int,
) -> PaneSoilingRegion:
    digest = _digest(seed, f"{pane_id}:{region_index}")
    cell_width = 1.0 / region_count
    cell_start = region_index * cell_width
    center_u = cell_start + width / 2.0 + (digest[0] / 255.0) * (cell_width - width)
    center_v = height / 2.0 + (digest[1] / 255.0) * (1.0 - height)
    return PaneSoilingRegion(
        u_min=center_u - width / 2.0,
        v_min=center_v - height / 2.0,
        u_max=center_u + width / 2.0,
        v_max=center_v + height / 2.0,
    )


def _adhered_visual_scene_object(
    pane: SceneObject,
    region: PaneSoilingRegion,
    soiling_class: PaneSoilingClass,
    region_index: int,
) -> SceneObject:
    geometry = pane.geometry
    if not isinstance(geometry, BoxGeometry):
        raise ValueError(f"PANE_SOILING_RECTANGULAR_PANE_REQUIRED:{pane.semantic_id}")
    elevation = _elevation(pane)
    center_u = (region.u_min + region.u_max) / 2.0 - 0.5
    center_v = (region.v_min + region.v_max) / 2.0 - 0.5
    width_fraction = region.u_max - region.u_min
    height_fraction = region.v_max - region.v_min
    if elevation in {"front", "rear"}:
        outward = -1.0 if elevation == "front" else 1.0
        visual_geometry = BoxGeometry(
            center_x_m=geometry.center_x_m + center_u * geometry.size_x_m,
            center_y_m=geometry.center_y_m
            + outward
            * (geometry.size_y_m / 2.0 + _VISUAL_THICKNESS_M / 2.0 + _VISUAL_OFFSET_M),
            center_z_m=geometry.center_z_m + center_v * geometry.size_z_m,
            size_x_m=geometry.size_x_m * width_fraction,
            size_y_m=_VISUAL_THICKNESS_M,
            size_z_m=geometry.size_z_m * height_fraction,
        )
    else:
        outward = 1.0 if elevation == "east" else -1.0
        visual_geometry = BoxGeometry(
            center_x_m=geometry.center_x_m
            + outward
            * (geometry.size_x_m / 2.0 + _VISUAL_THICKNESS_M / 2.0 + _VISUAL_OFFSET_M),
            center_y_m=geometry.center_y_m + center_u * geometry.size_y_m,
            center_z_m=geometry.center_z_m + center_v * geometry.size_z_m,
            size_x_m=_VISUAL_THICKNESS_M,
            size_y_m=geometry.size_y_m * width_fraction,
            size_z_m=geometry.size_z_m * height_fraction,
        )
    return SceneObject(
        semantic_id=f"{pane.semantic_id}.soiling.{region_index}",
        scene_object_type=SceneObjectType.PANE_SOILING,
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        geometry=_adhered_spot_geometry(visual_geometry, elevation),
        material=MountingSurfaceMaterial.SOIL,
        owner=pane.owner,
        parent_id=pane.semantic_id,
        protected=True,
        reachable=False,
        tags=(
            "pane-soiling",
            f"pane-soiling-{soiling_class.value.lower()}",
            "transform-derived",
        ),
    )


def _film_visual_objects(
    pane: SceneObject, soiling_class: PaneSoilingClass
) -> tuple[SceneObject, ...]:
    """Place one film whose runtime mesh owns ten removable texture cells."""
    geometry = pane.geometry
    if not isinstance(geometry, BoxGeometry):
        raise ValueError(f"PANE_SOILING_RECTANGULAR_PANE_REQUIRED:{pane.semantic_id}")
    elevation = _elevation(pane)
    if elevation in {"front", "rear"}:
        outward = -1.0 if elevation == "front" else 1.0
        visual_geometry = BoxGeometry(
            center_x_m=geometry.center_x_m,
            center_y_m=geometry.center_y_m
            + outward
            * (geometry.size_y_m / 2.0 + _VISUAL_THICKNESS_M / 2.0 + _VISUAL_OFFSET_M),
            center_z_m=geometry.center_z_m,
            size_x_m=geometry.size_x_m,
            size_y_m=_VISUAL_THICKNESS_M,
            size_z_m=geometry.size_z_m,
        )
    else:
        outward = 1.0 if elevation == "east" else -1.0
        visual_geometry = BoxGeometry(
            center_x_m=geometry.center_x_m
            + outward
            * (geometry.size_x_m / 2.0 + _VISUAL_THICKNESS_M / 2.0 + _VISUAL_OFFSET_M),
            center_y_m=geometry.center_y_m,
            center_z_m=geometry.center_z_m,
            size_x_m=_VISUAL_THICKNESS_M,
            size_y_m=geometry.size_y_m,
            size_z_m=geometry.size_z_m,
        )
    return (
        SceneObject(
            semantic_id=f"{pane.semantic_id}.soiling.film",
            scene_object_type=SceneObjectType.PANE_SOILING,
            interaction_role=InteractionRole.KINEMATIC_VISUAL,
            geometry=visual_geometry,
            material=MountingSurfaceMaterial.SOIL,
            owner=pane.owner,
            parent_id=pane.semantic_id,
            protected=True,
            reachable=False,
            tags=(
                "pane-soiling",
                f"pane-soiling-{soiling_class.value.lower()}",
                "pane-soiling-textured-film",
                "pane-soiling-ten-removal-instances",
                "texture-ambientcg-fingerprints009",
                "transform-derived",
            ),
        ),
    )


def _window_id(pane_id: str) -> str:
    return pane_id.split(".pane", maxsplit=1)[0]


def _adhered_spot_geometry(bounds: BoxGeometry, elevation: str) -> PolygonPaneGeometry:
    """Turn the truth box into a recognisable irregular visual deposit proxy."""
    width_m = bounds.size_y_m if elevation in {"east", "west"} else bounds.size_x_m
    height_m = bounds.size_z_m
    return PolygonPaneGeometry(
        center_x_m=bounds.center_x_m,
        center_y_m=bounds.center_y_m,
        center_z_m=bounds.center_z_m,
        vertices_xz_m=(
            (-0.35 * width_m, -0.50 * height_m),
            (0.15 * width_m, -0.42 * height_m),
            (0.48 * width_m, -0.10 * height_m),
            (0.28 * width_m, 0.12 * height_m),
            (0.38 * width_m, 0.45 * height_m),
            (-0.05 * width_m, 0.32 * height_m),
            (-0.40 * width_m, 0.48 * height_m),
            (-0.48 * width_m, 0.05 * height_m),
        ),
        thickness_m=_VISUAL_THICKNESS_M,
        yaw_deg={"front": 0.0, "rear": 180.0, "east": 90.0, "west": -90.0}[elevation],
    )


def removed_soiling_visual_ids(
    assignment: ResidentialPaneSoiling, *, completed_passes: int, total_passes: int
) -> frozenset[str]:
    """Return the film strips cleared by repeatable left-to-right passes."""
    if total_passes <= 0:
        raise ValueError("PANE_SOILING_TOTAL_PASSES_INVALID")
    if not 0 <= completed_passes <= total_passes:
        raise ValueError("PANE_SOILING_COMPLETED_PASSES_INVALID")
    removed_count = int(
        len(soiling_instance_ids(assignment)) * completed_passes / total_passes
    )
    return removed_soiling_instance_ids(assignment, completed_instances=removed_count)


def removed_soiling_instance_ids(
    assignment: ResidentialPaneSoiling, *, completed_instances: int
) -> frozenset[str]:
    """Remove stable texture instances individually in their authored order."""
    instance_ids = soiling_instance_ids(assignment)
    if not 0 <= completed_instances <= len(instance_ids):
        raise ValueError("PANE_SOILING_COMPLETED_INSTANCES_INVALID")
    return frozenset(instance_ids[:completed_instances])


def soiling_instance_ids(assignment: ResidentialPaneSoiling) -> tuple[str, ...]:
    """Return stable sub-entity removal IDs without inflating the scene graph."""
    if assignment.soiling_class is PaneSoilingClass.ADHERED_SPOT:
        return assignment.visual_scene_object_ids
    visual_id = assignment.visual_scene_object_ids[0]
    return tuple(
        f"{visual_id}.instance.{index}" for index in range(FILM_INSTANCE_COUNT)
    )


def _elevation(pane: SceneObject) -> str:
    matches = tuple(
        tag.removesuffix("-glazing")
        for tag in pane.tags
        if tag.endswith("-glazing")
        and tag.removesuffix("-glazing") in {"front", "rear", "east", "west"}
    )
    if len(matches) != 1:
        raise ValueError(f"PANE_SOILING_ELEVATION_INVALID:{pane.semantic_id}")
    return matches[0]


def _digest(seed: int, semantic_id: str) -> bytes:
    return sha256(f"{seed}:{semantic_id}".encode()).digest()
