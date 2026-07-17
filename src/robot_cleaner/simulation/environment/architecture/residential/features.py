"""Projected entry, bay, conservatory, and dormer geometry."""

from math import atan2, degrees, hypot, radians, tan

from robot_cleaner.domain.procedural_environment import (
    InteractionRole,
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
)
from robot_cleaner.simulation.environment.architecture.residential.common import (
    HouseShellProfile,
    _eaves_world_z_m,
    _object,
)
from robot_cleaner.simulation.environment.architecture.residential.roofs import (
    _add_picture_surround,
)


def _add_raised_entry_extension(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Build the broad, enclosed raised-entry stair shown in Reference 6.

    Dublin raised-basement terraces commonly place the principal door one
    lower-ground storey above the frontage.  Their entrance is therefore an
    inhabited masonry extension with a stair roof, not a freestanding ladder
    or a few solid blocks.  Thin tread/riser members leave a real volume below
    the flight, stepped masonry cheek walls protect both sides, and an
    aperture-aware east wall provides the lower side entrance.
    """
    step_count = 14
    rise_m = profile.floor_z_m / step_count
    run_m = 0.30
    stair_width_m = 3.0
    tread_thickness_m = 0.12
    sidewall_thickness_m = 0.22
    parapet_height_m = 0.90
    door_centre_x_m = centre_x_m - 0.25
    stair_front_y_m = profile.front_y_m - step_count * run_m
    extension_front_y_m = profile.front_y_m - 1.90
    extension_depth_m = profile.front_y_m - extension_front_y_m
    extension_width_m = stair_width_m + sidewall_thickness_m * 2.0

    # Start from a grounded lower-room volume.  The upper treads and landing
    # are its roof; the flight then extends down toward the street.  Keeping a
    # named foundation and front closure makes the door-bearing side wall part
    # of a real extension instead of a facade fragment suspended from stairs.
    objects.extend(
        (
            _object(
                "house.entry.extension.lower-room.floor",
                SceneObjectKind.EXTENSION,
                door_centre_x_m,
                extension_front_y_m + extension_depth_m / 2.0,
                0.08,
                extension_width_m,
                extension_depth_m,
                0.16,
                SurfaceMaterial.CONCRETE,
                parent_id="house.main",
                tags=(
                    "raised-entry-extension",
                    "grounded-lower-room",
                    "structural-floor",
                ),
            ),
            _object(
                "house.entry.extension.lower-room.front-wall",
                SceneObjectKind.WALL,
                door_centre_x_m,
                extension_front_y_m,
                (10.0 * rise_m - tread_thickness_m) / 2.0,
                extension_width_m,
                0.18,
                10.0 * rise_m - tread_thickness_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=(
                    "raised-entry-extension",
                    "grounded-lower-room",
                    "enclosed-under-stair-room",
                ),
            ),
        )
    )

    for index in range(step_count):
        number = index + 1
        top_z_m = number * rise_m
        tread_y_m = stair_front_y_m + (index + 0.5) * run_m
        objects.extend(
            (
                _object(
                    f"house.entry.extension.tread.{number:02d}",
                    SceneObjectKind.STEP,
                    door_centre_x_m,
                    tread_y_m,
                    top_z_m - tread_thickness_m / 2.0,
                    stair_width_m,
                    run_m,
                    tread_thickness_m,
                    SurfaceMaterial.STONE,
                    parent_id="house.main",
                    tags=("raised-entry-extension", "entrance-stair", "tread"),
                ),
                _object(
                    f"house.entry.extension.riser.{number:02d}",
                    SceneObjectKind.STEP,
                    door_centre_x_m,
                    tread_y_m - run_m / 2.0,
                    top_z_m - rise_m / 2.0,
                    stair_width_m,
                    0.10,
                    rise_m,
                    SurfaceMaterial.STONE,
                    parent_id="house.main",
                    tags=(
                        "raised-entry-extension",
                        "entrance-stair",
                        "riser",
                        "enclosed-under-stair-room",
                    ),
                ),
            )
        )
        for side, direction in (("west", -1.0), ("east", 1.0)):
            # The lower entrance occupies the east wall below the upper four
            # treads.  Omitting those full-height wall bays creates a genuine
            # opening rather than painting a door over solid geometry.
            if side == "east" and number >= step_count - 3:
                continue
            wall_height_m = top_z_m + parapet_height_m
            objects.append(
                _object(
                    f"house.entry.extension.sidewall.{side}.{number:02d}",
                    SceneObjectKind.WALL,
                    door_centre_x_m
                    + direction * (stair_width_m + sidewall_thickness_m) / 2.0,
                    tread_y_m,
                    wall_height_m / 2.0,
                    sidewall_thickness_m,
                    run_m,
                    wall_height_m,
                    SurfaceMaterial.BRICK,
                    parent_id="house.main",
                    tags=(
                        "raised-entry-extension",
                        "stair-sidewall",
                        "fall-protection",
                        side,
                    ),
                )
            )

    landing_depth_m = 1.20
    landing_y_m = profile.front_y_m - landing_depth_m / 2.0
    objects.append(
        _object(
            "house.entry.extension.landing",
            SceneObjectKind.STEP,
            door_centre_x_m,
            landing_y_m,
            profile.floor_z_m - tread_thickness_m / 2.0,
            stair_width_m,
            landing_depth_m,
            tread_thickness_m,
            SurfaceMaterial.STONE,
            parent_id="house.main",
            tags=("raised-entry-extension", "entrance-landing"),
        )
    )

    first_tread_y_m = stair_front_y_m + run_m / 2.0
    last_tread_y_m = stair_front_y_m + (step_count - 0.5) * run_m
    first_tread_top_z_m = rise_m
    last_tread_top_z_m = profile.floor_z_m
    rail_run_m = last_tread_y_m - first_tread_y_m
    rail_rise_m = last_tread_top_z_m - first_tread_top_z_m
    rail_height_above_tread_m = 1.05
    rail_roll_deg = degrees(atan2(rail_rise_m, rail_run_m))
    rail_length_m = hypot(rail_run_m, rail_rise_m)
    rail_center_y_m = (first_tread_y_m + last_tread_y_m) / 2.0
    rail_center_z_m = (
        first_tread_top_z_m + last_tread_top_z_m
    ) / 2.0 + rail_height_above_tread_m
    rail_x_offset_m = stair_width_m / 2.0 - 0.04
    for side, direction in (("west", -1.0), ("east", 1.0)):
        rail_x_m = door_centre_x_m + direction * rail_x_offset_m
        objects.append(
            _object(
                f"house.entry.extension.handrail.{side}.rail",
                SceneObjectKind.RAILING,
                rail_x_m,
                rail_center_y_m,
                rail_center_z_m,
                0.08,
                rail_length_m,
                0.08,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                roll_deg=rail_roll_deg,
                tags=(
                    "raised-entry-extension",
                    "entrance-handrail",
                    "graspable-rail",
                    side,
                ),
            )
        )
        for post_number, tread_number in enumerate((1, 5, 9, 14), start=1):
            tread_top_z_m = tread_number * rise_m
            objects.append(
                _object(
                    f"house.entry.extension.handrail.{side}.post.{post_number:02d}",
                    SceneObjectKind.RAILING,
                    rail_x_m,
                    stair_front_y_m + (tread_number - 0.5) * run_m,
                    tread_top_z_m + parapet_height_m + 0.125,
                    0.07,
                    0.07,
                    0.25,
                    SurfaceMaterial.METAL,
                    parent_id="house.main",
                    protected=True,
                    tags=(
                        "raised-entry-extension",
                        "entrance-handrail",
                        "rail-post",
                        side,
                    ),
                )
            )

    east_wall_x_m = door_centre_x_m + (stair_width_m + sidewall_thickness_m) / 2.0
    door_width_m = 0.90
    door_height_m = 2.10
    door_y_m = profile.front_y_m - 0.68
    door_rear_y_m = door_y_m + door_width_m / 2.0
    header_bottom_z_m = door_height_m
    header_top_z_m = profile.floor_z_m
    objects.extend(
        (
            _object(
                "house.entry.extension.lower-room.sidewall.east.rear-pier",
                SceneObjectKind.WALL,
                east_wall_x_m,
                (door_rear_y_m + profile.front_y_m) / 2.0,
                profile.floor_z_m / 2.0,
                sidewall_thickness_m,
                profile.front_y_m - door_rear_y_m,
                profile.floor_z_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=(
                    "raised-entry-extension",
                    "grounded-lower-room",
                    "door-pier",
                ),
            ),
            _object(
                "house.entry.extension.lower-room.sidewall.east.door-header",
                SceneObjectKind.WALL,
                east_wall_x_m,
                door_y_m,
                (header_bottom_z_m + header_top_z_m) / 2.0,
                sidewall_thickness_m,
                door_width_m,
                header_top_z_m - header_bottom_z_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=(
                    "raised-entry-extension",
                    "grounded-lower-room",
                    "door-header",
                ),
            ),
            _object(
                "house.entry.extension.parapet.east",
                SceneObjectKind.WALL,
                east_wall_x_m,
                extension_front_y_m + extension_depth_m / 2.0,
                profile.floor_z_m + parapet_height_m / 2.0,
                sidewall_thickness_m,
                extension_depth_m,
                parapet_height_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=(
                    "raised-entry-extension",
                    "stair-sidewall",
                    "fall-protection",
                    "east",
                ),
            ),
            _object(
                "house.entry.extension.door.lower-side",
                SceneObjectKind.DOOR,
                east_wall_x_m + sidewall_thickness_m / 2.0 + 0.02,
                door_y_m,
                door_height_m / 2.0,
                0.06,
                door_width_m,
                door_height_m,
                SurfaceMaterial.TIMBER,
                parent_id="house.main",
                protected=True,
                tags=(
                    "raised-entry-extension",
                    "lower-ground-entrance",
                    "side-door",
                ),
            ),
        )
    )


def _add_porch(
    objects: list[SceneObject], profile: HouseShellProfile, door_centre_x_m: float
) -> None:
    """Add a shallow porch canopy and columns that can occlude an approach."""
    objects.extend(
        (
            _object(
                "house.porch.canopy",
                SceneObjectKind.PORCH,
                door_centre_x_m,
                profile.front_y_m - 0.55,
                profile.floor_z_m + 2.35,
                1.25,
                1.1,
                0.14,
                SurfaceMaterial.SLATE,
                parent_id="house.main",
                tags=("porch-canopy",),
            ),
            _object(
                "house.porch.column.west",
                SceneObjectKind.PORCH,
                door_centre_x_m - 0.47,
                profile.front_y_m - 0.92,
                profile.floor_z_m + 1.1,
                0.16,
                0.16,
                2.2,
                SurfaceMaterial.RENDER,
                parent_id="house.main",
                tags=("porch-column",),
            ),
            _object(
                "house.porch.column.east",
                SceneObjectKind.PORCH,
                door_centre_x_m + 0.47,
                profile.front_y_m - 0.92,
                profile.floor_z_m + 1.1,
                0.16,
                0.16,
                2.2,
                SurfaceMaterial.RENDER,
                parent_id="house.main",
                tags=("porch-column",),
            ),
        )
    )


def _add_box_bay(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    centre_x_m: float,
    side: str,
) -> None:
    """Model a projecting box bay with separate front and angled side glazing."""
    direction = -1.0 if side == "west" else 1.0
    bay_x_m = centre_x_m + direction * profile.width_m * 0.29
    bay_y_m = profile.front_y_m - 0.62
    bottom_z_m = profile.floor_z_m + 0.85
    prefix = "house.bay" if profile.bay_count < 2 else f"house.bay.{side}"
    objects.extend(
        (
            _object(
                f"{prefix}.foundation",
                SceneObjectKind.BAY,
                bay_x_m,
                bay_y_m + 0.35,
                bottom_z_m / 2.0,
                2.7,
                1.35,
                bottom_z_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=("box-bay", "foundation"),
            ),
            _object(
                f"{prefix}.front.pane",
                SceneObjectKind.PANE,
                bay_x_m,
                bay_y_m,
                bottom_z_m + 0.82,
                1.65,
                0.035,
                1.45,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("cleanable", "bay-front", "complex-glazing"),
            ),
            _object(
                f"{prefix}.front.mullion",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m,
                bay_y_m - 0.03,
                bottom_z_m + 0.82,
                0.075,
                0.10,
                1.45,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("box-bay", "exterior-member"),
            ),
            _object(
                f"{prefix}.front.applied-strip.horizontal",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m,
                bay_y_m - 0.055,
                bottom_z_m + 0.82,
                1.65,
                0.055,
                0.055,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("box-bay", "applied-strip", "exterior-member"),
            ),
            _object(
                f"{prefix}.front.printed-grid.horizontal",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m,
                bay_y_m - 0.025,
                bottom_z_m + 1.12,
                1.55,
                0.02,
                0.025,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                interaction_role=InteractionRole.KINEMATIC_VISUAL,
                tags=("box-bay", "printed-grid", "non-colliding-grid"),
            ),
            _object(
                f"{prefix}.front.bonded-strip.vertical",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m - 0.52,
                bay_y_m - 0.055,
                bottom_z_m + 0.82,
                0.055,
                0.055,
                1.36,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("box-bay", "bonded-strip", "exterior-member"),
            ),
            _object(
                f"{prefix}.front.removable-strip.vertical",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m + 0.52,
                bay_y_m - 0.055,
                bottom_z_m + 0.82,
                0.055,
                0.055,
                1.36,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("box-bay", "removable-strip", "exterior-member"),
            ),
            _object(
                f"{prefix}.front.between-glass-strip.vertical",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m,
                bay_y_m + 0.005,
                bottom_z_m + 0.82,
                0.035,
                0.018,
                1.32,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                interaction_role=InteractionRole.KINEMATIC_VISUAL,
                tags=("box-bay", "between-glass-strip", "non-colliding-grid"),
            ),
        )
    )
    for side_name, side_direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            _object(
                f"{prefix}.side.{side_name}",
                SceneObjectKind.PANE,
                bay_x_m + side_direction * 1.05,
                bay_y_m + 0.38,
                bottom_z_m + 0.82,
                0.18,
                1.05,
                1.65,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                yaw_deg=side_direction * 32.0,
                reachable=False,
                tags=("box-bay", "angled-side", "complex-glazing", "non-target"),
            )
        )


def _add_rear_conservatory(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add a genuinely multi-plane rear glazed extension, not a rear flat."""
    if profile.rear_extension_rear_y_m is None:
        raise ValueError("CONSERVATORY_REQUIRES_EXTENSION_REAR_BOUNDARY")
    # This is the named outer boundary of the actual rear-extension component,
    # supplied by the site compiler; no house-relative placement offset leaks
    # across aggregate compilers.
    attachment_y_m = profile.rear_extension_rear_y_m
    outer_y_m = attachment_y_m + 1.35
    base_z_m = 0.20
    pane_height_m = 2.30
    pane_center_z_m = base_z_m + pane_height_m / 2.0
    objects.extend(
        (
            _object(
                "house.conservatory.foundation",
                SceneObjectKind.EXTENSION,
                centre_x_m,
                (attachment_y_m + outer_y_m) / 2.0,
                base_z_m / 2.0,
                3.10,
                outer_y_m - attachment_y_m,
                base_z_m,
                SurfaceMaterial.CONCRETE,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "foundation", "ground-supported"),
            ),
            _object(
                "house.conservatory.base-rail.outer",
                SceneObjectKind.WINDOW_SILL,
                centre_x_m,
                outer_y_m + 0.04,
                base_z_m,
                3.10,
                0.10,
                0.12,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "base-rail", "exterior-member"),
            ),
        )
    )
    for index, offset_x_m in enumerate((-1.0, 0.0, 1.0), start=1):
        objects.append(
            _object(
                f"house.conservatory.rear.pane.{index}",
                SceneObjectKind.PANE,
                centre_x_m + offset_x_m,
                outer_y_m,
                pane_center_z_m,
                0.85,
                0.035,
                2.3,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("conservatory", "non-target", "rear-glazing", "multi-plane"),
            )
        )
    for index, offset_x_m in enumerate((-1.45, -0.5, 0.5, 1.45), start=1):
        objects.append(
            _object(
                f"house.conservatory.rear.mullion.{index}",
                SceneObjectKind.WINDOW_FRAME,
                centre_x_m + offset_x_m,
                outer_y_m + 0.04,
                pane_center_z_m,
                0.07,
                0.10,
                2.35,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "exterior-member", "multi-plane"),
            )
        )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.extend(
            (
                _object(
                    f"house.conservatory.side.{side}.pane",
                    SceneObjectKind.PANE,
                    centre_x_m + direction * 1.48,
                    (attachment_y_m + outer_y_m) / 2.0,
                    pane_center_z_m,
                    0.035,
                    1.34,
                    2.3,
                    SurfaceMaterial.GLASS,
                    parent_id="house.main",
                    reachable=False,
                    tags=(
                        "conservatory",
                        "side-glazing",
                        "multi-plane",
                        "non-target",
                    ),
                ),
                _object(
                    f"house.conservatory.corner-post.{side}",
                    SceneObjectKind.WINDOW_FRAME,
                    centre_x_m + direction * 1.48,
                    outer_y_m,
                    pane_center_z_m,
                    0.10,
                    0.10,
                    2.35,
                    SurfaceMaterial.UPVC,
                    parent_id="house.main",
                    protected=True,
                    tags=("conservatory", "exterior-member", "multi-plane"),
                ),
            )
        )
    for index, offset_x_m in enumerate((-0.73, 0.73), start=1):
        objects.append(
            _object(
                f"house.conservatory.roof.pane.{index}",
                SceneObjectKind.PANE,
                centre_x_m + offset_x_m,
                (attachment_y_m + outer_y_m) / 2.0,
                2.62,
                1.38,
                1.36,
                0.035,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                roll_deg=-24.0,
                reachable=False,
                tags=(
                    "conservatory",
                    "roof-glazing",
                    "above-extension-glazing",
                    "multi-plane",
                    "non-target",
                ),
            )
        )


