"""Projected entries and porches."""

from math import atan2, degrees, hypot

from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    HouseShellProfile,
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import SceneObject, SceneObjectType

_CANTED_BAY_CONTAINMENT_MARGIN_M = 0.68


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
    entrance_z_m = profile.entrance_floor_z_m
    rise_m = entrance_z_m / step_count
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
    # of a real extension instead of an elevation fragment suspended from stairs.
    objects.extend(
        (
            _scene_object(
                "house.entry.extension.lower-room.floor",
                SceneObjectType.EXTENSION,
                door_centre_x_m,
                extension_front_y_m + extension_depth_m / 2.0,
                0.08,
                extension_width_m,
                extension_depth_m,
                0.16,
                MountingSurfaceMaterial.CONCRETE,
                parent_id="house.main",
                tags=(
                    "raised-entry-extension",
                    "grounded-lower-room",
                    "structural-floor",
                ),
            ),
            _scene_object(
                "house.entry.extension.lower-room.front-wall",
                SceneObjectType.WALL,
                door_centre_x_m,
                extension_front_y_m,
                (10.0 * rise_m - tread_thickness_m) / 2.0,
                extension_width_m,
                0.18,
                10.0 * rise_m - tread_thickness_m,
                MountingSurfaceMaterial.BRICK,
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
                _scene_object(
                    f"house.entry.extension.tread.{number:02d}",
                    SceneObjectType.STEP,
                    door_centre_x_m,
                    tread_y_m,
                    top_z_m - tread_thickness_m / 2.0,
                    stair_width_m,
                    run_m,
                    tread_thickness_m,
                    MountingSurfaceMaterial.STONE,
                    parent_id="house.main",
                    tags=("raised-entry-extension", "entrance-stair", "tread"),
                ),
                _scene_object(
                    f"house.entry.extension.riser.{number:02d}",
                    SceneObjectType.STEP,
                    door_centre_x_m,
                    tread_y_m - run_m / 2.0,
                    top_z_m - rise_m / 2.0,
                    stair_width_m,
                    0.10,
                    rise_m,
                    MountingSurfaceMaterial.STONE,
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
            # The enclosed room owns the upper east wall as one aperture-aware
            # assembly.  Stop the stepped cheek at that join instead of
            # leaving skipped bays around a free-standing door slab.
            if side == "east" and number >= step_count - 5:
                continue
            wall_height_m = top_z_m + parapet_height_m
            objects.append(
                _scene_object(
                    f"house.entry.extension.sidewall.{side}.{number:02d}",
                    SceneObjectType.WALL,
                    door_centre_x_m
                    + direction * (stair_width_m + sidewall_thickness_m) / 2.0,
                    tread_y_m,
                    wall_height_m / 2.0,
                    sidewall_thickness_m,
                    run_m,
                    wall_height_m,
                    MountingSurfaceMaterial.BRICK,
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
        _scene_object(
            "house.entry.extension.landing",
            SceneObjectType.STEP,
            door_centre_x_m,
            landing_y_m,
            entrance_z_m - tread_thickness_m / 2.0,
            stair_width_m,
            landing_depth_m,
            tread_thickness_m,
            MountingSurfaceMaterial.STONE,
            parent_id="house.main",
            tags=("raised-entry-extension", "entrance-landing"),
        )
    )

    first_tread_y_m = stair_front_y_m + run_m / 2.0
    last_tread_y_m = stair_front_y_m + (step_count - 0.5) * run_m
    first_tread_top_z_m = rise_m
    last_tread_top_z_m = entrance_z_m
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
            _scene_object(
                f"house.entry.extension.handrail.{side}.rail",
                SceneObjectType.RAILING,
                rail_x_m,
                rail_center_y_m,
                rail_center_z_m,
                0.08,
                rail_length_m,
                0.08,
                MountingSurfaceMaterial.METAL,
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
                _scene_object(
                    f"house.entry.extension.handrail.{side}.post.{post_number:02d}",
                    SceneObjectType.RAILING,
                    rail_x_m,
                    stair_front_y_m + (tread_number - 0.5) * run_m,
                    tread_top_z_m + parapet_height_m + 0.125,
                    0.07,
                    0.07,
                    0.25,
                    MountingSurfaceMaterial.METAL,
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
    sidewall_front_y_m = stair_front_y_m + 8.0 * run_m
    door_y_m = profile.front_y_m - 0.90
    door_front_y_m = door_y_m - door_width_m / 2.0
    door_rear_y_m = door_y_m + door_width_m / 2.0
    header_bottom_z_m = door_height_m
    header_top_z_m = entrance_z_m
    objects.extend(
        (
            _scene_object(
                "house.entry.extension.lower-room.sidewall.east.front-pier",
                SceneObjectType.WALL,
                east_wall_x_m,
                (sidewall_front_y_m + door_front_y_m) / 2.0,
                entrance_z_m / 2.0,
                sidewall_thickness_m,
                door_front_y_m - sidewall_front_y_m,
                entrance_z_m,
                MountingSurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=(
                    "raised-entry-extension",
                    "grounded-lower-room",
                    "door-pier",
                ),
            ),
            _scene_object(
                "house.entry.extension.lower-room.sidewall.east.rear-pier",
                SceneObjectType.WALL,
                east_wall_x_m,
                (door_rear_y_m + profile.front_y_m) / 2.0,
                entrance_z_m / 2.0,
                sidewall_thickness_m,
                profile.front_y_m - door_rear_y_m,
                entrance_z_m,
                MountingSurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=(
                    "raised-entry-extension",
                    "grounded-lower-room",
                    "door-pier",
                ),
            ),
            _scene_object(
                "house.entry.extension.lower-room.sidewall.east.door-header",
                SceneObjectType.WALL,
                east_wall_x_m,
                door_y_m,
                (header_bottom_z_m + header_top_z_m) / 2.0,
                sidewall_thickness_m,
                door_width_m,
                header_top_z_m - header_bottom_z_m,
                MountingSurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=(
                    "raised-entry-extension",
                    "grounded-lower-room",
                    "door-header",
                ),
            ),
            _scene_object(
                "house.entry.extension.parapet.east",
                SceneObjectType.WALL,
                east_wall_x_m,
                extension_front_y_m + extension_depth_m / 2.0,
                entrance_z_m + parapet_height_m / 2.0,
                sidewall_thickness_m,
                extension_depth_m,
                parapet_height_m,
                MountingSurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=(
                    "raised-entry-extension",
                    "stair-sidewall",
                    "fall-protection",
                    "east",
                ),
            ),
            _scene_object(
                "house.entry.extension.door.lower-side",
                SceneObjectType.DOOR,
                east_wall_x_m + sidewall_thickness_m / 2.0 + 0.02,
                door_y_m,
                door_height_m / 2.0,
                0.06,
                door_width_m,
                door_height_m,
                MountingSurfaceMaterial.TIMBER,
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
            _scene_object(
                "house.porch.canopy",
                SceneObjectType.PORCH,
                door_centre_x_m,
                profile.front_y_m - 0.55,
                profile.entrance_floor_z_m + 2.35,
                1.25,
                1.1,
                0.14,
                MountingSurfaceMaterial.SLATE,
                parent_id="house.main",
                tags=("porch-canopy",),
            ),
            _scene_object(
                "house.porch.column.west",
                SceneObjectType.PORCH,
                door_centre_x_m - 0.47,
                profile.front_y_m - 0.92,
                profile.entrance_floor_z_m + 1.1,
                0.16,
                0.16,
                2.2,
                MountingSurfaceMaterial.RENDER,
                parent_id="house.main",
                tags=("porch-column",),
            ),
            _scene_object(
                "house.porch.column.east",
                SceneObjectType.PORCH,
                door_centre_x_m + 0.47,
                profile.front_y_m - 0.92,
                profile.entrance_floor_z_m + 1.1,
                0.16,
                0.16,
                2.2,
                MountingSurfaceMaterial.RENDER,
                parent_id="house.main",
                tags=("porch-column",),
            ),
        )
    )
