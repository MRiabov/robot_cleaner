"""Projected bays, conservatories, dormers, and clerestories."""

from math import atan2, cos, degrees, hypot, radians, tan

from robot_cleaner.simulation.scene.features.glazing.models import (
    PolygonPaneGeometry,
)
from robot_cleaner.simulation.scene.features.house_structure.roofs import (
    _add_picture_surround,
)
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    HouseShellProfile,
    _eaves_world_frame_z_m,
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

_CANTED_BAY_CONTAINMENT_MARGIN_M = 0.68
_CONSERVATORY_PROJECTION_M = 1.35
_CONSERVATORY_BASE_Z_M = 0.20
_CONSERVATORY_PANE_HEIGHT_M = 2.30
_CONSERVATORY_HALF_WIDTH_M = 1.48
_CONSERVATORY_EAVE_HALF_WIDTH_M = 1.53
_CONSERVATORY_ROOF_PITCH_DEG = 20.0
_CONSERVATORY_ROOF_OVERHANG_M = 0.05
_CONSERVATORY_MEMBER_M = 0.07
# Mullions set the rear elevation's three clear bays; the panes are derived from
# these so a pane edge cannot drift off a mullion face.
_CONSERVATORY_MULLIONS_U_M = (-1.45, -0.5, 0.5, 1.45)


def _canted_bay_dimensions_m(backing_width_m: float) -> tuple[float, float, float]:
    """Return front half-width, back half-width and 45-degree projection."""
    front_half_width_m = max(0.58, min(0.68, backing_width_m * 0.42))
    projection_m = 0.45
    return front_half_width_m, front_half_width_m + projection_m, projection_m


def _contained_canted_bay_centre_x_m(
    *,
    backing_width_m: float,
    front_elevation_left_x_m: float,
    front_elevation_right_x_m: float,
) -> float:
    """Inset a bay far enough to retain a visible 0.5–0.7 m corner reveal."""
    _, back_half_width_m, _ = _canted_bay_dimensions_m(backing_width_m)
    minimum_x_m = (
        front_elevation_left_x_m + back_half_width_m + _CANTED_BAY_CONTAINMENT_MARGIN_M
    )
    maximum_x_m = (
        front_elevation_right_x_m - back_half_width_m - _CANTED_BAY_CONTAINMENT_MARGIN_M
    )
    if minimum_x_m > maximum_x_m:
        raise ValueError("CANTED_BAY_FRONT_ELEVATION_CAPACITY_EXCEEDED")
    # Current grammar emits the canted bay on the east side, so use its
    # contained east anchor consistently.
    return maximum_x_m


