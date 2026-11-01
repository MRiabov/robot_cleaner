"""Simulator-neutral motion frames for operating window leaves."""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, cos, hypot, radians, sin, sqrt

from robot_cleaner.shared.geometry.primitives.primitives import Transform3D, Vec3
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry


@dataclass(frozen=True)
class CasementMotionGeometry:
    """Closed/open physical opening panel poses and their conservative scene envelope.

    This is deliberately simulator-neutral: it uses the same oriented boxes
    sent to OpenUSD and the backend and does not assume a backend sweep query.
    """

    closed_opening_panel: BoxGeometry
    open_opening_panel: BoxGeometry
    motion_envelope: BoxGeometry
    restrictor_stays: tuple[BoxGeometry, BoxGeometry]


@dataclass(frozen=True)
class TopHungMotionGeometry:
    """A top-hung outward opening panel and the two stays supporting its lower edge."""

    closed_opening_panel: BoxGeometry
    open_opening_panel: BoxGeometry
    motion_envelope: BoxGeometry
    restrictor_stays: tuple[BoxGeometry, BoxGeometry]


@dataclass(frozen=True)
class VerticalSashMotionGeometry:
    """A vertically translated sash and its two fixed guide/balance channels."""

    closed_opening_panel: BoxGeometry
    open_opening_panel: BoxGeometry
    motion_envelope: BoxGeometry
    balance_channels: tuple[BoxGeometry, BoxGeometry]


def derive_casement_motion_geometry(
    closed_opening_panel: BoxGeometry,
    *,
    hinge_local_x_m: float,
    opening_yaw_deg: float,
    maximum_opening_yaw_deg: float = 90.0,
) -> CasementMotionGeometry:
    """Rotate an upright casement about one local vertical hinge and bound it.

    `hinge_local_x_m` is measured in the closed pane-local frame.  The result
    has the exact opened mesh pose plus an axis-aligned envelope spanning both
    positions, which is suitable for a review render or policy clearance check.
    The physical open opening panel stays the collidable scene object; the
    envelope must not be created as a second collision proxy.
    """
    if closed_opening_panel.roll_deg != 0.0 or closed_opening_panel.pitch_deg != 0.0:
        raise ValueError("O4_CASEMENT_REQUIRES_UPRIGHT_OPENING_PANEL")
    if not 0.0 < maximum_opening_yaw_deg <= 90.0:
        raise ValueError("O4_CASEMENT_OPENING_LIMIT_INVALID")
    if abs(opening_yaw_deg) > maximum_opening_yaw_deg:
        raise ValueError("O4_CASEMENT_OPENING_LIMIT_EXCEEDED")
    half_width_m = closed_opening_panel.size_x_m / 2.0
    if not -half_width_m <= hinge_local_x_m <= half_width_m:
        raise ValueError("O4_CASEMENT_HINGE_OUTSIDE_OPENING_PANEL")
    closed_yaw_rad = radians(closed_opening_panel.yaw_deg)
    hinge_x_m = closed_opening_panel.center_x_m + hinge_local_x_m * cos(closed_yaw_rad)
    hinge_y_m = closed_opening_panel.center_y_m + hinge_local_x_m * sin(closed_yaw_rad)
    open_yaw_deg = closed_opening_panel.yaw_deg + opening_yaw_deg
    open_yaw_rad = radians(open_yaw_deg)
    centre_from_hinge_m = -hinge_local_x_m
    open_opening_panel = closed_opening_panel.model_copy(
        update={
            "center_x_m": hinge_x_m + centre_from_hinge_m * cos(open_yaw_rad),
            "center_y_m": hinge_y_m + centre_from_hinge_m * sin(open_yaw_rad),
            "yaw_deg": open_yaw_deg,
        }
    )
    closed_transform = closed_opening_panel.shared_geometry.transform
    open_transform = open_opening_panel.shared_geometry.transform
    free_edge_local_x_m = -hinge_local_x_m
    frame_anchor_local_x_m = free_edge_local_x_m * 0.72
    opening_panel_anchor_local_x_m = free_edge_local_x_m * 0.58
    stay_z_offsets_m = (
        -closed_opening_panel.size_z_m / 2.0 + 0.09,
        closed_opening_panel.size_z_m / 2.0 - 0.09,
    )
    restrictor_stays = tuple(
        _bar_between_points(
            closed_transform.apply(
                Vec3(
                    x_m=frame_anchor_local_x_m,
                    y_m=0.0,
                    z_m=z_offset_m,
                )
            ),
            open_transform.apply(
                Vec3(
                    x_m=opening_panel_anchor_local_x_m,
                    y_m=0.0,
                    z_m=z_offset_m,
                )
            ),
        )
        for z_offset_m in stay_z_offsets_m
    )
    return CasementMotionGeometry(
        closed_opening_panel=closed_opening_panel,
        open_opening_panel=open_opening_panel,
        motion_envelope=_bounds_envelope(closed_opening_panel, open_opening_panel),
        restrictor_stays=restrictor_stays,  # type: ignore[arg-type]
    )


