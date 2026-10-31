"""Mostly-fixed seeded O9 street and neighbourhood context assemblies."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from random import Random

from robot_cleaner.simulation.scene.features.house_structure.shell import (
    build_neighbour_shell,
)
from robot_cleaner.simulation.scene.features.street_base.context_property import (
    ContextPropertyResult,
    build_context_property,
)
from robot_cleaner.simulation.scene.features.vegetation.models import (
    VegetationForm,
    VegetationGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.construction.objects import (
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.materials import SurfaceMaterial
from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialSiteTopology,
    StreetContextVariant,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectKind,
)


@dataclass(frozen=True)
class NeighbourhoodContextResult:
    """Neutral O9 objects plus the exact seeded choices retained in the manifest."""

    objects: tuple[SceneObject, ...]
    decisions: tuple[str, ...]


def build_site_neighbourhood_context(
    topology: ResidentialSiteTopology,
    seed: int,
    profile_id: str,
    variant: StreetContextVariant | None,
) -> NeighbourhoodContextResult:
    """Select bounded O9 context or the legacy two-shell compatibility context."""
    if variant is not None:
        return build_neighbourhood_context(topology, seed, profile_id, variant)
    road_center_y_m = topology.lot_origin.y_m - (
        topology.kerb_width_m
        + topology.verge_width_m
        + topology.footpath_width_m
        + topology.road_width_m / 2.0
    )
    objects = (
        *build_neighbour_shell(
            "neighbour.house.west", topology.neighbour_west_offset_m, 12.0
        ),
        *build_neighbour_shell(
            "neighbour.house.east", topology.neighbour_east_offset_m, 12.0
        ),
        _scene_object(
            "street.utility-pole",
            SceneObjectKind.UTILITY,
            InteractionRole.KINEMATIC_VISUAL,
            -2.0,
            road_center_y_m,
            3.0,
            0.3,
            0.3,
            6.0,
            None,
            "public",
            tags=("street", "overhead"),
        ),
    )
    return NeighbourhoodContextResult(
        objects=objects,
        decisions=("street_context:legacy-lightweight",),
    )


@dataclass(frozen=True)
class _ContextLayout:
    """One bounded arrangement; values are reviewed scene grammar, not survey data."""

    city: str
    open_green: bool = False
    bungalow_houses: bool = False
    marked_road: bool = False
    traffic_calming: bool = False
    overhead_wires: bool = False
    curved_ends: bool = False
    tree_count: int = 2
    close_end: bool = False
    inner_urban: bool = False


_LAYOUTS: dict[StreetContextVariant, _ContextLayout] = {
    StreetContextVariant.DUBLIN_CLOSE: _ContextLayout(
        city="dublin", tree_count=3, close_end=True
    ),
    StreetContextVariant.DUBLIN_DISTRIBUTOR: _ContextLayout(
        city="dublin",
        marked_road=True,
        overhead_wires=True,
        tree_count=3,
    ),
    StreetContextVariant.DUBLIN_INNER_URBAN: _ContextLayout(
        city="dublin",
        marked_road=True,
        overhead_wires=True,
        inner_urban=True,
        tree_count=1,
    ),
    StreetContextVariant.DUBLIN_GREEN_EDGE: _ContextLayout(
        city="dublin", open_green=True, tree_count=4
    ),
    StreetContextVariant.TRALEE_ESTATE_COURT: _ContextLayout(
        city="tralee",
        traffic_calming=True,
        tree_count=2,
        close_end=True,
    ),
    StreetContextVariant.TRALEE_GREEN_EDGE: _ContextLayout(
        city="tralee",
        open_green=True,
        curved_ends=True,
        tree_count=4,
    ),
    StreetContextVariant.TRALEE_BUNGALOW_ESTATE: _ContextLayout(
        city="tralee",
        bungalow_houses=True,
        traffic_calming=True,
        tree_count=2,
    ),
    StreetContextVariant.TRALEE_TREE_AVENUE: _ContextLayout(
        city="tralee",
        open_green=True,
        curved_ends=True,
        tree_count=6,
    ),
}


def build_neighbourhood_context(
    topology: ResidentialSiteTopology,
    seed: int,
    profile_id: str,
    variant: StreetContextVariant | None,
) -> NeighbourhoodContextResult:
    """Build deterministic external context entirely outside the task envelope.

    The eight arrangements are intentionally mostly fixed. A seed changes only
    bounded appearance and occupancy choices so review remains tractable and
    generation cannot drift into an unbounded procedural-city problem.
    """
    selected = variant or _select_variant(profile_id, seed)
    layout = _LAYOUTS[selected]
    objects: list[SceneObject] = []
    road_center_y_m = topology.lot_origin.y_m - (
        topology.kerb_width_m
        + topology.verge_width_m
        + topology.footpath_width_m
        + topology.road_width_m / 2.0
    )
    far_road_edge_y_m = road_center_y_m - topology.road_width_m / 2.0
    lot_center_x_m = topology.lot_origin.x_m + topology.lot_width_m / 2.0
    spacing_m = 10.2 if layout.inner_urban else 13.0 if layout.bungalow_houses else 11.8
    property_results: list[ContextPropertyResult] = []
    canonical_offset = seed % 5
    customer_row_y_m = topology.lot_origin.y_m + topology.front_setback_m + 3.2
    ordinal = 0
    for side, direction in (("west", -1.0), ("east", 1.0)):
        for index in range(1, 6):
            ordinal += 1
            result = build_context_property(
                f"context.property.customer-row.{side}.{index}",
                lot_center_x_m + direction * spacing_m * index,
                customer_row_y_m,
                faces_positive_y=False,
                scene_seed=seed,
                variant=selected,
                layout=layout,
                canonical_height=(ordinal + canonical_offset) % 5 != 0,
                outside_side=side,
                outside_edge_x_m=(
                    min(topology.lot_origin.x_m - 0.2, -0.7)
                    if side == "west"
                    else max(
                        topology.lot_origin.x_m + topology.lot_width_m + 0.2,
                        12.7,
                    )
                ),
            )
            property_results.append(result)
            objects.extend(result.objects)

    street_span_m = topology.lot_width_m + 10.0 * spacing_m + 12.0
    if layout.open_green:
        green_depth_m = 9.0
        objects.append(
            _scene_object(
                "context.public-green",
                SceneObjectKind.LAWN,
                InteractionRole.KINEMATIC_VISUAL,
                lot_center_x_m,
                far_road_edge_y_m - green_depth_m / 2.0 - 0.8,
                0.03,
                street_span_m,
                green_depth_m,
                0.06,
                SurfaceMaterial.GRASS,
                "public",
                tags=_context_tags(selected, "public-green", "open-edge"),
            )
        )
    else:
        opposite_y_m = far_road_edge_y_m - 7.0
        for index in range(1, 11):
            result = build_context_property(
                f"context.property.opposite-row.{index}",
                lot_center_x_m + (index - 5.5) * spacing_m,
                opposite_y_m,
                faces_positive_y=True,
                scene_seed=seed,
                variant=selected,
                layout=layout,
                canonical_height=(index + canonical_offset) % 5 != 0,
            )
            property_results.append(result)
            objects.extend(result.objects)

    objects.extend(
        _street_furniture(
            topology,
            seed,
            selected,
            layout,
            lot_center_x_m=lot_center_x_m,
            road_center_y_m=road_center_y_m,
            far_road_edge_y_m=far_road_edge_y_m,
            street_span_m=street_span_m,
        )
    )
    decisions = (
        f"street_context:{selected}",
        f"street_context_city:{layout.city}",
        "street_context_customer_row_left:5",
        "street_context_customer_row_right:5",
        f"street_context_opposite:{'public-green' if layout.open_green else 'house-row'}",
        f"street_context_opposite_houses:{0 if layout.open_green else 10}",
        f"street_context_open_green:{layout.open_green}",
        f"street_context_bungalow_houses:{layout.bungalow_houses}",
        f"street_context_marked_road:{layout.marked_road}",
        f"street_context_traffic_calming:{layout.traffic_calming}",
        f"street_context_overhead_wires:{layout.overhead_wires}",
        f"street_context_curved_ends:{layout.curved_ends}",
        f"street_context_tree_count:{layout.tree_count}",
        "street_context_lane_base_z_m:0.000",
        "street_context_canonical_height_ratio:0.800",
        "street_context_role:KINEMATIC_VISUAL",
        *(decision for result in property_results for decision in result.decisions),
    )
    return NeighbourhoodContextResult(tuple(objects), decisions)


def _continued_street_geometry(
    topology: ResidentialSiteTopology,
    *,
    road_center_y_m: float,
    street_span_m: float,
    tags: tuple[str, ...],
) -> tuple[SceneObject, ...]:
    """Continue O1 street layers outside the active property's x envelope."""
    segment_length_m = (street_span_m - topology.lot_width_m - 1.2) / 2.0
    west_center_x_m = topology.lot_origin.x_m - 0.6 - segment_length_m / 2.0
    east_center_x_m = (
        topology.lot_origin.x_m + topology.lot_width_m + 0.6 + segment_length_m / 2.0
    )
    near_direction = 1.0
    layers = (
        (
            "road",
            SceneObjectKind.ROAD,
            road_center_y_m,
            topology.road_width_m,
            0.10,
            SurfaceMaterial.TARMAC,
        ),
        *(
            (
                f"kerb.{edge}",
                SceneObjectKind.FOOTPATH,
                road_center_y_m
                + direction
                * (topology.road_width_m / 2.0 + topology.kerb_width_m / 2.0),
                topology.kerb_width_m,
                0.16,
                SurfaceMaterial.CONCRETE,
            )
            for edge, direction in (("near", near_direction), ("far", -near_direction))
        ),
        *(
            (
                f"verge.{edge}",
                SceneObjectKind.LAWN,
                road_center_y_m
                + direction
                * (
                    topology.road_width_m / 2.0
                    + topology.kerb_width_m
                    + topology.verge_width_m / 2.0
                ),
                topology.verge_width_m,
                0.06,
                SurfaceMaterial.GRASS,
            )
            for edge, direction in (("near", near_direction), ("far", -near_direction))
        ),
        *(
            (
                f"footpath.{edge}",
                SceneObjectKind.FOOTPATH,
                road_center_y_m
                + direction
                * (
                    topology.road_width_m / 2.0
                    + topology.kerb_width_m
                    + topology.verge_width_m
                    + topology.footpath_width_m / 2.0
                ),
                topology.footpath_width_m,
                0.10,
                SurfaceMaterial.PAVING,
            )
            for edge, direction in (("near", near_direction), ("far", -near_direction))
        ),
    )
    objects: list[SceneObject] = []
    for side, center_x_m in (("west", west_center_x_m), ("east", east_center_x_m)):
        for layer_id, kind, center_y_m, width_y_m, height_m, material in layers:
            if width_y_m <= 0.0:
                continue
            objects.append(
                _scene_object(
                    f"context.street.{side}.{layer_id}",
                    kind,
                    InteractionRole.KINEMATIC_VISUAL,
                    center_x_m,
                    center_y_m,
                    height_m / 2.0,
                    segment_length_m,
                    width_y_m,
                    height_m,
                    material,
                    "public",
                    tags=(*tags, "continued-street-geometry", side),
                )
            )
        drain_x_m = center_x_m + (segment_length_m * 0.24)
        objects.append(
            _scene_object(
                f"context.street.{side}.drain",
                SceneObjectKind.DRAIN,
                InteractionRole.KINEMATIC_VISUAL,
                drain_x_m,
                road_center_y_m + topology.road_width_m / 2.0 - 0.20,
                0.10,
                0.55,
                0.35,
                0.04,
                SurfaceMaterial.METAL,
                "public",
                tags=(*tags, "street-drainage", side),
            )
        )
    return tuple(objects)


