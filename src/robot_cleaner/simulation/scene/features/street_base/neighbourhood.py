"""Mostly-fixed seeded O9 street and neighbourhood context assemblies."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from random import Random

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D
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
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialJobSiteTopology,
    SettlementFamily,
    StreetContextVariant,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)


@dataclass(frozen=True)
class NeighbourhoodContextResult:
    """Neutral O9 objects plus the exact seeded choices retained in the manifest."""

    objects: tuple[SceneObject, ...]
    decisions: tuple[str, ...]


def adjoining_width_m_for(
    topology: ResidentialJobSiteTopology, attached_west: bool
) -> float | None:
    """Return the adjoining-house width when the subject shares its west wall."""
    if not attached_west:
        return None
    return 5.4 if topology.settlement_family is SettlementFamily.SEMI_DETACHED else 4.7


def build_job_site_neighbourhood_context(
    topology: ResidentialJobSiteTopology,
    seed: int,
    profile_id: str,
    variant: StreetContextVariant | None,
    *,
    active_house_bounds: Bounds3D | None = None,
    adjoining_width_m: float | None = None,
) -> NeighbourhoodContextResult:
    """Select bounded O9 context or the legacy two-shell compatibility context.

    `active_house_bounds` lets the legacy shell abut the adjoining house
    instead of the lot sample's offset, which ignored the adjoining width and
    could put the neighbour shell through the shared party wall.
    """
    if variant is not None:
        return build_neighbourhood_context(topology, seed, profile_id, variant)
    west_shell_x_m = topology.neighbour_west_offset_m
    if active_house_bounds is not None and adjoining_width_m is not None:
        # The house bounds are still in the neutral build frame; the active
        # house is translated onto the lot afterwards while the context shell
        # is not.  The adjoining outer wall is 0.30 m thick, so abut its west
        # face, not its centre line.
        west_shell_x_m = (
            active_house_bounds.minimum.x_m
            + topology.house_translation.x_m
            - adjoining_width_m
            - 0.15
            - 3.6
            - 0.10
        )
    road_center_y_m = topology.lot_origin.y_m - (
        topology.kerb_width_m
        + topology.verge_width_m
        + topology.footpath_width_m
        + topology.road_width_m / 2.0
    )
    objects = (
        *build_neighbour_shell("neighbour.house.west", west_shell_x_m, 12.0),
        *build_neighbour_shell(
            "neighbour.house.east", topology.neighbour_east_offset_m, 12.0
        ),
        _scene_object(
            "street.utility-column",
            SceneObjectType.UTILITY,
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
class _ContextArrangement:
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


_LAYOUTS: dict[StreetContextVariant, _ContextArrangement] = {
    StreetContextVariant.DUBLIN_CLOSE: _ContextArrangement(
        city="dublin", tree_count=3, close_end=True
    ),
    StreetContextVariant.DUBLIN_DISTRIBUTOR: _ContextArrangement(
        city="dublin",
        marked_road=True,
        overhead_wires=True,
        tree_count=3,
    ),
    StreetContextVariant.DUBLIN_INNER_URBAN: _ContextArrangement(
        city="dublin",
        marked_road=True,
        overhead_wires=True,
        inner_urban=True,
        tree_count=1,
    ),
    StreetContextVariant.DUBLIN_GREEN_EDGE: _ContextArrangement(
        city="dublin", open_green=True, tree_count=4
    ),
    StreetContextVariant.TRALEE_ESTATE_COURT: _ContextArrangement(
        city="tralee",
        traffic_calming=True,
        tree_count=2,
        close_end=True,
    ),
    StreetContextVariant.TRALEE_GREEN_EDGE: _ContextArrangement(
        city="tralee",
        open_green=True,
        curved_ends=True,
        tree_count=4,
    ),
    StreetContextVariant.TRALEE_BUNGALOW_ESTATE: _ContextArrangement(
        city="tralee",
        bungalow_houses=True,
        traffic_calming=True,
        tree_count=2,
    ),
    StreetContextVariant.TRALEE_TREE_AVENUE: _ContextArrangement(
        city="tralee",
        open_green=True,
        curved_ends=True,
        tree_count=6,
    ),
}


def build_neighbourhood_context(
    topology: ResidentialJobSiteTopology,
    seed: int,
    profile_id: str,
    variant: StreetContextVariant | None,
) -> NeighbourhoodContextResult:
    """Build repeatable external context entirely outside the task envelope.

    The eight arrangements are intentionally mostly fixed. A seed changes only
    bounded appearance and occupancy choices so review remains tractable and
    generation cannot drift into an unbounded procedural-city problem.
    """
    selected = variant or _select_variant(profile_id, seed)
    scene_arrangement = _LAYOUTS[selected]
    objects: list[SceneObject] = []
    road_center_y_m = topology.lot_origin.y_m - (
        topology.kerb_width_m
        + topology.verge_width_m
        + topology.footpath_width_m
        + topology.road_width_m / 2.0
    )
    far_road_edge_y_m = road_center_y_m - topology.road_width_m / 2.0
    lot_center_x_m = topology.lot_origin.x_m + topology.lot_width_m / 2.0
    spacing_m = (
        10.2
        if scene_arrangement.inner_urban
        else 13.0
        if scene_arrangement.bungalow_houses
        else 11.8
    )
    property_results: list[ContextPropertyResult] = []
    canonical_offset = seed % 5
    property_owner_row_y_m = topology.lot_origin.y_m + topology.front_setback_m + 3.2
    ordinal = 0
    for side, direction in (("west", -1.0), ("east", 1.0)):
        for index in range(1, 6):
            ordinal += 1
            result = build_context_property(
                f"context.property.neighbour-row.{side}.{index}",
                lot_center_x_m + direction * spacing_m * index,
                property_owner_row_y_m,
                faces_positive_y=False,
                scene_seed=seed,
                variant=selected,
                scene_arrangement=scene_arrangement,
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
    if scene_arrangement.open_green:
        green_depth_m = 9.0
        objects.append(
            _scene_object(
                "context.public-green",
                SceneObjectType.LAWN,
                InteractionRole.KINEMATIC_VISUAL,
                lot_center_x_m,
                far_road_edge_y_m - green_depth_m / 2.0 - 0.8,
                0.03,
                street_span_m,
                green_depth_m,
                0.06,
                MountingSurfaceMaterial.GRASS,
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
                scene_arrangement=scene_arrangement,
                canonical_height=(index + canonical_offset) % 5 != 0,
            )
            property_results.append(result)
            objects.extend(result.objects)

    objects.extend(
        _street_furniture(
            topology,
            seed,
            selected,
            scene_arrangement,
            lot_center_x_m=lot_center_x_m,
            road_center_y_m=road_center_y_m,
            far_road_edge_y_m=far_road_edge_y_m,
            street_span_m=street_span_m,
        )
    )
    decisions = (
        f"street_context:{selected}",
        f"street_context_city:{scene_arrangement.city}",
        "street_context_property_owner_row_left:5",
        "street_context_property_owner_row_right:5",
        f"street_context_opposite:{'public-green' if scene_arrangement.open_green else 'house-row'}",
        f"street_context_opposite_houses:{0 if scene_arrangement.open_green else 10}",
        f"street_context_open_green:{scene_arrangement.open_green}",
        f"street_context_bungalow_houses:{scene_arrangement.bungalow_houses}",
        f"street_context_marked_road:{scene_arrangement.marked_road}",
        f"street_context_traffic_calming:{scene_arrangement.traffic_calming}",
        f"street_context_overhead_wires:{scene_arrangement.overhead_wires}",
        f"street_context_curved_ends:{scene_arrangement.curved_ends}",
        f"street_context_tree_count:{scene_arrangement.tree_count}",
        "street_context_lane_base_z_m:0.000",
        "street_context_canonical_height_ratio:0.800",
        "street_context_role:KINEMATIC_VISUAL",
        *(decision for result in property_results for decision in result.decisions),
    )
    return NeighbourhoodContextResult(tuple(objects), decisions)


def _continued_street_geometry(
    topology: ResidentialJobSiteTopology,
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
            SceneObjectType.ROAD,
            road_center_y_m,
            topology.road_width_m,
            0.10,
            MountingSurfaceMaterial.TARMAC,
        ),
        *(
            (
                f"kerb.{edge}",
                SceneObjectType.FOOTPATH,
                road_center_y_m
                + direction
                * (topology.road_width_m / 2.0 + topology.kerb_width_m / 2.0),
                topology.kerb_width_m,
                0.16,
                MountingSurfaceMaterial.CONCRETE,
            )
            for edge, direction in (("near", near_direction), ("far", -near_direction))
        ),
        *(
            (
                f"verge.{edge}",
                SceneObjectType.LAWN,
                road_center_y_m
                + direction
                * (
                    topology.road_width_m / 2.0
                    + topology.kerb_width_m
                    + topology.verge_width_m / 2.0
                ),
                topology.verge_width_m,
                0.06,
                MountingSurfaceMaterial.GRASS,
            )
            for edge, direction in (("near", near_direction), ("far", -near_direction))
        ),
        *(
            (
                f"footpath.{edge}",
                SceneObjectType.FOOTPATH,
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
                MountingSurfaceMaterial.PAVING,
            )
            for edge, direction in (("near", near_direction), ("far", -near_direction))
        ),
    )
    objects: list[SceneObject] = []
    for side, center_x_m in (("west", west_center_x_m), ("east", east_center_x_m)):
        for layer_id, type, center_y_m, width_y_m, height_m, material in layers:
            if width_y_m <= 0.0:
                continue
            objects.append(
                _scene_object(
                    f"context.street.{side}.{layer_id}",
                    type,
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
                SceneObjectType.DRAIN,
                InteractionRole.KINEMATIC_VISUAL,
                drain_x_m,
                road_center_y_m + topology.road_width_m / 2.0 - 0.20,
                0.10,
                0.55,
                0.35,
                0.04,
                MountingSurfaceMaterial.METAL,
                "public",
                tags=(*tags, "street-drainage", side),
            )
        )
    return tuple(objects)


def _street_furniture(
    topology: ResidentialJobSiteTopology,
    seed: int,
    variant: StreetContextVariant,
    scene_arrangement: _ContextArrangement,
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
    if scene_arrangement.marked_road:
        for index, x_m in enumerate(
            (lot_center_x_m - 8.0, lot_center_x_m, lot_center_x_m + 8.0)
        ):
            objects.append(
                _scene_object(
                    f"context.road-marking.{index + 1}",
                    SceneObjectType.ROAD,
                    InteractionRole.KINEMATIC_VISUAL,
                    x_m,
                    road_center_y_m,
                    0.115,
                    3.6,
                    0.10,
                    0.02,
                    MountingSurfaceMaterial.UPVC,
                    "public",
                    tags=(*tags, "center-marking"),
                )
            )
    if scene_arrangement.traffic_calming:
        objects.append(
            _scene_object(
                "context.traffic-calming.table",
                SceneObjectType.ROAD,
                InteractionRole.KINEMATIC_VISUAL,
                lot_center_x_m + 8.5,
                road_center_y_m,
                0.12,
                1.4,
                topology.road_width_m,
                0.14,
                MountingSurfaceMaterial.PAVING,
                "public",
                tags=(*tags, "raised-table"),
            )
        )
    for index, x_m in enumerate((lot_center_x_m - 9.0, lot_center_x_m + 10.0)):
        streetlight_column_id = f"context.streetlight.{index + 1}"
        streetlight_column_y_m = road_center_y_m + topology.road_width_m / 2.0 + 0.45
        objects.extend(
            (
                _scene_object(
                    streetlight_column_id,
                    SceneObjectType.UTILITY,
                    InteractionRole.KINEMATIC_VISUAL,
                    x_m,
                    streetlight_column_y_m,
                    3.2,
                    0.18,
                    0.18,
                    6.4,
                    MountingSurfaceMaterial.METAL,
                    "public",
                    tags=(*tags, "streetlight-column"),
                ),
                _scene_object(
                    f"{streetlight_column_id}.arm",
                    SceneObjectType.UTILITY,
                    InteractionRole.KINEMATIC_VISUAL,
                    x_m + 0.45,
                    streetlight_column_y_m,
                    6.25,
                    0.9,
                    0.12,
                    0.12,
                    MountingSurfaceMaterial.METAL,
                    "public",
                    parent_id=streetlight_column_id,
                    tags=(*tags, "streetlight-arm"),
                ),
            )
        )
    if scene_arrangement.overhead_wires:
        wire_y_m = road_center_y_m + topology.road_width_m / 2.0 + 0.75
        for index, z_m in enumerate((5.7, 5.95, 6.2)):
            objects.append(
                _scene_object(
                    f"context.overhead-wire.{index + 1}",
                    SceneObjectType.OVERHEAD_WIRE,
                    InteractionRole.KINEMATIC_VISUAL,
                    lot_center_x_m,
                    wire_y_m,
                    z_m,
                    topology.lot_width_m + 24.0,
                    0.035,
                    0.035,
                    MountingSurfaceMaterial.METAL,
                    "public",
                    tags=(*tags, "overhead-utility"),
                )
            )
    tree_span_m = topology.lot_width_m + 12.0
    for index in range(scene_arrangement.tree_count):
        fraction = (index + 1) / (scene_arrangement.tree_count + 1)
        x_m = lot_center_x_m - tree_span_m / 2.0 + fraction * tree_span_m
        x_m += random.choice((-0.35, 0.0, 0.35))
        y_m = far_road_edge_y_m - (2.2 if scene_arrangement.open_green else 1.5)
        objects.extend(_street_tree(index + 1, x_m, y_m, seed, variant))
    # A nose-in parked car spans the carriageway, so the seeded shift is capped
    # at the road edge: on a narrow road with no verge the uncapped shift pushed
    # the kerb-side car over the kerb and into the task envelope.
    parked_vehicle_length_m = 4.35
    road_near_edge_y_m = road_center_y_m + topology.road_width_m / 2.0
    for index, x_offset_m in enumerate((-5.0, 6.0)):
        objects.append(
            _scene_object(
                f"context.parked-vehicle.{index + 1}",
                SceneObjectType.VEHICLE,
                InteractionRole.KINEMATIC_VISUAL,
                lot_center_x_m + x_offset_m,
                min(
                    road_center_y_m + random.choice((-0.75, 0.75)),
                    road_near_edge_y_m - parked_vehicle_length_m / 2.0,
                ),
                0.70,
                1.80,
                parked_vehicle_length_m,
                1.40,
                None,
                "public",
                protected=True,
                tags=(*tags, "parked-context-vehicle", "asset-family:sedan"),
            )
        )
    if scene_arrangement.curved_ends:
        for side, direction in (("west", -1.0), ("east", 1.0)):
            objects.append(
                _scene_object(
                    f"context.road-extension.{side}",
                    SceneObjectType.ROAD,
                    InteractionRole.KINEMATIC_VISUAL,
                    lot_center_x_m + direction * (topology.lot_width_m / 2.0 + 14.0),
                    road_center_y_m - 1.3,
                    0.05,
                    14.0,
                    topology.road_width_m,
                    0.10,
                    MountingSurfaceMaterial.TARMAC,
                    "public",
                    yaw_deg=direction * 10.0,
                    tags=(*tags, "curved-continuation", side),
                )
            )
    if scene_arrangement.close_end:
        objects.append(
            _scene_object(
                "context.close-end",
                SceneObjectType.ROAD,
                InteractionRole.KINEMATIC_VISUAL,
                lot_center_x_m + topology.lot_width_m / 2.0 + 11.0,
                road_center_y_m,
                0.05,
                5.0,
                topology.road_width_m + 4.0,
                0.10,
                MountingSurfaceMaterial.TARMAC,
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
        # The root flare stays grounded but shallow, so the trunk meets the
        # footpath instead of standing on a 0.20 m plinth.
        ("root", SceneObjectType.TREE_ROOT, VegetationForm.ROOT, 0.06, 1.5, 1.5, 0.12),
        (
            "trunk",
            SceneObjectType.TREE_TRUNK,
            VegetationForm.TRUNK,
            2.0,
            0.48,
            0.48,
            4.0,
        ),
        (
            "branch.1",
            SceneObjectType.TREE_BRANCH,
            VegetationForm.BRANCH,
            3.7,
            2.4,
            0.36,
            0.34,
        ),
        (
            "canopy",
            SceneObjectType.TREE_CANOPY,
            VegetationForm.CANOPY,
            5.1,
            3.8,
            3.6,
            3.0,
        ),
    )
    result: list[SceneObject] = []
    for member_index, (suffix, type, form, z_m, sx_m, sy_m, sz_m) in enumerate(members):
        semantic_id = f"{root_id}.{suffix}"
        result.append(
            SceneObject(
                semantic_id=semantic_id,
                scene_object_type=type,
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
                    MountingSurfaceMaterial.TIMBER
                    if type
                    in {
                        SceneObjectType.TREE_ROOT,
                        SceneObjectType.TREE_TRUNK,
                        SceneObjectType.TREE_BRANCH,
                    }
                    else MountingSurfaceMaterial.GRASS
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
