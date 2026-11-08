"""The planner walks the lattice, bends around a volume, and refuses by name."""

from __future__ import annotations

from typing import override

import numpy as np

from robot_cleaner.policy.features.mast_path_planning.models import (
    MastPathRefusal,
    MastPathRequest,
)
from robot_cleaner.policy.features.mast_path_planning.planner import MastPathPlanner
from robot_cleaner.policy.features.mast_path_planning.search import (
    MastPathBodies,
    MastPathBodySource,
    MastPathLimits,
)
from robot_cleaner.runtime.features.mast_guardrail.models import (
    MastGuardrailKeepOutSource,
    MastGuardrailKeepOutVolume,
    MastGuardrailKeepOutVolumeSet,
    MastGuardrailVolumeClass,
)

_LIMITS = np.array([[-1.0, 1.0], [-1.0, 1.0], [-1.0, 1.0]], dtype=float)
_STEP = np.array([0.1, 0.1, 0.1], dtype=float)


class _PoseBodies(MastPathBodySource):
    """One cube sitting at the pose: a synthetic mechanism description."""

    def __init__(self, half_m: float = 0.05, *, tips: bool = False) -> None:
        self._half = np.full(3, half_m)
        self._tips = tips

    @override
    def bodies(self, poses: np.ndarray) -> MastPathBodies:
        array = np.asarray(poses, dtype=float)
        count = array.shape[0]
        centres = array[:, None, :]
        if self._tips:
            # A tips body at the pose, and a rigid body standing well away, so
            # an exempt volume can be tested against the tips alone.
            centres = np.concatenate(
                [centres + np.array([5.0, 0.0, 0.0]), centres], axis=1
            )
        body_count = centres.shape[1]
        return MastPathBodies(
            centers_m=centres,
            rotations=np.broadcast_to(np.eye(3), (count, body_count, 3, 3)),
            half_extents_m=np.broadcast_to(self._half, (count, body_count, 3)),
            tips=np.array([False, True]) if self._tips else np.full(1, False),
        )


def _volume(
    scene_object_id: str,
    center: tuple[float, float, float],
    half: tuple[float, float, float],
    *,
    tips_exempt: bool = False,
) -> MastGuardrailKeepOutVolume:
    return MastGuardrailKeepOutVolume(
        scene_object_id=scene_object_id,
        volume_class=MastGuardrailVolumeClass.SCENE_OBJECT,
        center_m=np.asarray(center, dtype=float),
        orientation_wxyz=np.array([1.0, 0.0, 0.0, 0.0]),
        half_extents_m=np.asarray(half, dtype=float),
        clearance_m=0.0,
        tips_exempt=tips_exempt,
    )


def _request(
    start: tuple[float, float, float],
    goal: tuple[float, float, float],
    volumes: tuple[MastGuardrailKeepOutVolume, ...],
    *,
    ceiling: float | None = None,
) -> MastPathRequest:
    return MastPathRequest(
        measured_pose=start,
        target_pose=goal,
        keep_out=MastGuardrailKeepOutVolumeSet(
            volumes=volumes,
            source=MastGuardrailKeepOutSource.SCENE,
            observed_at_s=0.0,
            highest_window_top_m=ceiling,
        ),
        axis_limits=_LIMITS,
        now_s=0.0,
    )


def _planner() -> MastPathPlanner:
    return MastPathPlanner(
        _PoseBodies(),
        MastPathLimits(step=_STEP, maximum_expansions=5_000),
        height_ceiling_margin_m=0.30,
    )


def test_a_path_bends_around_a_volume() -> None:
    decision = _planner().plan(
        _request(
            (0.0, 0.0, -0.9),
            (0.0, 0.0, 0.9),
            (_volume("box", (0.0, 0.0, 0.0), (0.3, 0.3, 0.3)),),
        )
    )
    assert decision.path is not None
    assert decision.path.minimum_clearance_m > 0.0
    assert decision.path.joint_cost > 1.8
    assert np.allclose(decision.path.nodes[0].pose, [0.0, 0.0, -0.9])
    assert np.allclose(decision.path.nodes[-1].pose, [0.0, 0.0, 0.9])