def _add_canted_bay_plane(
    objects: list[SceneObject],
    *,
    prefix: str,
    plane_id: str,
    start_xy_m: tuple[float, float],
    end_xy_m: tuple[float, float],
    outward_xy: tuple[float, float],
    floor_z_m: float,
    window_rows: tuple[tuple[str, float, float], ...],
    add_centre_mullion: bool,
    pier_width_m: float,
) -> None:
    """Build one aperture-bearing wall plane of a canted bay."""
    delta_x_m = end_xy_m[0] - start_xy_m[0]
    delta_y_m = end_xy_m[1] - start_xy_m[1]
    span_m = hypot(delta_x_m, delta_y_m)
    yaw_deg = degrees(atan2(delta_y_m, delta_x_m))
    centre_x_m = (start_xy_m[0] + end_xy_m[0]) / 2.0
    centre_y_m = (start_xy_m[1] + end_xy_m[1]) / 2.0
    wall_top_m = window_rows[-1][1] + window_rows[-1][2] + 0.28
    frame_width_m = 0.075
    opening_span_m = span_m - 2.0 * pier_width_m
    pane_width_m = opening_span_m - 2.0 * frame_width_m
    if pane_width_m <= 0.10:
        raise ValueError("CANTED_BAY_WINDOW_APERTURE_TOO_NARROW")
    parent_id = f"{prefix}.foundation"

    levels = sorted(
        {
            0.0,
            wall_top_m,
            *(bottom_m for _, bottom_m, _ in window_rows),
            *(bottom_m + height_m for _, bottom_m, height_m in window_rows),
        }
    )
    for wall_band_index, (low_m, high_m) in enumerate(zip(levels, levels[1:])):
        if any(
            bottom_m <= low_m and bottom_m + height_m >= high_m
            for _, bottom_m, height_m in window_rows
        ):
            continue
        objects.append(
            _scene_object(
                f"{prefix}.{plane_id}.wall.band.{wall_band_index}",
                SceneObjectType.BAY,
                centre_x_m,
                centre_y_m,
                floor_z_m + (low_m + high_m) / 2.0,
                span_m,
                0.20,
                high_m - low_m,
                MountingSurfaceMaterial.BRICK,
                parent_id=parent_id,
                yaw_deg=yaw_deg,
                tags=("canted-bay", "structural-wall", plane_id),
            )
        )
    for edge, lateral_sign in (("west", -1.0), ("east", 1.0)):
        edge_x_m = (
            centre_x_m
            + delta_x_m / span_m * lateral_sign * (span_m - pier_width_m) / 2.0
        )
        edge_y_m = (
            centre_y_m
            + delta_y_m / span_m * lateral_sign * (span_m - pier_width_m) / 2.0
        )
        objects.append(
            _scene_object(
                f"{prefix}.{plane_id}.wall.pier.{edge}",
                SceneObjectType.BAY,
                edge_x_m,
                edge_y_m,
                floor_z_m + wall_top_m / 2.0,
                pier_width_m,
                0.20,
                wall_top_m,
                MountingSurfaceMaterial.BRICK,
                parent_id=parent_id,
                yaw_deg=yaw_deg,
                tags=("canted-bay", "structural-wall", "masonry-pier", plane_id),
            )
        )
    for row_id, bottom_m, height_m in window_rows:
        pane_x_m = centre_x_m + outward_xy[0] * 0.11
        pane_y_m = centre_y_m + outward_xy[1] * 0.11
        pane_z_m = floor_z_m + bottom_m + height_m / 2.0
        pane_id = (
            f"{prefix}.{plane_id}.pane"
            if row_id == "lower"
            else f"{prefix}.{plane_id}.{row_id}.pane"
        )
        objects.append(
            _scene_object(
                pane_id,
                SceneObjectType.PANE,
                pane_x_m,
                pane_y_m,
                pane_z_m,
                pane_width_m,
                0.035,
                height_m,
                MountingSurfaceMaterial.GLASS,
                # Pane ownership remains on the canonical house elevation root;
                # the bay foundation owns only the projected structural members.
                parent_id="house.main",
                yaw_deg=yaw_deg,
                reachable=False,
                tags=(
                    "cleanable",
                    "canted-bay",
                    "complex-glazing",
                    plane_id,
                    row_id,
                ),
            )
        )
        for side, lateral_sign in (("west", -1.0), ("east", 1.0)):
            frame_x_m = (
                centre_x_m
                + delta_x_m
                / span_m
                * lateral_sign
                * (opening_span_m - frame_width_m)
                / 2.0
            )
            frame_y_m = (
                centre_y_m
                + delta_y_m
                / span_m
                * lateral_sign
                * (opening_span_m - frame_width_m)
                / 2.0
            )
            objects.append(
                _scene_object(
                    f"{prefix}.{plane_id}.{row_id}.frame.{side}",
                    SceneObjectType.WINDOW_FRAME,
                    frame_x_m + outward_xy[0] * 0.105,
                    frame_y_m + outward_xy[1] * 0.105,
                    pane_z_m,
                    frame_width_m,
                    0.075,
                    height_m,
                    MountingSurfaceMaterial.UPVC,
                    parent_id=parent_id,
                    yaw_deg=yaw_deg,
                    protected=True,
                    tags=("canted-bay", "exterior-member", plane_id, row_id),
                )
            )
        for rail, z_m in (
            ("sill", floor_z_m + bottom_m),
            ("head", floor_z_m + bottom_m + height_m),
        ):
            objects.append(
                _scene_object(
                    f"{prefix}.{plane_id}.{row_id}.frame.{rail}",
                    SceneObjectType.WINDOW_FRAME,
                    pane_x_m,
                    pane_y_m,
                    z_m,
                    opening_span_m,
                    0.09,
                    0.10,
                    MountingSurfaceMaterial.UPVC,
                    parent_id=parent_id,
                    yaw_deg=yaw_deg,
                    protected=True,
                    tags=("canted-bay", "exterior-member", plane_id),
                )
            )
        if add_centre_mullion:
            objects.append(
                _scene_object(
                    f"{prefix}.{plane_id}.{row_id}.frame.mullion",
                    SceneObjectType.WINDOW_FRAME,
                    pane_x_m,
                    pane_y_m,
                    pane_z_m,
                    0.075,
                    0.09,
                    height_m,
                    MountingSurfaceMaterial.UPVC,
                    parent_id=parent_id,
                    yaw_deg=yaw_deg,
                    protected=True,
                    tags=("canted-bay", "exterior-member", "mullion"),
                )
            )


