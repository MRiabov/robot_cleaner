"""Projected entry, bay, conservatory, and dormer geometry."""

from math import radians, tan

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


def _add_entry_steps(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Model raised-basement stairs as physical risers, not a painted slope."""
    for index in range(3):
        # Index zero is nearest the facade.  It must be the highest riser so a
        # pedestrian travelling out toward the street descends rather than
        # climbing away from the front door.
        height_m = (3 - index) * profile.floor_z_m / 3.0
        objects.append(
            _object(
                f"house.entry.step.{index + 1}",
                SceneObjectKind.STEP,
                centre_x_m - 0.25,
                profile.front_y_m - 0.25 - index * 0.22,
                height_m / 2.0,
                1.5,
                0.44,
                height_m,
                SurfaceMaterial.STONE,
                parent_id="house.main",
                tags=("entrance-stair",),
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
    """Model a closed rectangular box bay with separately framed side glazing."""
    direction = -1.0 if side == "west" else 1.0
    bay_x_m = centre_x_m + direction * profile.width_m * 0.29
    bay_y_m = profile.front_y_m - 0.62
    bottom_z_m = profile.floor_z_m + 0.85
    prefix = "house.bay" if profile.bay_count < 2 else f"house.bay.{side}"
    objects.extend(
        (
            _object(
                f"{prefix}.support-slab",
                SceneObjectKind.BAY,
                bay_x_m,
                (bay_y_m + profile.front_y_m) / 2.0,
                bottom_z_m + 0.035,
                2.25,
                profile.front_y_m - bay_y_m,
                0.12,
                SurfaceMaterial.STONE,
                parent_id="house.main",
                tags=("box-bay", "facade-attached", "support-slab"),
            ),
            _object(
                f"{prefix}.front.pane",
                SceneObjectKind.PANE,
                bay_x_m - 0.43125,
                bay_y_m,
                bottom_z_m + 0.82,
                0.7875,
                0.035,
                1.45,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=(
                    "cleanable",
                    "bay-front",
                    "rectangular-bay",
                    "complex-glazing",
                ),
            ),
            _object(
                f"{prefix}.front.pane.east",
                SceneObjectKind.PANE,
                bay_x_m + 0.43125,
                bay_y_m,
                bottom_z_m + 0.82,
                0.7875,
                0.035,
                1.45,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=(
                    "cleanable",
                    "bay-front",
                    "rectangular-bay",
                    "complex-glazing",
                ),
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
                tags=("box-bay", "rectangular-bay", "exterior-member"),
            ),
            *(
                _object(
                    f"{prefix}.front.frame.{edge}",
                    SceneObjectKind.WINDOW_FRAME,
                    bay_x_m + x_offset_m,
                    bay_y_m - 0.03,
                    bottom_z_m + z_offset_m,
                    width_m,
                    0.10,
                    height_m,
                    SurfaceMaterial.UPVC,
                    parent_id="house.main",
                    protected=True,
                    tags=("box-bay", "rectangular-bay", "window-frame"),
                )
                for edge, x_offset_m, z_offset_m, width_m, height_m in (
                    ("west", -0.87, 0.82, 0.09, 1.63),
                    ("east", 0.87, 0.82, 0.09, 1.63),
                    ("bottom", 0.0, 0.05, 1.83, 0.09),
                    ("top", 0.0, 1.59, 1.83, 0.09),
                )
            ),
            _object(
                f"{prefix}.front.sill",
                SceneObjectKind.WINDOW_SILL,
                bay_x_m,
                bay_y_m - 0.08,
                bottom_z_m - 0.015,
                1.98,
                0.30,
                0.10,
                SurfaceMaterial.STONE,
                parent_id="house.main",
                protected=True,
                tags=("box-bay", "rectangular-bay", "projecting-sill"),
            ),
            _object(
                f"{prefix}.roof-cap",
                SceneObjectKind.BAY,
                bay_x_m,
                bay_y_m + 0.16,
                bottom_z_m + 1.68,
                2.25,
                1.18,
                0.14,
                SurfaceMaterial.SLATE,
                parent_id="house.main",
                protected=True,
                tags=("box-bay", "rectangular-bay", "weather-cap"),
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
    front_frame_rear_y_m = bay_y_m + 0.02
    rear_frame_front_y_m = profile.front_y_m - 0.10
    side_pane_y_m = (front_frame_rear_y_m + rear_frame_front_y_m) / 2.0
    side_pane_depth_m = rear_frame_front_y_m - front_frame_rear_y_m
    side_member_depth_m = profile.front_y_m - 0.05 - (bay_y_m - 0.03)
    for side_name, side_direction in (("west", -1.0), ("east", 1.0)):
        side_x_m = bay_x_m + side_direction * 0.87
        objects.extend(
            (
                _object(
                    f"{prefix}.side.{side_name}",
                    SceneObjectKind.PANE,
                    side_x_m,
                    side_pane_y_m,
                    bottom_z_m + 0.82,
                    0.035,
                    side_pane_depth_m,
                    1.45,
                    SurfaceMaterial.GLASS,
                    parent_id="house.main",
                    reachable=False,
                    tags=(
                        "box-bay",
                        "rectangular-side",
                        "complex-glazing",
                        "non-target",
                    ),
                ),
                _object(
                    f"{prefix}.side.{side_name}.frame.rear",
                    SceneObjectKind.WINDOW_FRAME,
                    side_x_m,
                    profile.front_y_m - 0.05,
                    bottom_z_m + 0.82,
                    0.10,
                    0.10,
                    1.63,
                    SurfaceMaterial.UPVC,
                    parent_id="house.main",
                    protected=True,
                    tags=("box-bay", "rectangular-side", "window-frame"),
                ),
                *(
                    _object(
                        f"{prefix}.side.{side_name}.frame.{edge}",
                        SceneObjectKind.WINDOW_FRAME,
                        side_x_m,
                        side_pane_y_m,
                        bottom_z_m + z_offset_m,
                        0.10,
                        side_member_depth_m,
                        0.09,
                        SurfaceMaterial.UPVC,
                        parent_id="house.main",
                        protected=True,
                        tags=("box-bay", "rectangular-side", "window-frame"),
                    )
                    for edge, z_offset_m in (("bottom", 0.05), ("top", 1.59))
                ),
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
