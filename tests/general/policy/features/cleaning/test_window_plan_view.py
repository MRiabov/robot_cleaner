"""The plan view draws the run's plan, with the reward window brightest."""

from __future__ import annotations

import numpy as np
from scipy.spatial.transform import Rotation

from robot_cleaner.policy.features.cleaning.window.cleaning import WindowFrame
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStroke,
    CleaningStrokeRegion,
    ExteriorMemberInterval,
    RegionContactDepths,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
from robot_cleaner.policy.features.cleaning.window.presentation import (
    CREDITED_ALPHA,
    PANE_SURFACE_CLEARANCE_M,
    REWARD_WINDOW_ALPHA,
    STROKE_HALF_THICKNESS_M,
    STROKE_PHASE_COLOURS,
    UNCREDITED_ALPHA,
    plan_review_boxes,
)

_FRAME_TOP_PROUD_M = 0.03


def _window() -> WindowGeometry:
    return WindowGeometry(
        window_id="window.test",
        frame_id="elevation.test",
        width_m=1.20,
        height_m=1.40,
        panels=(
            WindowPanelGeometry(
                panel_id="pane.left", lower_x_m=0.0, upper_x_m=0.70, upper_y_m=1.40
            ),
            WindowPanelGeometry(
                panel_id="pane.right",
                lower_x_m=0.78,
                upper_x_m=1.20,
                upper_y_m=1.40,
            ),
        ),
        exterior_members=(
            ExteriorMemberInterval(member_id="mullion", lower_x_m=0.70, upper_x_m=0.78),
        ),
    )


def _frame() -> WindowFrame:
    """A front elevation at world y=0, its outward normal toward -y."""
    return WindowFrame(
        window_id="window.test",
        origin=(0.0, 0.0, 0.0),
        u_axis=(1.0, 0.0, 0.0),
        v_axis=(0.0, 0.0, 1.0),
        normal=(0.0, -1.0, 0.0),
        width_m=1.20,
        height_m=1.40,
        glass_depth_m=0.05,
    )


def _depths() -> RegionContactDepths:
    return RegionContactDepths(
        proud_of_glass_m={CleaningStrokeRegion.FRAME_TOP: _FRAME_TOP_PROUD_M}
    )


def _planner() -> TopFirstWindowPlanner:
    return TopFirstWindowPlanner(
        brush_width_m=0.35,
        brush_height_m=0.12,
        overlap_ratio=0.20,
        minimum_pane_coverage_ratio=0.80,
        pane_coverage_width_fraction=0.90,
    )


def _stroke_direction(stroke: CleaningStroke, frame: WindowFrame) -> np.ndarray:
    start = np.asarray(
        frame.to_world_frame(stroke.start.x_m, stroke.start.y_m, 0.0), dtype=float
    )
    end = np.asarray(
        frame.to_world_frame(stroke.end.x_m, stroke.end.y_m, 0.0), dtype=float
    )
    direction = end - start
    return direction / float(np.linalg.norm(direction))


def test_every_planned_stroke_is_drawn_once() -> None:
    plan = _planner().plan(_window())
    boxes = plan_review_boxes(plan, _frame(), _depths())

    assert [box.box_id for box in boxes] == [
        f"plan.stroke.{stroke.stroke_index}" for stroke in plan.strokes
    ]


def test_the_reward_window_is_bright_and_the_rest_of_the_plan_is_dimmed() -> None:
    plan = _planner().plan(_window())
    boxes = plan_review_boxes(plan, _frame(), _depths())

    assert len(plan.strokes) > 6
    alphas = [box.rgba[3] for box in boxes]
    assert alphas[:5] == [REWARD_WINDOW_ALPHA] * 5
    assert alphas[5:] == [UNCREDITED_ALPHA] * (len(boxes) - 5)


def test_a_credited_stroke_leaves_the_reward_window_and_the_next_one_joins() -> None:
    plan = _planner().plan(_window())
    credited = {0, 1, 2, 3, 4, 5}

    boxes = plan_review_boxes(plan, _frame(), _depths(), credited=credited)

    alphas = [box.rgba[3] for box in boxes]
    assert alphas[:6] == [CREDITED_ALPHA] * 6
    assert alphas[6:11] == [REWARD_WINDOW_ALPHA] * 5


