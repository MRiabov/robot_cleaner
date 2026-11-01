"""Front job site edge, gate, access-path and parked-vehicle arrangement."""

from dataclasses import dataclass
from enum import StrEnum
from random import Random

from robot_cleaner.simulation.scene.infrastructure.construction.objects import (
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialJobSiteTopology,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)


@dataclass(frozen=True)
class FrontageArrangement:
    """Scene objects plus the pedestrian-gate datum the composition step needs."""

    objects: tuple[SceneObject, ...]
    front_gate_x_m: float
    lot_front_local_y_m: float


class FrontageStyle(StrEnum):
    """Reference-derived frontage construction families, not whole-job-site templates."""

    DUBLIN_IRON_TERRACE = "dublin-iron-terrace"
    DUBLIN_HIGH_WALL = "dublin-high-wall"
    TRALEE_RENDERED_DRIVE = "tralee-rendered-drive"
    TRALEE_TIMBER_GARDEN = "tralee-timber-garden"
    IRISH_LOW_WALL = "irish-low-wall"


class GateOpeningPanelPattern(StrEnum):
    """Visible opening panel families observed across the Irish frontage references."""

    PLAIN_VERTICAL = "plain-vertical"
    DIAMOND_BRACED = "diamond-braced"
    GRADUATED_VERTICAL = "graduated-vertical"
    TIMBER_BOARDED = "timber-boarded"


@dataclass(frozen=True)
class FrontagePalette:
    """Compatible frontage axes and bounded dimensions for one family."""

    job_site_edge_family: str
    pier_family: str
    opening_panel_patterns: tuple[GateOpeningPanelPattern, ...]
    job_site_edge_material: MountingSurfaceMaterial
    job_site_edge_height_range_m: tuple[float, float]
    gate_height_range_m: tuple[float, float]
    gate_material: MountingSurfaceMaterial = MountingSurfaceMaterial.METAL
    gate_post_width_m: float = 0.22
    iron_railing_plinth: bool = False


_FRONTAGE_PALETTES = {
    FrontageStyle.DUBLIN_IRON_TERRACE: FrontagePalette(
        "low-masonry-iron",
        "slim-metal-post",
        (
            GateOpeningPanelPattern.PLAIN_VERTICAL,
            GateOpeningPanelPattern.DIAMOND_BRACED,
        ),
        MountingSurfaceMaterial.STONE,
        (0.36, 0.52),
        (1.12, 1.34),
        gate_post_width_m=0.10,
        iron_railing_plinth=True,
    ),
    FrontageStyle.DUBLIN_HIGH_WALL: FrontagePalette(
        "high-opaque-masonry",
        "masonry-return",
        (GateOpeningPanelPattern.PLAIN_VERTICAL,),
        MountingSurfaceMaterial.STONE,
        (1.45, 1.80),
        (1.32, 1.58),
    ),
    FrontageStyle.TRALEE_RENDERED_DRIVE: FrontagePalette(
        "low-rendered-pier",
        "rendered-capped-pier",
        (
            GateOpeningPanelPattern.DIAMOND_BRACED,
            GateOpeningPanelPattern.GRADUATED_VERTICAL,
        ),
        MountingSurfaceMaterial.RENDER,
        (0.62, 0.84),
        (1.12, 1.38),
    ),
    FrontageStyle.TRALEE_TIMBER_GARDEN: FrontagePalette(
        "low-rendered-timber",
        "rendered-capped-pier",
        (GateOpeningPanelPattern.TIMBER_BOARDED,),
        MountingSurfaceMaterial.RENDER,
        (0.55, 0.76),
        (1.02, 1.24),
        gate_material=MountingSurfaceMaterial.TIMBER,
    ),
    FrontageStyle.IRISH_LOW_WALL: FrontagePalette(
        "low-masonry-iron",
        "brick-or-stone-pier",
        (
            GateOpeningPanelPattern.PLAIN_VERTICAL,
            GateOpeningPanelPattern.GRADUATED_VERTICAL,
        ),
        MountingSurfaceMaterial.STONE,
        (0.55, 0.90),
        (1.05, 1.30),
    ),
}