def _add_canted_bay(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    *,
    backing_width_m: float,
    front_elevation_left_x_m: float,
    front_elevation_right_x_m: float,
) -> None:
    """Create a contained shallow bay sized from its backing front-elevation aperture."""
    if profile.bay_storeys not in {1, 2} or profile.bay_storeys > len(profile.levels):
        raise ValueError("CANTED_BAY_STOREYS_OUT_OF_RANGE")
    if backing_width_m <= 0.0:
        raise ValueError("CANTED_BAY_BACKING_WIDTH_NON_POSITIVE")
    prefix = "house.bay"
    front_half_width_m, back_half_width_m, projection_m = _canted_bay_dimensions_m(
        backing_width_m
    )
    bay_x_m = _contained_canted_bay_centre_x_m(
        backing_width_m=backing_width_m,
        front_elevation_left_x_m=front_elevation_left_x_m,
        front_elevation_right_x_m=front_elevation_right_x_m,
    )
    front_y_m = profile.front_y_m - projection_m
    if profile.bay_window_style == "punched":
        window_rows = (("lower", 0.75, 1.45),)
        pier_width_m = 0.15
    elif profile.bay_window_style == "full":
        window_rows = (("lower", 0.22, 2.00),)
        pier_width_m = 0.10
    else:
        raise ValueError("CANTED_BAY_WINDOW_STYLE_UNSUPPORTED")
    if profile.bay_storeys == 2:
        upper_row = (
            ("upper", 3.05, 1.35)
            if profile.bay_window_style == "punched"
            else ("upper", 2.72, 2.00)
        )
        window_rows = (*window_rows, upper_row)
    wall_top_m = window_rows[-1][1] + window_rows[-1][2] + 0.28

    objects.extend(
        (
            _scene_object(
                f"{prefix}.foundation",
                SceneObjectType.BAY,
                bay_x_m,
                profile.front_y_m - projection_m / 2.0,
                profile.base_floor_z_m / 2.0,
                2.0 * front_half_width_m,
                projection_m,
                profile.base_floor_z_m,
                MountingSurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=("canted-bay", "foundation", "ground-supported"),
            ),
            _scene_object(
                f"{prefix}.roof",
                SceneObjectType.ROOF,
                bay_x_m,
                profile.front_y_m - projection_m / 2.0,
                profile.entrance_floor_z_m + wall_top_m + 0.08,
                2.0 * front_half_width_m + 0.10,
                projection_m + 0.10,
                0.16,
                MountingSurfaceMaterial.SLATE,
                parent_id=f"{prefix}.foundation",
                tags=("canted-bay", "flat-cap", f"{profile.bay_storeys}-storey"),
            ),
        )
    )
    planes = (
        (
            "side.west",
            (bay_x_m - back_half_width_m, profile.front_y_m),
            (bay_x_m - front_half_width_m, front_y_m),
            (-(2**-0.5), -(2**-0.5)),
            False,
        ),
        (
            "front",
            (bay_x_m - front_half_width_m, front_y_m),
            (bay_x_m + front_half_width_m, front_y_m),
            (0.0, -1.0),
            True,
        ),
        (
            "side.east",
            (bay_x_m + front_half_width_m, front_y_m),
            (bay_x_m + back_half_width_m, profile.front_y_m),
            (2**-0.5, -(2**-0.5)),
            False,
        ),
    )
    roof_z_m = profile.entrance_floor_z_m + wall_top_m + 0.08
    roof_edges = (
        (
            "rear",
            (bay_x_m - back_half_width_m, profile.front_y_m - 0.04),
            (bay_x_m + back_half_width_m, profile.front_y_m - 0.04),
        ),
        (
            "front",
            (bay_x_m - front_half_width_m, front_y_m),
            (bay_x_m + front_half_width_m, front_y_m),
        ),
        (
            "west",
            (bay_x_m - back_half_width_m, profile.front_y_m),
            (bay_x_m - front_half_width_m, front_y_m),
        ),
        (
            "east",
            (bay_x_m + front_half_width_m, front_y_m),
            (bay_x_m + back_half_width_m, profile.front_y_m),
        ),
    )
    for edge_id, start_xy_m, end_xy_m in roof_edges:
        delta_x_m = end_xy_m[0] - start_xy_m[0]
        delta_y_m = end_xy_m[1] - start_xy_m[1]
        objects.append(
            _scene_object(
                f"{prefix}.roof.edge.{edge_id}",
                SceneObjectType.ROOF,
                (start_xy_m[0] + end_xy_m[0]) / 2.0,
                (start_xy_m[1] + end_xy_m[1]) / 2.0,
                roof_z_m,
                hypot(delta_x_m, delta_y_m) + 0.08,
                0.16,
                0.16,
                MountingSurfaceMaterial.SLATE,
                parent_id=f"{prefix}.roof",
                yaw_deg=degrees(atan2(delta_y_m, delta_x_m)),
                tags=("canted-bay", "flat-cap-edge", edge_id),
            )
        )
    for plane_id, start_xy_m, end_xy_m, outward_xy, add_mullion in planes:
        _add_canted_bay_plane(
            objects,
            prefix=prefix,
            plane_id=plane_id,
            start_xy_m=start_xy_m,
            end_xy_m=end_xy_m,
            outward_xy=outward_xy,
            floor_z_m=profile.entrance_floor_z_m,
            window_rows=window_rows,
            add_centre_mullion=add_mullion,
            pier_width_m=pier_width_m,
        )
    # A frame drawn independently on each wall plane leaves a vertical slit at
    # the 135-degree joints because the two exterior offsets diverge.  Cover
    # each shared vertex with one continuous full-height corner post, positioned
    # on the exterior angle bisector.
    corner_posts = (
        (
            "rear.west",
            (bay_x_m - back_half_width_m, profile.front_y_m),
            (-(2**-0.5), -(2**-0.5)),
        ),
        (
            "front.west",
            (bay_x_m - front_half_width_m, front_y_m),
            (-0.3826834324, -0.9238795325),
        ),
        (
            "front.east",
            (bay_x_m + front_half_width_m, front_y_m),
            (0.3826834324, -0.9238795325),
        ),
        (
            "rear.east",
            (bay_x_m + back_half_width_m, profile.front_y_m),
            (2**-0.5, -(2**-0.5)),
        ),
    )
    for joint_id, vertex_xy_m, outward_xy in corner_posts:
        objects.append(
            _scene_object(
                f"{prefix}.joint.{joint_id}",
                SceneObjectType.BAY,
                vertex_xy_m[0] + outward_xy[0] * 0.105,
                vertex_xy_m[1] + outward_xy[1] * 0.105,
                profile.entrance_floor_z_m + wall_top_m / 2.0,
                0.20,
                0.20,
                wall_top_m,
                MountingSurfaceMaterial.BRICK,
                parent_id=f"{prefix}.foundation",
                tags=("canted-bay", "structural-wall", "corner-pier", joint_id),
            )
        )