def derive_top_hung_motion_geometry(
    closed_opening_panel: BoxGeometry,
    *,
    opening_angle_deg: float,
    maximum_opening_angle_deg: float = 45.0,
) -> TopHungMotionGeometry:
    """Rotate an outward awning section about its top edge with two side stays."""
    if closed_opening_panel.roll_deg != 0.0 or closed_opening_panel.pitch_deg != 0.0:
        raise ValueError("O4_TOP_HUNG_REQUIRES_UPRIGHT_OPENING_PANEL")
    if not 0.0 < maximum_opening_angle_deg <= 90.0:
        raise ValueError("O4_TOP_HUNG_OPENING_LIMIT_INVALID")
    if not 0.0 <= opening_angle_deg <= maximum_opening_angle_deg:
        raise ValueError("O4_TOP_HUNG_OPENING_LIMIT_EXCEEDED")
    closed_transform = closed_opening_panel.shared_geometry.transform
    hinge = closed_transform.apply(
        Vec3(x_m=0.0, y_m=0.0, z_m=closed_opening_panel.size_z_m / 2.0)
    )
    opening_roll_deg = -opening_angle_deg
    hinge_transform = Transform3D(
        translation=hinge,
        roll_deg=opening_roll_deg,
        yaw_deg=closed_opening_panel.yaw_deg,
    )
    open_center = hinge_transform.apply(
        Vec3(x_m=0.0, y_m=0.0, z_m=-closed_opening_panel.size_z_m / 2.0)
    )
    open_opening_panel = closed_opening_panel.model_copy(
        update={
            "center_x_m": open_center.x_m,
            "center_y_m": open_center.y_m,
            "center_z_m": open_center.z_m,
            "roll_deg": opening_roll_deg,
        }
    )
    side_offsets_m = (
        -closed_opening_panel.size_x_m / 2.0 + 0.06,
        closed_opening_panel.size_x_m / 2.0 - 0.06,
    )
    restrictor_stays = tuple(
        _bar_between_points(
            closed_transform.apply(
                Vec3(x_m=x_offset_m, y_m=0.0, z_m=-closed_opening_panel.size_z_m * 0.22)
            ),
            hinge_transform.apply(
                Vec3(x_m=x_offset_m, y_m=0.0, z_m=-closed_opening_panel.size_z_m + 0.10)
            ),
        )
        for x_offset_m in side_offsets_m
    )
    return TopHungMotionGeometry(
        closed_opening_panel=closed_opening_panel,
        open_opening_panel=open_opening_panel,
        motion_envelope=_bounds_envelope(closed_opening_panel, open_opening_panel),
        restrictor_stays=restrictor_stays,  # type: ignore[arg-type]
    )