def _street_furniture(
    topology: ResidentialSiteTopology,
    seed: int,
    variant: StreetContextVariant,
    layout: _ContextLayout,
    *,
    lot_center_x_m: float,
    road_center_y_m: float,
    far_road_edge_y_m: float,
    street_span_m: float,
) -> tuple[SceneObject, ...]:
    random = Random(f"m8-o9-street-furniture:{variant}:{seed}")
    objects: list[SceneObject] = []
    tags = _context_tags(variant, "street-furniture")
    objects.extend(
        _continued_street_geometry(
            topology,
            road_center_y_m=road_center_y_m,
            street_span_m=street_span_m,
            tags=tags,
        )
    )
    if layout.marked_road:
        for index, x_m in enumerate(
            (lot_center_x_m - 8.0, lot_center_x_m, lot_center_x_m + 8.0)
        ):
            objects.append(
                _scene_object(
                    f"context.road-marking.{index + 1}",
                    SceneObjectKind.ROAD,
                    InteractionRole.KINEMATIC_VISUAL,
                    x_m,
                    road_center_y_m,
                    0.115,
                    3.6,
                    0.10,
                    0.02,
                    SurfaceMaterial.UPVC,
                    "public",
                    tags=(*tags, "center-marking"),
                )
            )
    if layout.traffic_calming:
        objects.append(
            _scene_object(
                "context.traffic-calming.table",
                SceneObjectKind.ROAD,
                InteractionRole.KINEMATIC_VISUAL,
                lot_center_x_m + 8.5,
                road_center_y_m,
                0.12,
                1.4,
                topology.road_width_m,
                0.14,
                SurfaceMaterial.PAVING,
                "public",
                tags=(*tags, "raised-table"),
            )
        )
    for index, x_m in enumerate((lot_center_x_m - 9.0, lot_center_x_m + 10.0)):
        pole_id = f"context.streetlight.{index + 1}"
        pole_y_m = road_center_y_m + topology.road_width_m / 2.0 + 0.45
        objects.extend(
            (
                _scene_object(
                    pole_id,
                    SceneObjectKind.UTILITY,
                    InteractionRole.KINEMATIC_VISUAL,
                    x_m,
                    pole_y_m,
                    3.2,
                    0.18,
                    0.18,
                    6.4,
                    SurfaceMaterial.METAL,
                    "public",
                    tags=(*tags, "streetlight-pole"),
                ),
                _scene_object(
                    f"{pole_id}.arm",
                    SceneObjectKind.UTILITY,
                    InteractionRole.KINEMATIC_VISUAL,
                    x_m + 0.45,
                    pole_y_m,
                    6.25,
                    0.9,
                    0.12,
                    0.12,
                    SurfaceMaterial.METAL,
                    "public",
                    parent_id=pole_id,
                    tags=(*tags, "streetlight-arm"),
                ),
            )
        )
    if layout.overhead_wires:
        wire_y_m = road_center_y_m + topology.road_width_m / 2.0 + 0.75
        for index, z_m in enumerate((5.7, 5.95, 6.2)):
            objects.append(
                _scene_object(
                    f"context.overhead-wire.{index + 1}",
                    SceneObjectKind.OVERHEAD_WIRE,
                    InteractionRole.KINEMATIC_VISUAL,
                    lot_center_x_m,
                    wire_y_m,
                    z_m,
                    topology.lot_width_m + 24.0,
                    0.035,
                    0.035,
                    SurfaceMaterial.METAL,
                    "public",
                    tags=(*tags, "overhead-utility"),
                )
            )
    tree_span_m = topology.lot_width_m + 12.0
    for index in range(layout.tree_count):
        fraction = (index + 1) / (layout.tree_count + 1)
        x_m = lot_center_x_m - tree_span_m / 2.0 + fraction * tree_span_m
        x_m += random.choice((-0.35, 0.0, 0.35))
        y_m = far_road_edge_y_m - (2.2 if layout.open_green else 1.5)
        objects.extend(_street_tree(index + 1, x_m, y_m, seed, variant))
    for index, x_offset_m in enumerate((-5.0, 6.0)):
        objects.append(
            _scene_object(
                f"context.parked-vehicle.{index + 1}",
                SceneObjectKind.VEHICLE,
                InteractionRole.KINEMATIC_VISUAL,
                lot_center_x_m + x_offset_m,
                road_center_y_m + random.choice((-0.75, 0.75)),
                0.70,
                1.80,
                4.35,
                1.40,
                None,
                "public",
                protected=True,
                tags=(*tags, "parked-context-vehicle", "asset-family:sedan"),
            )
        )
    if layout.curved_ends:
        for side, direction in (("west", -1.0), ("east", 1.0)):
            objects.append(
                _scene_object(
                    f"context.road-extension.{side}",
                    SceneObjectKind.ROAD,
                    InteractionRole.KINEMATIC_VISUAL,
                    lot_center_x_m + direction * (topology.lot_width_m / 2.0 + 14.0),
                    road_center_y_m - 1.3,
                    0.05,
                    14.0,
                    topology.road_width_m,
                    0.10,
                    SurfaceMaterial.TARMAC,
                    "public",
                    yaw_deg=direction * 10.0,
                    tags=(*tags, "curved-continuation", side),
                )
            )
    if layout.close_end:
        objects.append(
            _scene_object(
                "context.close-end",
                SceneObjectKind.ROAD,
                InteractionRole.KINEMATIC_VISUAL,
                lot_center_x_m + topology.lot_width_m / 2.0 + 11.0,
                road_center_y_m,
                0.05,
                5.0,
                topology.road_width_m + 4.0,
                0.10,
                SurfaceMaterial.TARMAC,
                "public",
                tags=(*tags, "terminal-road"),
            )
        )
    return tuple(objects)


