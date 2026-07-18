"""Shared R4/R5 placement math for the attached cleaning brush."""

from math import cos, sin

from robot_cleaner.simulation.robot.brush import BrushParameters


def head_origin(elevation: float) -> tuple[float, float]:
    pivot_x = -0.27
    pivot_z = 0.155 + 0.075 + 0.060 + 0.180
    head_distance = 0.05 + 1.45
    return (
        pivot_x + sin(elevation) * head_distance,
        pivot_z + cos(elevation) * head_distance,
    )


def brush_world_center(parameters: BrushParameters) -> tuple[float, float, float]:
    elevation = parameters.rest_elevation_rad
    head_x, head_z = head_origin(elevation)
    local_x, local_y, local_z = parameters.brush_center_in_head_m
    return (
        head_x + cos(elevation) * local_x + sin(elevation) * local_z,
        local_y,
        head_z - sin(elevation) * local_x + cos(elevation) * local_z,
    )


def rest_brush_front_x(parameters: BrushParameters) -> float:
    elevation = parameters.rest_elevation_rad
    center_x = brush_world_center(parameters)[0]
    half_x = parameters.brush_size_m[0] / 2.0
    half_z = parameters.brush_size_m[2] / 2.0
    return center_x + cos(elevation) * half_x + sin(elevation) * half_z


def pane_front_x(parameters: BrushParameters) -> float:
    return rest_brush_front_x(parameters) + parameters.pane_gap_at_rest_m


def mast_pivot() -> tuple[float, float, float]:
    """Return the task-local pivot shared by the URDF and cleaning IK."""
    return (-0.27, 0.0, 0.155 + 0.075 + 0.060 + 0.180)


def minimum_brush_axis_length(parameters: BrushParameters) -> float:
    """Distance from the mast pivot to the brush-front axis at zero extension."""
    return 0.05 + 1.45 + parameters.brush_size_m[2] / 2.0


def minimum_head_axis_length() -> float:
    """Distance from the mast pivot to the cleaning-head link at home."""
    return 0.05 + 1.45


def brush_normal_offset(parameters: BrushParameters) -> float:
    """Rigid head-to-front offset perpendicular to the mast axis."""
    return parameters.brush_center_in_head_m[0] + parameters.brush_size_m[0] / 2.0


def brush_front_x_at_pose(
    parameters: BrushParameters, *, elevation_rad: float, extension_m: float
) -> float:
    """Analytic brush-front centre x for the zero-yaw rigid mast pose."""
    pivot_x, _, _ = mast_pivot()
    return (
        pivot_x
        + sin(elevation_rad) * (minimum_brush_axis_length(parameters) + extension_m)
        + cos(elevation_rad) * brush_normal_offset(parameters)
    )