_VEHICLE_DRIVEWAY_SIDE_CLEARANCE_M = 0.20
_GATE_SPAN_TOLERANCE_M = 1.0e-9


def frontage_style_for(profile_id: str, features: tuple[str, ...]) -> FrontageStyle:
    """Select one coherent construction family from the sampled profile."""
    feature_set = set(features)
    if (
        profile_id == "dublin-raised-basement-terrace"
        or "raised-ground-floor" in feature_set
        or "central-stair" in feature_set
        or "iron-railing" in feature_set
    ):
        return FrontageStyle.DUBLIN_IRON_TERRACE
    if "high-wall" in feature_set or profile_id == "dublin-high-wall-narrow-gate":
        return FrontageStyle.DUBLIN_HIGH_WALL
    if (
        feature_set & {"wide-gate", "dual-drive", "decorative-piers"}
        or profile_id == "tralee-wide-gated-semi"
    ):
        return FrontageStyle.TRALEE_RENDERED_DRIVE
    if "timber-gate" in feature_set or profile_id == "tralee-hedge-pedestrian-gate":
        return FrontageStyle.TRALEE_TIMBER_GARDEN
    return FrontageStyle.IRISH_LOW_WALL


def build_front_job_site_edge_assembly(
    *,
    seed: int,
    profile_id: str,
    features: tuple[str, ...],
    topology: ResidentialJobSiteTopology,
    foundation: SceneObject,
    front_door: SceneObject | None,
    driveway_center_x_m: float,
    driveway_width_m: float,
    has_driveway: bool,
    drive_end_y_m: float,
    vehicle_family: str,
    vehicle_size: tuple[float, float, float],
    attached_west: bool = False,
) -> FrontageArrangement:
    """Build one continuous, terrain-mountable frontage assembly."""
    topology_has_driveway = topology.drive_variant != "NONE"
    if has_driveway is not topology_has_driveway:
        raise ValueError("O5_DRIVEWAY_TOPOLOGY_INTENT_MISMATCH")
    minimum_vehicle_driveway_width_m = (
        vehicle_size[0] + 2.0 * _VEHICLE_DRIVEWAY_SIDE_CLEARANCE_M
    )
    if has_driveway and driveway_width_m < minimum_vehicle_driveway_width_m:
        raise ValueError("O5_DRIVEWAY_TOO_NARROW_FOR_SELECTED_VEHICLE")
    result: list[SceneObject] = []
    add = result.append
    random = Random(f"m8-o5-job-site-edge-height:{seed}:{profile_id}")
    style = frontage_style_for(profile_id, features)
    palette = _FRONTAGE_PALETTES[style]
    gate_pattern = random.choice(palette.opening_panel_patterns)
    gate_post_width_m = palette.gate_post_width_m
    job_site_edge_height_m = round(
        random.uniform(*palette.job_site_edge_height_range_m), 2
    )
    side_job_site_edge_height_m = round(random.uniform(1.45, 1.90), 2)
    lot_right_local_x_m = (
        topology.lot_origin.x_m + topology.lot_width_m - topology.house_translation.x_m
    )
    lot_left_local_x_m = topology.lot_origin.x_m - topology.house_translation.x_m
    lot_front_local_y_m = topology.lot_origin.y_m - topology.house_translation.y_m
    gate_width_base_m = {"SIDE": 0.95, "FRONT": 1.05, "WIDE": 1.10}[
        topology.gate_variant
    ]
    gate_width_delta_m = (
        0.0
        if profile_id == "dublin-mixed-lawn-drive-row"
        else random.uniform(-0.07, 0.07)
    )
    front_gate_width_m = round(gate_width_base_m + gate_width_delta_m, 2)
    entrance_center_x_m = (
        front_door.geometry.center_x_m
        if front_door is not None
        else foundation.geometry.center_x_m
    )
    driveway_right_x_m = (
        driveway_center_x_m + driveway_width_m / 2.0 if has_driveway else float("-inf")
    )
    front_gate_x_m = max(
        entrance_center_x_m,
        driveway_right_x_m + gate_post_width_m + front_gate_width_m / 2.0,
    )
    front_gate_left_x_m = front_gate_x_m - front_gate_width_m / 2.0
    front_gate_right_x_m = front_gate_left_x_m + front_gate_width_m
    frontage_y_m = lot_front_local_y_m + 0.12
    east_job_site_edge_start_x_m = front_gate_right_x_m + gate_post_width_m
    west_job_site_edge_end_x_m = (
        driveway_center_x_m - driveway_width_m / 2.0
        if has_driveway
        else front_gate_left_x_m - gate_post_width_m
    )
    for semantic_id, start_x_m, end_x_m in (
        (
            "job_site_edge.front-wall.west",
            lot_left_local_x_m + 0.12,
            west_job_site_edge_end_x_m,
        ),
        (
            "job_site_edge.front-wall",
            east_job_site_edge_start_x_m,
            lot_right_local_x_m - 0.12,
        ),
    ):
        if end_x_m - start_x_m <= 0.12:
            continue
        add(
            _scene_object(
                semantic_id,
                SceneObjectType.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                (start_x_m + end_x_m) / 2.0,
                frontage_y_m,
                job_site_edge_height_m / 2.0,
                end_x_m - start_x_m,
                0.25,
                job_site_edge_height_m,
                palette.job_site_edge_material,
                "property_owner",
                tags=(
                    "job_site_edge",
                    f"job-site-edge-form:{topology.job_site_edge_variant}",
                    f"frontage-style:{style.value}",
                    f"job-site-edge-family:{palette.job_site_edge_family}",
                    *(("iron-railing-plinth",) if palette.iron_railing_plinth else ()),
                ),
            )
        )
    foundation_bounds = foundation.geometry.world_frame_bounds
    west_start_y_m = lot_front_local_y_m + 0.12
    west_end_y_m = lot_front_local_y_m + topology.lot_depth_m
    west_wall_half_width_m = 0.09
    west_x_m = lot_left_local_x_m + west_wall_half_width_m
    west_wall_crosses_house_x = (
        foundation_bounds.minimum.x_m < west_x_m + west_wall_half_width_m
        and foundation_bounds.maximum.x_m > west_x_m - west_wall_half_width_m
    )
    west_split_y_m = min(
        lot_front_local_y_m + 9.20,
        west_end_y_m,
    )
    # The party wall occupies the house's west span, so the side wall runs in
    # the front and rear gardens and stops at the house faces.  That same split
    # is what closes an attached house's gardens on the shared-wall side.
    west_segments = (
        (
            (
                "job_site_edge.west.front-wall",
                west_start_y_m,
                min(west_end_y_m, foundation_bounds.minimum.y_m - 0.12),
            ),
            (
                "job_site_edge.west.rear-wall",
                max(west_start_y_m, foundation_bounds.maximum.y_m + 0.12),
                west_end_y_m,
            ),
        )
        if west_wall_crosses_house_x or attached_west
        else (
            ("job_site_edge.west.front-wall", west_start_y_m, west_split_y_m),
            ("job_site_edge.west.rear-wall", west_split_y_m, west_end_y_m),
        )
    )
    for semantic_id, start_y_m, end_y_m in west_segments:
        if end_y_m - start_y_m <= 0.18:
            continue
        add(
            _scene_object(
                semantic_id,
                SceneObjectType.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                west_x_m,
                (start_y_m + end_y_m) / 2.0,
                side_job_site_edge_height_m / 2.0,
                0.18,
                end_y_m - start_y_m,
                side_job_site_edge_height_m,
                MountingSurfaceMaterial.STONE,
                "property_owner",
                tags=("job_site_edge", "west", "side-wall"),
            )
        )
    east_length_m = topology.lot_depth_m * (0.65 if topology.corner_condition else 1.0)
    east_end_y_m = lot_front_local_y_m + topology.lot_depth_m
    east_start_y_m = east_end_y_m - east_length_m
    east_wall_half_width_m = 0.09
    # Keep the wall's centre, and the hedge centred on it, inside the lot
    # polygon; a centre exactly on the sampled edge falls outside when the
    # polygon test sees the float edge.
    east_x_m = lot_right_local_x_m - east_wall_half_width_m
    wall_crosses_house_x = (
        foundation_bounds.minimum.x_m < east_x_m + east_wall_half_width_m
        and foundation_bounds.maximum.x_m > east_x_m - east_wall_half_width_m
    )
    east_segments = (
        (
            (
                "job_site_edge.east.front-wall",
                east_start_y_m,
                min(east_end_y_m, foundation_bounds.minimum.y_m - 0.12),
            ),
            (
                "job_site_edge.east.wall",
                max(east_start_y_m, foundation_bounds.maximum.y_m + 0.12),
                east_end_y_m,
            ),
        )
        if wall_crosses_house_x
        else (("job_site_edge.east.wall", east_start_y_m, east_end_y_m),)
    )
    gate_height_m = round(random.uniform(*palette.gate_height_range_m), 2)
    gate_material = palette.gate_material
    vehicle_y_m = (
        3.5
        if has_driveway
        else lot_front_local_y_m
        - topology.footpath_width_m
        - topology.verge_width_m
        - topology.kerb_width_m
        - vehicle_size[1] / 2.0
    )
    gate_root_height_m = (
        0.10 if gate_material is MountingSurfaceMaterial.METAL else gate_height_m
    )
    for semantic_id, start_y_m, end_y_m in east_segments:
        if end_y_m - start_y_m <= 0.18:
            continue
        add(
            _scene_object(
                semantic_id,
                SceneObjectType.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                east_x_m,
                (start_y_m + end_y_m) / 2.0,
                side_job_site_edge_height_m / 2.0,
                0.18,
                end_y_m - start_y_m,
                side_job_site_edge_height_m,
                MountingSurfaceMaterial.STONE,
                "property_owner",
                tags=(
                    "job_site_edge",
                    "east",
                    "side-wall",
                    "house-clear-segment" if wall_crosses_house_x else "continuous",
                    "corner-return" if topology.corner_condition else "interior-lot",
                ),
            )
        )
    add(
        _scene_object(
            "access.front-gate",
            SceneObjectType.GATE,
            InteractionRole.STATIC_COLLIDABLE,
            front_gate_x_m,
            lot_front_local_y_m + 0.12,
            gate_root_height_m / 2.0,
            front_gate_width_m,
            0.12,
            gate_root_height_m,
            gate_material,
            "property_owner",
            tags=(
                "property-owner-access",
                "front-pedestrian-gate",
                "operable-hinged",
                "gate-position:closed",
                "hinge:west",
                f"gate-form:{topology.gate_variant}",
                f"frontage-style:{style.value}",
                f"gate-opening-panel-pattern:{gate_pattern.value}",
                f"pier-family:{palette.pier_family}",
                "opening-arrangement:separate-pedestrian-and-drive"
                if has_driveway
                else "opening-arrangement:pedestrian-only",
                "open-bar-opening-panel"
                if gate_material is MountingSurfaceMaterial.METAL
                else "solid-opening-panel",
                f"gate-opening-panel-height-m:{gate_height_m:.2f}",
            ),
        )
    )
    if has_driveway:
        _append_driveway_gate(
            result,
            driveway_center_x_m=driveway_center_x_m,
            driveway_width_m=driveway_width_m,
            front_gate_left_x_m=front_gate_left_x_m,
            frontage_y_m=frontage_y_m,
            style=style,
            shared_post_width_m=gate_post_width_m,
            gate_pattern=gate_pattern,
            opening_panel_height_m=gate_height_m,
        )
        _validate_vehicle_gate_span(
            result,
            driveway_center_x_m=driveway_center_x_m,
            driveway_width_m=driveway_width_m,
        )
    front_gate_path_start_y_m = lot_front_local_y_m + 0.18
    add(
        _scene_object(
            "terrain.front-gate-path",
            SceneObjectType.PATH,
            InteractionRole.STATIC_COLLIDABLE,
            front_gate_x_m,
            (front_gate_path_start_y_m + drive_end_y_m) / 2.0,
            0.05,
            front_gate_width_m,
            drive_end_y_m - front_gate_path_start_y_m,
            0.10,
            MountingSurfaceMaterial.PAVING,
            "property_owner",
            tags=("traversable", "front-pedestrian-access"),
        )
    )
    # A party-wall lot owns no west verge, so its car parks on the shaved
    # drive rather than hanging over the neighbour's frontage.
    parked_vehicle_x_m = (
        max(
            1.65,
            driveway_center_x_m - driveway_width_m / 2.0 + vehicle_size[0] / 2.0,
        )
        if has_driveway and attached_west
        else 1.65
    )
    add(
        _scene_object(
            "vehicle.property-owner",
            SceneObjectType.VEHICLE,
            InteractionRole.STATIC_COLLIDABLE,
            parked_vehicle_x_m,
            vehicle_y_m,
            vehicle_size[2] / 2.0,
            *vehicle_size,
            None,
            "property_owner" if has_driveway else "public",
            protected=True,
            tags=(
                "vehicle",
                f"asset-family:{vehicle_family}",
                "driveway-parking" if has_driveway else "street-parking",
            ),
        )
    )
    return FrontageArrangement(
        objects=tuple(result),
        front_gate_x_m=front_gate_x_m,
        lot_front_local_y_m=lot_front_local_y_m,
    )