def _street_tree(
    index: int,
    x_m: float,
    y_m: float,
    seed: int,
    variant: StreetContextVariant,
) -> tuple[SceneObject, ...]:
    root_id = f"context.street-tree.{index}"
    tags = _context_tags(variant, "street-tree", "outside-task-interaction-region")
    members = (
        ("root", SceneObjectKind.TREE_ROOT, VegetationForm.ROOT, 0.08, 1.5, 1.5, 0.25),
        (
            "trunk",
            SceneObjectKind.TREE_TRUNK,
            VegetationForm.TRUNK,
            2.0,
            0.48,
            0.48,
            4.0,
        ),
        (
            "branch.1",
            SceneObjectKind.TREE_BRANCH,
            VegetationForm.BRANCH,
            3.7,
            2.4,
            0.36,
            0.34,
        ),
        (
            "canopy",
            SceneObjectKind.TREE_CANOPY,
            VegetationForm.CANOPY,
            5.1,
            3.8,
            3.6,
            3.0,
        ),
    )
    result: list[SceneObject] = []
    for member_index, (suffix, kind, form, z_m, sx_m, sy_m, sz_m) in enumerate(members):
        semantic_id = f"{root_id}.{suffix}"
        result.append(
            SceneObject(
                semantic_id=semantic_id,
                scene_object_kind=kind,
                interaction_role=InteractionRole.KINEMATIC_VISUAL,
                geometry=VegetationGeometry(
                    center_x_m=x_m,
                    center_y_m=y_m,
                    center_z_m=z_m,
                    size_x_m=sx_m,
                    size_y_m=sy_m,
                    size_z_m=sz_m,
                    form=form,
                    variation_seed=_stable_seed(seed + member_index, semantic_id),
                ),
                material=(
                    SurfaceMaterial.TIMBER
                    if kind
                    in {
                        SceneObjectKind.TREE_ROOT,
                        SceneObjectKind.TREE_TRUNK,
                        SceneObjectKind.TREE_BRANCH,
                    }
                    else SurfaceMaterial.GRASS
                ),
                owner="public",
                parent_id=(None if suffix in {"root", "trunk"} else f"{root_id}.trunk"),
                protected=True,
                tags=tags,
            )
        )
    return tuple(result)