def _add_rear_conservatory(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add a genuinely multi-plane rear glazed extension, not a rear flat.

    A glazed extension is one assembly, so its parts are placed from the same
    numbers. The walls run from the base to the eave, the eave rail covers their
    top edge, and two pitched roof panes rise from that rail to a ridge over the
    centre line, where a ridge cap closes the joint and a gable pane closes the
    outer face. Every pane edge therefore lands on a member: an edge left 4 cm
    short of its mullion, or two roof panes 8 cm apart, shows the sky through a
    slot that no member covers.
    """
    if profile.rear_extension_rear_y_m is None:
        raise ValueError("CONSERVATORY_REQUIRES_EXTENSION_REAR_EDGE")
    # This is the named outer edge of the actual rear-extension component,
    # supplied by the job-site compiler; no house-relative placement offset leaks
    # across aggregate compilers.
    attachment_y_m = profile.rear_extension_rear_y_m
    outer_y_m = attachment_y_m + _CONSERVATORY_PROJECTION_M
    base_z_m = _CONSERVATORY_BASE_Z_M
    eave_z_m = base_z_m + _CONSERVATORY_PANE_HEIGHT_M
    pane_center_z_m = base_z_m + _CONSERVATORY_PANE_HEIGHT_M / 2.0
    half_width_m = _CONSERVATORY_HALF_WIDTH_M
    eave_half_width_m = _CONSERVATORY_EAVE_HALF_WIDTH_M
    pitch_rad = radians(_CONSERVATORY_ROOF_PITCH_DEG)
    ridge_half_width_m = _CONSERVATORY_MEMBER_M / 2.0
    slope_run_m = eave_half_width_m - ridge_half_width_m
    slope_rise_m = slope_run_m * tan(pitch_rad)
    slope_length_m = slope_run_m / cos(pitch_rad)
    ridge_z_m = eave_z_m + eave_half_width_m * tan(pitch_rad)
    objects.extend(
        (
            _scene_object(
                "house.conservatory.foundation",
                SceneObjectType.EXTENSION,
                centre_x_m,
                (attachment_y_m + outer_y_m) / 2.0,
                base_z_m / 2.0,
                half_width_m * 2.0 + 0.14,
                outer_y_m - attachment_y_m,
                base_z_m,
                MountingSurfaceMaterial.CONCRETE,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "foundation", "ground-supported"),
            ),
            _scene_object(
                "house.conservatory.base-rail.outer",
                SceneObjectType.WINDOW_SILL,
                centre_x_m,
                outer_y_m + 0.04,
                base_z_m,
                half_width_m * 2.0 + 0.14,
                0.10,
                0.12,
                MountingSurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "base-rail", "exterior-member"),
            ),
        )
    )
    # The rear elevation's apertures are the clear gaps between mullions; a pane
    # sized independently of them leaves a slot beside every mullion.
    for index in range(len(_CONSERVATORY_MULLIONS_U_M) - 1):
        left_u_m = _CONSERVATORY_MULLIONS_U_M[index] + _CONSERVATORY_MEMBER_M / 2.0
        right_u_m = _CONSERVATORY_MULLIONS_U_M[index + 1] - _CONSERVATORY_MEMBER_M / 2.0
        objects.append(
            _scene_object(
                f"house.conservatory.rear.pane.{index + 1}",
                SceneObjectType.PANE,
                centre_x_m + (left_u_m + right_u_m) / 2.0,
                outer_y_m,
                pane_center_z_m,
                right_u_m - left_u_m,
                0.035,
                _CONSERVATORY_PANE_HEIGHT_M,
                MountingSurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("conservatory", "non-target", "rear-glazing", "multi-plane"),
            )
        )
    for index, offset_x_m in enumerate(_CONSERVATORY_MULLIONS_U_M, start=1):
        objects.append(
            _scene_object(
                f"house.conservatory.rear.mullion.{index}",
                SceneObjectType.WINDOW_FRAME,
                centre_x_m + offset_x_m,
                outer_y_m + 0.04,
                base_z_m + (_CONSERVATORY_PANE_HEIGHT_M + 0.04) / 2.0,
                _CONSERVATORY_MEMBER_M,
                0.10,
                _CONSERVATORY_PANE_HEIGHT_M + 0.04,
                MountingSurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "exterior-member", "multi-plane"),
            )
        )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.extend(
            (
                _scene_object(
                    f"house.conservatory.side.{side}.pane",
                    SceneObjectType.PANE,
                    centre_x_m + direction * half_width_m,
                    (attachment_y_m + outer_y_m) / 2.0,
                    pane_center_z_m,
                    0.035,
                    _CONSERVATORY_PROJECTION_M - 0.01,
                    _CONSERVATORY_PANE_HEIGHT_M,
                    MountingSurfaceMaterial.GLASS,
                    parent_id="house.main",
                    reachable=False,
                    tags=(
                        "conservatory",
                        "side-glazing",
                        "multi-plane",
                        "non-target",
                    ),
                ),
                _scene_object(
                    f"house.conservatory.corner-post.{side}",
                    SceneObjectType.WINDOW_FRAME,
                    centre_x_m + direction * half_width_m,
                    outer_y_m,
                    base_z_m + (_CONSERVATORY_PANE_HEIGHT_M + 0.04) / 2.0,
                    0.10,
                    0.10,
                    _CONSERVATORY_PANE_HEIGHT_M + 0.04,
                    MountingSurfaceMaterial.UPVC,
                    parent_id="house.main",
                    protected=True,
                    tags=("conservatory", "exterior-member", "multi-plane"),
                ),
            )
        )
    for member, x_m, y_m, size_x_m, size_y_m in (
        (
            "eave.front",
            centre_x_m,
            outer_y_m,
            eave_half_width_m * 2.0 + 0.10,
            0.10,
        ),
        (
            "eave.west",
            centre_x_m - eave_half_width_m,
            (attachment_y_m + outer_y_m) / 2.0,
            0.10,
            _CONSERVATORY_PROJECTION_M + 0.04,
        ),
        (
            "eave.east",
            centre_x_m + eave_half_width_m,
            (attachment_y_m + outer_y_m) / 2.0,
            0.10,
            _CONSERVATORY_PROJECTION_M + 0.04,
        ),
    ):
        objects.append(
            _scene_object(
                f"house.conservatory.frame.{member}",
                SceneObjectType.WINDOW_FRAME,
                x_m,
                y_m,
                eave_z_m,
                size_x_m,
                size_y_m,
                0.08,
                MountingSurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "exterior-member", "eave-member"),
            )
        )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            _scene_object(
                f"house.conservatory.roof.pane.{1 if direction < 0.0 else 2}",
                SceneObjectType.PANE,
                centre_x_m + direction * (eave_half_width_m + ridge_half_width_m) / 2.0,
                (attachment_y_m + outer_y_m) / 2.0,
                eave_z_m + slope_rise_m / 2.0,
                slope_length_m,
                _CONSERVATORY_PROJECTION_M + _CONSERVATORY_ROOF_OVERHANG_M * 2.0,
                0.035,
                MountingSurfaceMaterial.GLASS,
                parent_id="house.main",
                protected=True,
                reachable=False,
                tags=(
                    "conservatory",
                    "roof-glazing",
                    "pitched-roof",
                    "multi-plane",
                    "non-target",
                    side,
                ),
                pitch_deg=direction * _CONSERVATORY_ROOF_PITCH_DEG,
            )
        )
        objects.append(
            _scene_object(
                f"house.conservatory.frame.rake.{side}",
                SceneObjectType.WINDOW_FRAME,
                centre_x_m + direction * (eave_half_width_m + ridge_half_width_m) / 2.0,
                outer_y_m,
                eave_z_m + slope_rise_m / 2.0,
                slope_length_m + 0.04,
                0.10,
                0.08,
                MountingSurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "exterior-member", "gable-member", side),
                pitch_deg=direction * _CONSERVATORY_ROOF_PITCH_DEG,
            )
        )
    objects.append(
        _scene_object(
            "house.conservatory.frame.ridge",
            SceneObjectType.WINDOW_FRAME,
            centre_x_m,
            (attachment_y_m + outer_y_m) / 2.0,
            ridge_z_m,
            _CONSERVATORY_MEMBER_M * 1.6,
            _CONSERVATORY_PROJECTION_M + _CONSERVATORY_ROOF_OVERHANG_M * 2.0,
            _CONSERVATORY_MEMBER_M,
            MountingSurfaceMaterial.UPVC,
            parent_id="house.main",
            protected=True,
            tags=("conservatory", "exterior-member", "ridge-member"),
        )
    )
    objects.append(
        SceneObject(
            semantic_id="house.conservatory.gable.front.pane",
            scene_object_type=SceneObjectType.PANE,
            interaction_role=InteractionRole.STATIC_COLLIDABLE,
            geometry=PolygonPaneGeometry(
                center_x_m=centre_x_m,
                center_y_m=outer_y_m,
                center_z_m=eave_z_m,
                vertices_xz_m=(
                    (-eave_half_width_m, 0.0),
                    (eave_half_width_m, 0.0),
                    (0.0, ridge_z_m - eave_z_m),
                ),
                thickness_m=0.035,
            ),
            material=MountingSurfaceMaterial.GLASS,
            owner="property_owner",
            parent_id="house.main",
            protected=True,
            reachable=False,
            tags=(
                "conservatory",
                "gable-glazing",
                "pitched-roof",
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
    bottom_z_m = profile.entrance_floor_z_m + 0.88
    objects.append(
        _scene_object(
            "house.bow-bay.foundation",
            SceneObjectType.BAY,
            bay_x_m,
            bay_y_m + 0.40,
            bottom_z_m / 2.0,
            2.55,
            1.40,
            bottom_z_m,
            MountingSurfaceMaterial.BRICK,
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
            _scene_object(
                f"house.bow-bay.pane.{name}",
                SceneObjectType.PANE,
                bay_x_m + offset_x_m,
                bay_y_m + offset_y_m,
                bottom_z_m + 0.78,
                0.72,
                0.035,
                1.38,
                MountingSurfaceMaterial.GLASS,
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
            _scene_object(
                f"house.bow-bay.mullion.{name}",
                SceneObjectType.WINDOW_FRAME,
                bay_x_m + offset_x_m,
                bay_y_m + offset_y_m,
                bottom_z_m + 0.78,
                0.08,
                0.10,
                1.46,
                MountingSurfaceMaterial.UPVC,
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
    centre_z_m = profile.entrance_floor_z_m + 3.05
    objects.extend(
        (
            _scene_object(
                "house.corner-oriel.front.pane",
                SceneObjectType.PANE,
                right_x_m + 0.38,
                side_y_m - 0.54,
                centre_z_m,
                0.90,
                0.035,
                1.10,
                MountingSurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("corner-oriel", "front-glazing", "complex-glazing", "non-target"),
            ),
            _scene_object(
                "house.corner-oriel.side.pane",
                SceneObjectType.PANE,
                right_x_m + 0.84,
                side_y_m,
                centre_z_m,
                0.035,
                0.90,
                1.10,
                MountingSurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("corner-oriel", "side-glazing", "complex-glazing", "non-target"),
            ),
            _scene_object(
                "house.corner-oriel.corner.pane",
                SceneObjectType.PANE,
                right_x_m + 0.62,
                side_y_m - 0.40,
                centre_z_m,
                0.66,
                0.035,
                1.10,
                MountingSurfaceMaterial.GLASS,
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
    dormer_z_m = _eaves_world_frame_z_m(profile) + min(0.95, rise_m * 0.54)
    objects.extend(
        (
            _scene_object(
                "house.dormer.pane",
                SceneObjectType.PANE,
                centre_x_m - profile.width_m * 0.23,
                profile.front_y_m - 0.17,
                dormer_z_m,
                0.84,
                0.035,
                0.92,
                MountingSurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("dormer", "complex-glazing", "non-target"),
            ),
            _scene_object(
                "house.dormer.canopy",
                SceneObjectType.ROOF,
                centre_x_m - profile.width_m * 0.23,
                profile.front_y_m - 0.33,
                dormer_z_m + 0.55,
                1.16,
                0.52,
                0.12,
                MountingSurfaceMaterial.SLATE,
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
    # The east elevation is centred on its exterior line and is 0.24 m thick;
    # place the pane wholly beyond it instead of embedding its glass volume.
    clerestory_x_m = centre_x_m + profile.width_m / 2.0 + 0.16
    clerestory_y_m = profile.front_y_m + profile.depth_m * 0.30
    clerestory_z_m = _eaves_world_frame_z_m(profile) - 0.58
    objects.append(
        _scene_object(
            "house.clerestory.pane",
            SceneObjectType.PANE,
            clerestory_x_m,
            clerestory_y_m,
            clerestory_z_m,
            0.035,
            1.18,
            0.46,
            MountingSurfaceMaterial.GLASS,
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
            _scene_object(
                f"house.clerestory.frame.surround.{side}",
                SceneObjectType.WINDOW_FRAME,
                clerestory_x_m + 0.035,
                frame_y_m,
                frame_z_m,
                0.10,
                size_y_m,
                size_z_m,
                MountingSurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("clerestory", "picture-surround", "exterior-member"),
            )
        )
