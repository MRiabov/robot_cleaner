"""Typed contracts for mast path planning.

A request names the pose the joints report and the pose the plan wants; the
answer is either an ordered path with the clearance each node keeps, or a
refusal naming what stood in the way. The volumes and the clearance each one
carries come from the mast guardrail, so this feature holds no second copy of a
number.

Poses are fixed-shape `numpy` arrays in `(yaw, elevation, extension)` order: the
search integrates and compares them a layer at a time, so a tuple would rebuild
one allocation per step.
"""

from enum import StrEnum
from typing import Annotated

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.runtime.features.mast_guardrail.models import (
    MastGuardrailKeepOutSource,
    MastGuardrailKeepOutVolumeSet,
)
from robot_cleaner.shared.geometry.primitives.arrays import (
    FloatArray3,
    FloatArray3x2,
)

MastPose = FloatArray3
MastAxisLimits = FloatArray3x2
_CONTRACT_CONFIG = ConfigDict(
    extra="forbid", frozen=True, strict=True, arbitrary_types_allowed=True
)


class MastPathRefusal(StrEnum):
    """Why no path exists, named rather than approximated."""

    NO_PATH = "NO_PATH"
    GOAL_UNREACHABLE = "GOAL_UNREACHABLE"
    GOAL_INSIDE_VOLUME = "GOAL_INSIDE_VOLUME"
    OUTSIDE_AXIS_LIMITS = "OUTSIDE_AXIS_LIMITS"
    GOAL_ABOVE_CEILING = "GOAL_ABOVE_CEILING"
    NO_TARGET = "NO_TARGET"


class MastPathNode(BaseModel):
    """One pose on the path, and the smallest clearance any body keeps there."""

    model_config = _CONTRACT_CONFIG

    pose: MastPose
    minimum_clearance_m: float
    nearest_scene_object_id: Annotated[str, Field(min_length=1, max_length=128)] | None

    @model_validator(mode="after")
    def require_finite_values(self) -> "MastPathNode":
        # An empty keep-out set is not free space, but it has no distance: the
        # path is returned with an unbounded clearance and the caller reports
        # `KEEP_OUT_UNKNOWN` (MP-010). A NaN or a negative infinity is a defect.
        if np.isnan(self.minimum_clearance_m) or self.minimum_clearance_m == -np.inf:
            raise ValueError("MAST_PATH_NODE_CLEARANCE_NOT_FINITE")
        return self


class MastPath(BaseModel):
    """The ordered poses the executor installs, from the measured pose onward."""

    model_config = _CONTRACT_CONFIG

    nodes: Annotated[tuple[MastPathNode, ...], Field(min_length=2)]
    joint_cost: Annotated[float, Field(ge=0.0)]
    minimum_clearance_m: float
    retreat: bool
    keep_out_source: MastGuardrailKeepOutSource

    @model_validator(mode="after")
    def require_a_clear_or_improving_path(self) -> "MastPath":
        clearances = [node.minimum_clearance_m for node in self.nodes]
        if self.minimum_clearance_m > min(clearances) + 1.0e-9:
            raise ValueError("MAST_PATH_MINIMUM_CLEARANCE_NOT_THE_SMALLEST")
        if self.retreat:
            if any(
                later < earlier - 1.0e-9
                for earlier, later in zip(clearances, clearances[1:])
            ):
                raise ValueError("MAST_PATH_RETREAT_REDUCES_CLEARANCE")
        elif any(clearance < 0.0 for clearance in clearances):
            raise ValueError("MAST_PATH_ENTERS_A_CLEARANCE_WITHOUT_A_RETREAT")
        return self


class MastPathRequest(BaseModel):
    """One search: where the mast is, where it must go, and what it may not cross."""

    model_config = _CONTRACT_CONFIG

    measured_pose: MastPose
    target_pose: MastPose
    keep_out: MastGuardrailKeepOutVolumeSet
    axis_limits: MastAxisLimits
    target_inside_volume_ids: tuple[str, ...] = ()
    now_s: Annotated[float, Field(ge=0.0)]

    @model_validator(mode="after")
    def require_usable_limits(self) -> "MastPathRequest":
        if np.any(self.axis_limits[:, 0] >= self.axis_limits[:, 1]):
            raise ValueError("MAST_PATH_AXIS_LIMITS_NOT_ORDERED")
        return self


class MastPathDecision(BaseModel):
    """A path or a refusal, never both and never neither."""

    model_config = _CONTRACT_CONFIG

    path: MastPath | None = None
    refusal: MastPathRefusal | None = None
    blocking_scene_object_ids: tuple[str, ...] = ()
    requested_at_s: Annotated[float, Field(ge=0.0)]
    expanded_nodes: Annotated[int, Field(ge=0)] = 0

    @model_validator(mode="after")
    def require_exactly_one_answer(self) -> "MastPathDecision":
        if (self.path is None) == (self.refusal is None):
            raise ValueError("MAST_PATH_DECISION_NEEDS_ONE_ANSWER")
        return self