def _select_variant(profile_id: str, seed: int) -> StreetContextVariant:
    if profile_id.startswith("dublin-"):
        candidates = (
            StreetContextVariant.DUBLIN_CLOSE,
            StreetContextVariant.DUBLIN_DISTRIBUTOR,
            StreetContextVariant.DUBLIN_INNER_URBAN,
            StreetContextVariant.DUBLIN_GREEN_EDGE,
        )
    elif profile_id.startswith("tralee-"):
        candidates = (
            StreetContextVariant.TRALEE_ESTATE_COURT,
            StreetContextVariant.TRALEE_GREEN_EDGE,
            StreetContextVariant.TRALEE_BUNGALOW_ESTATE,
            StreetContextVariant.TRALEE_TREE_AVENUE,
        )
    else:
        candidates = tuple(StreetContextVariant)
    random = Random(f"m8-o9-context-selection:{profile_id}:{seed}")
    return random.choice(candidates)


def _context_tags(variant: StreetContextVariant, *tags: str) -> tuple[str, ...]:
    return (
        "neighbourhood",
        "street-context",
        "outside-task-interaction-region",
        f"street-context:{variant}",
        *tags,
    )


def _stable_seed(seed: int, semantic_id: str) -> int:
    digest = sha256(f"{seed}:{semantic_id}".encode()).digest()
    return int.from_bytes(digest[:4], "big")