def _add_bow_bay(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add a three-facet bow bay with separate divided-light panes and members."""
    bay_x_m = centre_x_m - profile.width_m * 0.29
    bay_y_m = profile.front_y_m - 0.78
    bottom_z_m = profile.floor_z_m + 0.88
    objects.append(
        _object(
            "house.bow-bay.foundation",
            SceneObjectKind.BAY,
            bay_x_m,
            bay_y_m + 0.40,
            bottom_z_m / 2.0,
            2.55,
            1.40,
            bottom_z_m,
            SurfaceMaterial.BRICK,
            parent_id="house.main",
            tags=("bow-bay", "foundation"),
        )
    )
    facets = (
        ("west", -0.71, 0.29, -32.0),
        ("front", 0.0, 0.0, 0.0),
        ("east", 0.71, 0.29, 32.0),
    )
    for name, offset_x_m, offset_y_m, yaw_deg in facets:
        objects.append(
            _object(
                f"house.bow-bay.pane.{name}",
                SceneObjectKind.PANE,
                bay_x_m + offset_x_m,
                bay_y_m + offset_y_m,
                bottom_z_m + 0.78,
                0.72,
                0.035,
                1.38,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                yaw_deg=yaw_deg,
                reachable=False,
                tags=(
                    "bow-bay",
                    "true-divided-light",
                    "complex-glazing",
                    "non-target",
                ),
            )
        )
    for name, offset_x_m, offset_y_m in (
        ("west", -1.02, 0.37),
        ("centre", 0.0, -0.04),
        ("east", 1.02, 0.37),
    ):
        objects.append(
            _object(
                f"house.bow-bay.mullion.{name}",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m + offset_x_m,
                bay_y_m + offset_y_m,
                bottom_z_m + 0.78,
                0.08,
                0.10,
                1.46,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("bow-bay", "true-divided-light", "exterior-member"),
            )
        )


def _add_corner_oriel(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add an upper-storey rear-corner oriel away from the front box bay."""
    right_x_m = centre_x_m + profile.width_m / 2.0
    side_y_m = profile.front_y_m + profile.depth_m * 0.62
    centre_z_m = profile.floor_z_m + 3.05
    objects.extend(
        (
            _object(
                "house.corner-oriel.front.pane",
                SceneObjectKind.PANE,
                right_x_m + 0.38,
                side_y_m - 0.54,
                centre_z_m,
                0.90,
                0.035,
                1.10,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("corner-oriel", "front-glazing", "complex-glazing", "non-target"),
            ),
            _object(
                "house.corner-oriel.side.pane",
                SceneObjectKind.PANE,
                right_x_m + 0.84,
                side_y_m,
                centre_z_m,
                0.035,
                0.90,
                1.10,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("corner-oriel", "side-glazing", "complex-glazing", "non-target"),
            ),
            _object(
                "house.corner-oriel.corner.pane",
                SceneObjectKind.PANE,
                right_x_m + 0.62,
                side_y_m - 0.40,
                centre_z_m,
                0.66,
                0.035,
                1.10,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                yaw_deg=45.0,
                reachable=False,
                tags=(
                    "corner-oriel",
                    "angled-glazing",
                    "complex-glazing",
                    "non-target",
                ),
            ),
        )
    )


def _add_dormer_and_clerestory_glazing(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add roof and high-wall panes with distinct physical frames."""
    rise_m = profile.width_m * tan(radians(profile.roof_pitch_deg)) / 2.0
    dormer_z_m = _eaves_world_z_m(profile) + min(0.95, rise_m * 0.54)
    objects.extend(
        (
            _object(
                "house.dormer.pane",
                SceneObjectKind.PANE,
                centre_x_m - profile.width_m * 0.23,
                profile.front_y_m - 0.17,
                dormer_z_m,
                0.84,
                0.035,
                0.92,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("dormer", "complex-glazing", "non-target"),
            ),
            _object(
                "house.dormer.canopy",
                SceneObjectKind.ROOF,
                centre_x_m - profile.width_m * 0.23,
                profile.front_y_m - 0.33,
                dormer_z_m + 0.55,
                1.16,
                0.52,
                0.12,
                SurfaceMaterial.SLATE,
                parent_id="house.main",
                pitch_deg=-18.0,
                tags=("dormer", "weather-cover"),
            ),
        )
    )
    _add_picture_surround(
        objects,
        "house.dormer",
        centre_x_m - profile.width_m * 0.23,
        profile.front_y_m - 0.17,
        dormer_z_m,
        ((-0.42, -0.46), (0.42, -0.46), (0.42, 0.46), (-0.42, 0.46)),
    )
    # The east facade is centred on its exterior line and is 0.24 m thick;
    # place the pane wholly beyond it instead of embedding its glass volume.
    clerestory_x_m = centre_x_m + profile.width_m / 2.0 + 0.16
    clerestory_y_m = profile.front_y_m + profile.depth_m * 0.30
    clerestory_z_m = _eaves_world_z_m(profile) - 0.58
    objects.append(
        _object(
            "house.clerestory.pane",
            SceneObjectKind.PANE,
            clerestory_x_m,
            clerestory_y_m,
            clerestory_z_m,
            0.035,
            1.18,
            0.46,
            SurfaceMaterial.GLASS,
            parent_id="house.main",
            reachable=False,
            tags=("clerestory", "above-extension-glazing", "non-target"),
        )
    )
    for side, frame_y_m, frame_z_m, size_y_m, size_z_m in (
        ("front", clerestory_y_m - 0.63, clerestory_z_m, 0.08, 0.62),
        ("rear", clerestory_y_m + 0.63, clerestory_z_m, 0.08, 0.62),
        ("bottom", clerestory_y_m, clerestory_z_m - 0.27, 1.34, 0.08),
        ("top", clerestory_y_m, clerestory_z_m + 0.27, 1.34, 0.08),
    ):
        objects.append(
            _object(
                f"house.clerestory.frame.surround.{side}",
                SceneObjectKind.WINDOW_FRAME,
                clerestory_x_m + 0.035,
                frame_y_m,
                frame_z_m,
                0.10,
                size_y_m,
                size_z_m,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("clerestory", "picture-surround", "exterior-member"),
            )
        )