def test_a_wall_across_the_work_is_refused_by_name() -> None:
    planner = MastPathPlanner(
        _PoseBodies(),
        MastPathLimits(step=_STEP, maximum_expansions=200),
        height_ceiling_margin_m=0.30,
    )
    decision = planner.plan(
        _request(
            (0.0, 0.0, -0.9),
            (0.0, 0.0, 0.9),
            (_volume("wall", (0.0, 0.0, 0.0), (5.0, 5.0, 0.1)),),
        )
    )
    assert decision.path is None
    assert decision.refusal is MastPathRefusal.NO_PATH
    assert "wall" in decision.blocking_scene_object_ids


def test_a_start_inside_a_clearance_escapes_and_never_returns() -> None:
    decision = _planner().plan(
        _request(
            (0.0, 0.0, 0.0),
            (0.0, 0.0, 0.9),
            (_volume("box", (0.0, 0.0, 0.0), (0.2, 0.2, 0.2)),),
        )
    )
    assert decision.path is not None
    assert decision.path.retreat is True
    clearances = [node.minimum_clearance_m for node in decision.path.nodes]
    assert clearances[-1] > 0.0
    assert all(
        later >= earlier - 1.0e-9 for earlier, later in zip(clearances, clearances[1:])
    )


def test_a_target_above_the_ceiling_is_refused() -> None:
    decision = _planner().plan(
        _request(
            (0.0, 0.0, -0.9),
            (0.0, 0.0, 0.9),
            (),
            ceiling=0.1,
        )
    )
    assert decision.refusal is MastPathRefusal.GOAL_ABOVE_CEILING


def test_the_same_request_returns_the_same_path() -> None:
    request = _request(
        (0.0, 0.0, -0.9),
        (0.0, 0.0, 0.9),
        (_volume("box", (0.0, 0.0, 0.0), (0.3, 0.3, 0.3)),),
    )
    first = _planner().plan(request)
    second = _planner().plan(request)
    assert first.path is not None and second.path is not None
    assert len(first.path.nodes) == len(second.path.nodes)
    for one, other in zip(first.path.nodes, second.path.nodes):
        assert np.array_equal(one.pose, other.pose)


def test_a_tips_exempt_volume_lets_the_brush_face_touch_it() -> None:
    planner = MastPathPlanner(
        _PoseBodies(tips=True),
        MastPathLimits(step=_STEP, maximum_expansions=5_000),
        height_ceiling_margin_m=0.30,
    )
    request = _request(
        (0.0, 0.0, -0.9),
        (0.0, 0.0, 0.9),
        (_volume("pane", (0.0, 0.0, 0.9), (0.3, 0.3, 0.3), tips_exempt=True),),
    )

    assert planner.plan(request).path is not None


def test_a_volume_that_does_not_exempt_the_tips_still_refuses_them() -> None:
    planner = MastPathPlanner(
        _PoseBodies(tips=True),
        MastPathLimits(step=_STEP, maximum_expansions=200),
        height_ceiling_margin_m=0.30,
    )
    request = _request(
        (0.0, 0.0, -0.9),
        (0.0, 0.0, 0.9),
        (_volume("pane", (0.0, 0.0, 0.9), (0.3, 0.3, 0.3)),),
    )

    assert planner.plan(request).refusal is MastPathRefusal.GOAL_INSIDE_VOLUME


def test_an_empty_volume_set_returns_the_path_and_no_nearest_object() -> None:
    decision = _planner().plan(_request((0.0, 0.0, -0.9), (0.0, 0.0, 0.9), ()))

    assert decision.path is not None
    assert np.all(np.isinf([node.minimum_clearance_m for node in decision.path.nodes]))
    assert all(node.nearest_scene_object_id is None for node in decision.path.nodes)


def test_a_node_names_the_volume_it_clears() -> None:
    decision = _planner().plan(
        _request(
            (0.0, 0.0, -0.9),
            (0.0, 0.0, 0.9),
            (_volume("box", (0.0, 0.0, 0.0), (0.3, 0.3, 0.3)),),
        )
    )

    assert decision.path is not None
    assert all(node.nearest_scene_object_id == "box" for node in decision.path.nodes)


def test_a_measured_pose_above_the_ceiling_descends_first_and_never_rises() -> None:
    decision = _planner().plan(
        _request((0.0, 0.0, 0.5), (0.0, 0.0, 0.0), (), ceiling=0.0)
    )

    assert decision.path is not None
    heights = [float(node.pose[2]) for node in decision.path.nodes]
    assert heights[1] < heights[0]
    assert all(
        later <= earlier + 1.0e-9 for earlier, later in zip(heights, heights[1:])
    )