def _append_driveway_gate(
    objects: list[SceneObject],
    *,
    driveway_center_x_m: float,
    driveway_width_m: float,
    front_gate_left_x_m: float,
    frontage_y_m: float,
    style: FrontageStyle,
    shared_post_width_m: float,
    gate_pattern: GateOpeningPanelPattern,
    opening_panel_height_m: float,
) -> None:
    opening_panel_min_x_m = driveway_center_x_m - driveway_width_m / 2.0
    opening_panel_max_x_m = front_gate_left_x_m - shared_post_width_m
    opening_panel_gap_m = 0.04
    opening_panel_width_m = (
        opening_panel_max_x_m - opening_panel_min_x_m - opening_panel_gap_m
    ) / 2.0
    if opening_panel_width_m <= 0.0:
        raise ValueError("O5_DRIVEWAY_GATE_NO_CLEAR_OPENING")
    for side, center_x_m, hinge_tag in (
        ("west", opening_panel_min_x_m + opening_panel_width_m / 2.0, "hinge:west"),
        ("east", opening_panel_max_x_m - opening_panel_width_m / 2.0, "hinge:east"),
    ):
        objects.append(
            _scene_object(
                f"access.driveway-gate.opening-panel.{side}",
                SceneObjectType.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                center_x_m,
                frontage_y_m,
                0.05,
                opening_panel_width_m,
                0.10,
                0.10,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                tags=(
                    "property-owner-access",
                    "driveway-vehicle-gate",
                    "operable-hinged",
                    "gate-position:closed",
                    hinge_tag,
                    "paired-opening-panel",
                    f"frontage-style:{style.value}",
                    f"gate-opening-panel-pattern:{gate_pattern.value}",
                    "pier-family:rendered-capped-pier",
                    "opening-arrangement:separate-pedestrian-and-drive",
                    "open-bar-opening-panel",
                    f"gate-opening-panel-height-m:{opening_panel_height_m:.2f}",
                ),
            )
        )


