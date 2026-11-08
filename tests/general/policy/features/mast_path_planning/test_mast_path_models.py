"""A path decision carries one answer, and a path is clear or improving."""

from __future__ import annotations

import numpy as np
import pytest
from pydantic import ValidationError

from robot_cleaner.policy.features.mast_path_planning.models import (
    MastPath,
    MastPathDecision,
    MastPathNode,
    MastPathRefusal,
    MastPathRequest,
)
from robot_cleaner.runtime.features.mast_guardrail.models import (
    MastGuardrailKeepOutSource,
    MastGuardrailKeepOutVolumeSet,
)

_LIMITS = np.array([[-3.0, 3.0], [0.18, 1.047], [0.0, 5.0]], dtype=float)


def _node(clearance: float) -> MastPathNode:
    return MastPathNode(
        pose=np.array([0.0, 0.4, 1.0]),
        minimum_clearance_m=clearance,
        nearest_scene_object_id=None,
    )


def _path(*clearances: float, retreat: bool = False) -> MastPath:
    return MastPath(
        nodes=tuple(_node(clearance) for clearance in clearances),
        joint_cost=0.2,
        minimum_clearance_m=min(clearances),
        retreat=retreat,
        keep_out_source=MastGuardrailKeepOutSource.SCENE,
    )


def test_a_decision_with_both_answers_is_refused() -> None:
    with pytest.raises(ValidationError, match="NEEDS_ONE_ANSWER"):
        MastPathDecision(
            path=_path(0.10, 0.10),
            refusal=MastPathRefusal.NO_PATH,
            requested_at_s=0.0,
        )


def test_a_decision_with_neither_answer_is_refused() -> None:
    with pytest.raises(ValidationError, match="NEEDS_ONE_ANSWER"):
        MastPathDecision(requested_at_s=0.0)


def test_a_retreat_that_reduces_clearance_is_refused() -> None:
    with pytest.raises(ValidationError, match="RETREAT_REDUCES_CLEARANCE"):
        _path(-0.01, 0.02, 0.01, retreat=True)


def test_a_path_inside_a_clearance_without_a_retreat_is_refused() -> None:
    with pytest.raises(ValidationError, match="WITHOUT_A_RETREAT"):
        _path(-0.01, 0.05)


def test_an_unordered_axis_limit_is_refused() -> None:
    with pytest.raises(ValidationError, match="LIMITS_NOT_ORDERED"):
        MastPathRequest(
            measured_pose=np.array([0.0, 0.4, 0.0]),
            target_pose=np.array([0.0, 0.4, 1.0]),
            keep_out=MastGuardrailKeepOutVolumeSet(
                source=MastGuardrailKeepOutSource.SCENE,
                observed_at_s=0.0,
            ),
            axis_limits=np.array([[3.0, -3.0], [0.18, 1.047], [0.0, 5.0]], dtype=float),
            now_s=0.0,
        )


def test_a_clear_path_and_a_retreat_both_build() -> None:
    assert _path(0.10, 0.12).minimum_clearance_m == pytest.approx(0.10)
    assert _path(-0.01, 0.02, 0.05, retreat=True).retreat is True


def test_an_empty_keep_out_set_has_an_unbounded_clearance() -> None:
    node = MastPathNode(
        pose=np.array([0.0, 0.4, 1.0]),
        minimum_clearance_m=float("inf"),
        nearest_scene_object_id=None,
    )
    assert np.isinf(node.minimum_clearance_m)


@pytest.mark.parametrize("clearance", [float("nan"), float("-inf")])
def test_a_non_finite_clearance_other_than_unbounded_is_refused(
    clearance: float,
) -> None:
    with pytest.raises(ValidationError, match="NOT_FINITE"):
        MastPathNode(
            pose=np.array([0.0, 0.4, 1.0]),
            minimum_clearance_m=clearance,
            nearest_scene_object_id=None,
        )


def test_the_request_stores_the_axis_limits_as_an_array() -> None:
    request = MastPathRequest(
        measured_pose=np.zeros(3),
        target_pose=np.array([0.0, 0.4, 1.0]),
        keep_out=MastGuardrailKeepOutVolumeSet(
            source=MastGuardrailKeepOutSource.SCENE,
            observed_at_s=0.0,
        ),
        axis_limits=_LIMITS,
        now_s=0.0,
    )
    assert isinstance(request.axis_limits, np.ndarray)
    assert request.axis_limits.shape == (3, 2)