def test_a_credited_stroke_outside_the_window_is_not_bright() -> None:
    plan = _planner().plan(_window())
    boxes = plan_review_boxes(plan, _frame(), _depths(), credited={0, 1, 2, 3, 4, 5})

    assert boxes[10].rgba[3] == REWARD_WINDOW_ALPHA
    boxes = plan_review_boxes(
        plan, _frame(), _depths(), credited={0, 1, 2, 3, 4, 5, 10}
    )
    assert boxes[10].rgba[3] == CREDITED_ALPHA


def test_a_cut_plan_draws_its_own_reward_window() -> None:
    plan = _planner().plan(_window())
    cut = plan.model_copy(update={"strokes": plan.strokes[5:]})

    boxes = plan_review_boxes(cut, _frame(), _depths())

    assert [box.box_id for box in boxes[:5]] == [
        f"plan.stroke.{index}" for index in (5, 6, 7, 8, 9)
    ]
    assert [box.rgba[3] for box in boxes[:5]] == [REWARD_WINDOW_ALPHA] * 5


def test_a_glass_stroke_sits_on_the_glass_face() -> None:
    plan = _planner().plan(_window())
    frame = _frame()
    boxes = plan_review_boxes(plan, frame, _depths())

    for stroke, box in zip(plan.strokes, boxes, strict=True):
        if stroke.contact_region is not CleaningStrokeRegion.GLASS:
            continue
        centre = np.asarray(box.centre_m, dtype=float)
        expected = np.asarray(
            frame.to_world_frame(
                (stroke.start.x_m + stroke.end.x_m) / 2.0,
                (stroke.start.y_m + stroke.end.y_m) / 2.0,
                frame.glass_depth_m
                + PANE_SURFACE_CLEARANCE_M
                + STROKE_HALF_THICKNESS_M,
            ),
            dtype=float,
        )
        assert np.allclose(centre, expected)


def test_a_frame_stroke_sits_on_the_frame_face_in_front_of_the_glass() -> None:
    plan = _planner().plan(_window())
    frame = _frame()
    boxes = plan_review_boxes(plan, frame, _depths())

    top_frame = [
        (stroke, box)
        for stroke, box in zip(plan.strokes, boxes, strict=True)
        if stroke.contact_region is CleaningStrokeRegion.FRAME_TOP
    ]
    assert top_frame
    for stroke, box in top_frame:
        depth = float(
            (np.asarray(box.centre_m) - np.asarray(frame.origin))
            @ np.asarray(frame.normal)
        )
        assert np.isclose(
            depth,
            frame.glass_depth_m
            + _FRAME_TOP_PROUD_M
            + PANE_SURFACE_CLEARANCE_M
            + STROKE_HALF_THICKNESS_M,
        )


def test_the_box_is_as_long_as_its_stroke_and_lies_in_the_pane() -> None:
    plan = _planner().plan(_window())
    frame = _frame()
    boxes = plan_review_boxes(plan, frame, _depths())

    for stroke, box in zip(plan.strokes, boxes, strict=True):
        start = np.asarray(
            frame.to_world_frame(stroke.start.x_m, stroke.start.y_m, 0.0), dtype=float
        )
        end = np.asarray(
            frame.to_world_frame(stroke.end.x_m, stroke.end.y_m, 0.0), dtype=float
        )
        assert np.isclose(box.half_size_m[0] * 2.0, float(np.linalg.norm(end - start)))
        w, x, y, z = box.quaternion_wxyz
        rotation = Rotation.from_quat((x, y, z, w))
        assert np.allclose(
            rotation.apply((0.0, 0.0, 1.0)), np.asarray(frame.normal), atol=1.0e-9
        )
        along = rotation.apply((1.0, 0.0, 0.0))
        assert np.isclose(
            abs(float(along @ _stroke_direction(stroke, frame))), 1.0, atol=1.0e-9
        )


def test_each_stroke_keeps_its_phase_colour() -> None:
    plan = _planner().plan(_window())
    boxes = plan_review_boxes(plan, _frame(), _depths())

    for stroke, box in zip(plan.strokes, boxes, strict=True):
        colour = STROKE_PHASE_COLOURS[stroke.phase].lstrip("#")
        expected = (
            int(colour[0:2], 16) / 255.0,
            int(colour[2:4], 16) / 255.0,
            int(colour[4:6], 16) / 255.0,
        )
        assert np.allclose(box.rgba[:3], expected)