def _validate_vehicle_gate_span(
    objects: list[SceneObject],
    *,
    driveway_center_x_m: float,
    driveway_width_m: float,
) -> None:
    """Refuse unless paired vehicle opening panels cover the complete drive opening."""
    leaves = {
        item.semantic_id: item
        for item in objects
        if item.semantic_id.startswith("access.driveway-gate.opening-panel.")
    }
    required_ids = {
        "access.driveway-gate.opening-panel.west",
        "access.driveway-gate.opening-panel.east",
    }
    if leaves.keys() != required_ids:
        raise ValueError("O5_VEHICLE_DRIVEWAY_REQUIRES_PAIRED_GATE")
    west = leaves["access.driveway-gate.opening-panel.west"].geometry.world_frame_bounds
    east = leaves["access.driveway-gate.opening-panel.east"].geometry.world_frame_bounds
    driveway_min_x_m = driveway_center_x_m - driveway_width_m / 2.0
    driveway_max_x_m = driveway_center_x_m + driveway_width_m / 2.0
    if (
        west.minimum.x_m > driveway_min_x_m + _GATE_SPAN_TOLERANCE_M
        or east.maximum.x_m < driveway_max_x_m - _GATE_SPAN_TOLERANCE_M
    ):
        raise ValueError("O5_VEHICLE_GATE_DOES_NOT_SPAN_DRIVEWAY")