def derive_vertical_sash_motion_geometry(
    closed_opening_panel: BoxGeometry,
    *,
    travel_m: float,
    maximum_travel_m: float,
    track_offset_m: float = -0.045,
) -> VerticalSashMotionGeometry:
    """Slide one sash upward in a separate exterior track without rotation."""
    if closed_opening_panel.roll_deg != 0.0 or closed_opening_panel.pitch_deg != 0.0:
        raise ValueError("O4_VERTICAL_SASH_REQUIRES_UPRIGHT_OPENING_PANEL")
    if not 0.0 < maximum_travel_m <= closed_opening_panel.size_z_m:
        raise ValueError("O4_VERTICAL_SASH_TRAVEL_LIMIT_INVALID")
    if not 0.0 <= travel_m <= maximum_travel_m:
        raise ValueError("O4_VERTICAL_SASH_TRAVEL_LIMIT_EXCEEDED")
    open_opening_panel = closed_opening_panel.model_copy(
        update={
            "center_y_m": closed_opening_panel.center_y_m + track_offset_m,
            "center_z_m": closed_opening_panel.center_z_m + travel_m,
        }
    )
    channel_height_m = closed_opening_panel.size_z_m + maximum_travel_m + 0.12
    channel_center_z_m = closed_opening_panel.center_z_m + maximum_travel_m / 2.0
    balance_channels = tuple(
        BoxGeometry(
            center_x_m=closed_opening_panel.center_x_m
            + direction * (closed_opening_panel.size_x_m / 2.0 + 0.035),
            center_y_m=closed_opening_panel.center_y_m + track_offset_m / 2.0,
            center_z_m=channel_center_z_m,
            size_x_m=0.035,
            size_y_m=0.045,
            size_z_m=channel_height_m,
            yaw_deg=closed_opening_panel.yaw_deg,
        )
        for direction in (-1.0, 1.0)
    )
    return VerticalSashMotionGeometry(
        closed_opening_panel=closed_opening_panel,
        open_opening_panel=open_opening_panel,
        motion_envelope=_bounds_envelope(closed_opening_panel, open_opening_panel),
        balance_channels=balance_channels,  # type: ignore[arg-type]
    )


def _bounds_envelope(
    closed_opening_panel: BoxGeometry, open_opening_panel: BoxGeometry
) -> BoxGeometry:
    closed_bounds = closed_opening_panel.world_frame_bounds
    open_bounds = open_opening_panel.world_frame_bounds
    minimum_x_m = min(closed_bounds.minimum.x_m, open_bounds.minimum.x_m)
    maximum_x_m = max(closed_bounds.maximum.x_m, open_bounds.maximum.x_m)
    minimum_y_m = min(closed_bounds.minimum.y_m, open_bounds.minimum.y_m)
    maximum_y_m = max(closed_bounds.maximum.y_m, open_bounds.maximum.y_m)
    minimum_z_m = min(closed_bounds.minimum.z_m, open_bounds.minimum.z_m)
    maximum_z_m = max(closed_bounds.maximum.z_m, open_bounds.maximum.z_m)
    return BoxGeometry(
        center_x_m=(minimum_x_m + maximum_x_m) / 2.0,
        center_y_m=(minimum_y_m + maximum_y_m) / 2.0,
        center_z_m=(minimum_z_m + maximum_z_m) / 2.0,
        size_x_m=maximum_x_m - minimum_x_m,
        size_y_m=maximum_y_m - minimum_y_m,
        size_z_m=maximum_z_m - minimum_z_m,
    )


def _bar_between_points(start: Vec3, end: Vec3) -> BoxGeometry:
    dx_m = end.x_m - start.x_m
    dy_m = end.y_m - start.y_m
    dz_m = end.z_m - start.z_m
    horizontal_m = hypot(dx_m, dy_m)
    length_m = sqrt(horizontal_m**2 + dz_m**2)
    if length_m <= 0.005:
        raise ValueError("O4_WINDOW_HARDWARE_DEGENERATE")
    return BoxGeometry(
        center_x_m=(start.x_m + end.x_m) / 2.0,
        center_y_m=(start.y_m + end.y_m) / 2.0,
        center_z_m=(start.z_m + end.z_m) / 2.0,
        size_x_m=length_m,
        size_y_m=0.024,
        size_z_m=0.024,
        pitch_deg=-atan2(dz_m, horizontal_m) * 180.0 / 3.141592653589793,
        yaw_deg=atan2(dy_m, dx_m) * 180.0 / 3.141592653589793,
    )
