"""The window plan drawn in a 3D review scene, as non-colliding review boxes.

Each stroke is one thin box on its region's face, coloured by its phase. The
next five uncredited strokes — the reward window — are drawn opaque, the rest of
the uncredited plan is dimmed, and a credited stroke dims further, so a stroke
leaving the reward window is visible without reading the result
([manual verification](../../../../../../docs/policy/features/cleaning/manual-verification.md)).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping

import numpy as np
from scipy.spatial.transform import Rotation

from robot_cleaner.policy.features.cleaning.window.cleaning import WindowFrame
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStroke,
    CleaningStrokePhase,
    RegionContactDepths,
    WindowCleaningPathPlan,
)
from robot_cleaner.policy.features.cleaning.window.records import (
    REWARD_WINDOW_SIZE,
    next_uncredited_strokes,
)
from robot_cleaner.simulation.models import ReviewBox

# One colour per phase, shared with the 2D plot and the animation, so a reader
# follows one phase from one view to the other.
STROKE_PHASE_COLOURS: Mapping[CleaningStrokePhase, str] = {
    CleaningStrokePhase.TOP_FRAME_PASS: "#1f77b4",
    CleaningStrokePhase.FRAME_PASS: "#8c564b",
    CleaningStrokePhase.UPPER_BOX: "#2ca02c",
    CleaningStrokePhase.MIDDLE_BOX: "#ff9f1c",
    CleaningStrokePhase.LOWER_BOX: "#9467bd",
    CleaningStrokePhase.TOP_CORNER_SCRUB: "#d62728",
}

REWARD_WINDOW_ALPHA = 1.0
UNCREDITED_ALPHA = 0.45
CREDITED_ALPHA = 0.20
# The drawn line's half extents: a readable line, not a brush swath. The plan's
# swath is the engaged width at the held compression, which is the credit rule's
# number and is read from the stroke result, never from this drawing.
STROKE_HALF_WIDTH_M = 0.012
STROKE_HALF_THICKNESS_M = 0.002
# How far the line floats in front of the region's face. A stroke is drawn over
# the glass and over the soiled film the scene draws on it, so a reader sees the
# plan at review distance instead of a line lost in the pane's own geometry.
PANE_SURFACE_CLEARANCE_M = 0.020


def plan_review_boxes(
    plan: WindowCleaningPathPlan,
    frame: WindowFrame,
    region_depths: RegionContactDepths,
    *,
    credited: Collection[int] = (),
    window_size: int = REWARD_WINDOW_SIZE,
) -> tuple[ReviewBox, ...]:
    """Return one box per planned stroke, brightest for the reward window."""
    bright = set(
        next_uncredited_strokes(
            (stroke.stroke_index for stroke in plan.strokes), credited, window_size
        )
    )
    boxes: list[ReviewBox] = []
    for stroke in plan.strokes:
        if stroke.stroke_index in bright:
            alpha = REWARD_WINDOW_ALPHA
        elif stroke.stroke_index in credited:
            alpha = CREDITED_ALPHA
        else:
            alpha = UNCREDITED_ALPHA
        box = _stroke_box(stroke, frame, region_depths, alpha)
        if box is not None:
            boxes.append(box)
    return tuple(boxes)


def _stroke_box(
    stroke: CleaningStroke,
    frame: WindowFrame,
    region_depths: RegionContactDepths,
    alpha: float,
) -> ReviewBox | None:
    proud_of_glass_m = stroke.proud_of_glass_m or region_depths.pane_surface_offset_m(
        stroke.contact_region
    )
    pane_surface_depth_m = frame.glass_depth_m + proud_of_glass_m
    start = np.asarray(
        frame.to_world_frame(stroke.start.x_m, stroke.start.y_m, pane_surface_depth_m),
        dtype=float,
    )
    end = np.asarray(
        frame.to_world_frame(stroke.end.x_m, stroke.end.y_m, pane_surface_depth_m),
        dtype=float,
    )
    along = end - start
    length_m = float(np.linalg.norm(along))
    if length_m <= 1.0e-9:
        return None
    normal = np.asarray(frame.normal, dtype=float)
    along = along / length_m
    # The frame's u and v axes are not guaranteed square to the pane normal on a
    # canted opening, and `Rotation` refuses a matrix that is not orthonormal, so
    # the stroke direction is squared to the normal before the box is built.
    along = along - float(along @ normal) * normal
    along = along / float(np.linalg.norm(along))
    across = np.cross(normal, along)
    rotation = np.column_stack((along, across, normal))
    quaternion = Rotation.from_matrix(rotation).as_quat()
    centre = np.asarray(
        frame.to_world_frame(
            (stroke.start.x_m + stroke.end.x_m) / 2.0,
            (stroke.start.y_m + stroke.end.y_m) / 2.0,
            pane_surface_depth_m + PANE_SURFACE_CLEARANCE_M + STROKE_HALF_THICKNESS_M,
        ),
        dtype=float,
    )
    return ReviewBox(
        box_id=f"plan.stroke.{stroke.stroke_index}",
        centre_m=(float(centre[0]), float(centre[1]), float(centre[2])),
        quaternion_wxyz=(
            float(quaternion[3]),
            float(quaternion[0]),
            float(quaternion[1]),
            float(quaternion[2]),
        ),
        half_size_m=(length_m / 2.0, STROKE_HALF_WIDTH_M, STROKE_HALF_THICKNESS_M),
        rgba=_rgba(STROKE_PHASE_COLOURS[stroke.phase], alpha),
    )


def _rgba(colour: str, alpha: float) -> tuple[float, float, float, float]:
    value = colour.lstrip("#")
    return (
        int(value[0:2], 16) / 255.0,
        int(value[2:4], 16) / 255.0,
        int(value[4:6], 16) / 255.0,
        alpha,
    )
