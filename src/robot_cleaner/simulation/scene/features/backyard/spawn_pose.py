"""Terrain-aligned robot spawn pose geometry."""

from __future__ import annotations

from math import asin, atan, atan2, cos, pi, sin
from typing import cast

from robot_cleaner.shared.geometry.primitives.primitives import Point2D

CHASSIS_WIDTH_M = 0.74
CHASSIS_LENGTH_M = 0.92
WHEEL_TRACK_M = 0.55
WHEELBASE_M = 0.42
_WHEEL_CENTER_BELOW_ROOT_M = 0.055
_WHEEL_RADIUS_M = 0.10
_WHEEL_HALF_WIDTH_M = 0.035


def bidirectional_yaw(yaw_rad: float) -> float:
    """Canonicalize an equivalent fore/aft chassis heading."""
    yaw_rad = atan2(sin(yaw_rad), cos(yaw_rad))
    if yaw_rad > pi / 2.0:
        return yaw_rad - pi
    if yaw_rad < -pi / 2.0:
        return yaw_rad + pi
    return yaw_rad


def roll_pitch(
    quaternion_xyzw: tuple[float, float, float, float],
) -> tuple[float, float]:
    """Resolve roll and pitch from an xyzw quaternion."""
    x, y, z, w = quaternion_xyzw
    roll_rad = atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    pitch_sine = max(-1.0, min(1.0, 2.0 * (w * y - z * x)))
    return roll_rad, asin(pitch_sine)


def terrain_aligned_reset(
    sampled_heights_m: tuple[float, ...],
    *,
    yaw_rad: float = 0.0,
) -> tuple[
    tuple[float, float, float, float],
    float,
    tuple[float, float, float, float],
]:
    """Fit four wheel supports and lift the chassis only to avoid penetration."""
    if len(sampled_heights_m) != 4:
        raise ValueError("O5_SPAWN_SUPPORT_SAMPLE_COUNT_INVALID")
    forward_gradient = (
        (sampled_heights_m[2] + sampled_heights_m[3]) / 2.0
        - (sampled_heights_m[0] + sampled_heights_m[1]) / 2.0
    ) / WHEELBASE_M
    lateral_gradient = (
        (sampled_heights_m[1] + sampled_heights_m[3]) / 2.0
        - (sampled_heights_m[0] + sampled_heights_m[2]) / 2.0
    ) / WHEEL_TRACK_M
    roll_rad = atan(lateral_gradient)
    pitch_rad = -atan(forward_gradient)
    half_yaw = yaw_rad / 2.0
    half_roll = roll_rad / 2.0
    half_pitch = pitch_rad / 2.0
    sin_yaw, cos_yaw = sin(half_yaw), cos(half_yaw)
    sin_roll, cos_roll = sin(half_roll), cos(half_roll)
    sin_pitch, cos_pitch = sin(half_pitch), cos(half_pitch)
    quaternion_xyzw = (
        cos_yaw * cos_pitch * sin_roll - sin_yaw * sin_pitch * cos_roll,
        cos_yaw * sin_pitch * cos_roll + sin_yaw * cos_pitch * sin_roll,
        sin_yaw * cos_pitch * cos_roll - cos_yaw * sin_pitch * sin_roll,
        cos_yaw * cos_pitch * cos_roll + sin_yaw * sin_pitch * sin_roll,
    )
    local_offsets = tuple(
        (forward_m, lateral_m)
        for forward_m in (-WHEELBASE_M / 2.0, WHEELBASE_M / 2.0)
        for lateral_m in (-WHEEL_TRACK_M / 2.0, WHEEL_TRACK_M / 2.0)
    )
    support_intercept_m = max(
        height_m - forward_gradient * forward_m - lateral_gradient * lateral_m
        for (forward_m, lateral_m), height_m in zip(
            local_offsets, sampled_heights_m, strict=True
        )
    )
    wheel_gaps_m = cast(
        tuple[float, float, float, float],
        tuple(
            max(
                0.0,
                support_intercept_m
                + forward_gradient * forward_m
                + lateral_gradient * lateral_m
                - height_m,
            )
            for (forward_m, lateral_m), height_m in zip(
                local_offsets, sampled_heights_m, strict=True
            )
        ),
    )
    root_axis_vertical = cos(roll_rad) * cos(pitch_rad)
    wheel_axis_vertical = cos(pitch_rad) * sin(roll_rad)
    # Each represented M3 wheel is a finite cylinder whose axle follows the
    # chassis-local Y axis. Its lowest world-space point therefore includes
    # both the radial support extent and the cylinder half-width when rolled.
    wheel_vertical_extent_m = _WHEEL_RADIUS_M * (
        1.0 - wheel_axis_vertical**2
    ) ** 0.5 + _WHEEL_HALF_WIDTH_M * abs(wheel_axis_vertical)
    vertical_root_offset_m = (
        _WHEEL_CENTER_BELOW_ROOT_M * root_axis_vertical + wheel_vertical_extent_m
    )
    return (
        quaternion_xyzw,
        support_intercept_m + vertical_root_offset_m,
        wheel_gaps_m,
    )


def chassis_footprint(center: Point2D, yaw_rad: float = 0.0) -> tuple[Point2D, ...]:
    """Return the four corners of the complete rotated chassis footprint."""
    return _rotated_points(
        center,
        yaw_rad,
        forward_offsets=(-CHASSIS_LENGTH_M / 2.0, CHASSIS_LENGTH_M / 2.0),
        lateral_offsets=(-CHASSIS_WIDTH_M / 2.0, CHASSIS_WIDTH_M / 2.0),
    )


def wheel_support_points(center: Point2D, yaw_rad: float = 0.0) -> tuple[Point2D, ...]:
    """Return the four represented M3 wheel-ground sample locations."""
    return _rotated_points(
        center,
        yaw_rad,
        forward_offsets=(-WHEELBASE_M / 2.0, WHEELBASE_M / 2.0),
        lateral_offsets=(-WHEEL_TRACK_M / 2.0, WHEEL_TRACK_M / 2.0),
    )


def _rotated_points(
    center: Point2D,
    yaw_rad: float,
    *,
    forward_offsets: tuple[float, float],
    lateral_offsets: tuple[float, float],
) -> tuple[Point2D, ...]:
    forward_axis = (cos(yaw_rad), sin(yaw_rad))
    lateral_axis = (-sin(yaw_rad), cos(yaw_rad))
    return tuple(
        Point2D(
            x_m=(
                center.x_m + forward_axis[0] * forward_m + lateral_axis[0] * lateral_m
            ),
            y_m=(
                center.y_m + forward_axis[1] * forward_m + lateral_axis[1] * lateral_m
            ),
        )
        for forward_m in forward_offsets
        for lateral_m in lateral_offsets
    )
