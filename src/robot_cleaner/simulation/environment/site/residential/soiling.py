"""Deterministic visual window-soiling proxies and exact pane-local truth."""

from __future__ import annotations

from hashlib import sha256

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    InteractionRole,
    PolygonPaneGeometry,
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
)
from robot_cleaner.domain.residential_openings import (
    PaneSoilingClass,
    PaneSoilingRegion,
    ResidentialPaneSoiling,
)

_SOILING_CLASSES = (
    PaneSoilingClass.LIGHT_FILM,
    PaneSoilingClass.MODERATE_FILM,
    PaneSoilingClass.HEAVY_FILM,
    PaneSoilingClass.ADHERED_SPOT,
)
_REGION_SIZES = {
    PaneSoilingClass.LIGHT_FILM: ((0.18, 0.18),),
    PaneSoilingClass.MODERATE_FILM: ((0.26, 0.28),),
    PaneSoilingClass.HEAVY_FILM: ((0.30, 0.32), (0.18, 0.20)),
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


def compile_window_soiling(
    objects: list[SceneObject], seed: int
) -> tuple[list[SceneObject], tuple[ResidentialPaneSoiling, ...]]:
    """Add four dirty-window strata while retaining clean negative examples."""
    cleanable_panes = tuple(
        item
        for item in objects
        if item.kind is SceneObjectKind.PANE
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
                pane.geometry.world_bounds.minimum.z_m
                for pane in panes_by_window[window_id]
            ),
            reverse=True,
        )[: len(_SOILING_CLASSES) + 1]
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
                _region(seed, pane.semantic_id, width, height, index)
                for index, (width, height) in enumerate(_REGION_SIZES[soiling_class])
            )
            visuals = tuple(
                _visual_object(pane, region, soiling_class, index)
                for index, region in enumerate(regions)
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
                    visual_object_ids=tuple(visual.semantic_id for visual in visuals),
                )
            )
    return generated_objects, tuple(sorted(assignments, key=lambda item: item.pane_id))


def _region(
    seed: int, pane_id: str, width: float, height: float, region_index: int
) -> PaneSoilingRegion:
    digest = _digest(seed, f"{pane_id}:{region_index}")
    half_start = 0.0 if region_index % 2 == 0 else 0.5
    half_width = 0.5
    center_u = half_start + width / 2.0 + (digest[0] / 255.0) * (half_width - width)
    center_v = height / 2.0 + (digest[1] / 255.0) * (1.0 - height)
    return PaneSoilingRegion(
        u_min=center_u - width / 2.0,
        v_min=center_v - height / 2.0,
        u_max=center_u + width / 2.0,
        v_max=center_v + height / 2.0,
    )


def _visual_object(
    pane: SceneObject,
    region: PaneSoilingRegion,
    soiling_class: PaneSoilingClass,
    region_index: int,
) -> SceneObject:
    geometry = pane.geometry
    if not isinstance(geometry, BoxGeometry):
        raise ValueError(f"PANE_SOILING_RECTANGULAR_PANE_REQUIRED:{pane.semantic_id}")
    facade = _facade(pane)
    center_u = (region.u_min + region.u_max) / 2.0 - 0.5
    center_v = (region.v_min + region.v_max) / 2.0 - 0.5
    width_fraction = region.u_max - region.u_min
    height_fraction = region.v_max - region.v_min
    if facade in {"front", "rear"}:
        outward = -1.0 if facade == "front" else 1.0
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
        outward = 1.0 if facade == "east" else -1.0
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
    rendered_geometry: BoxGeometry | PolygonPaneGeometry = visual_geometry
    if soiling_class is PaneSoilingClass.ADHERED_SPOT:
        rendered_geometry = _adhered_spot_geometry(visual_geometry, facade)
    return SceneObject(
        semantic_id=f"{pane.semantic_id}.soiling.{region_index}",
        kind=SceneObjectKind.PANE_SOILING,
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        geometry=rendered_geometry,
        material=SurfaceMaterial.SOIL,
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


def _window_id(pane_id: str) -> str:
    return pane_id.split(".pane", maxsplit=1)[0]


def _adhered_spot_geometry(bounds: BoxGeometry, facade: str) -> PolygonPaneGeometry:
    """Turn the truth box into a recognisable irregular visual deposit proxy."""
    width_m = bounds.size_y_m if facade in {"east", "west"} else bounds.size_x_m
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
        yaw_deg={"front": 0.0, "rear": 180.0, "east": 90.0, "west": -90.0}[facade],
    )


def _facade(pane: SceneObject) -> str:
    matches = tuple(
        tag.removesuffix("-glazing")
        for tag in pane.tags
        if tag.endswith("-glazing")
        and tag.removesuffix("-glazing") in {"front", "rear", "east", "west"}
    )
    if len(matches) != 1:
        raise ValueError(f"PANE_SOILING_FACADE_INVALID:{pane.semantic_id}")
    return matches[0]


def _digest(seed: int, semantic_id: str) -> bytes:
    return sha256(f"{seed}:{semantic_id}".encode()).digest()
