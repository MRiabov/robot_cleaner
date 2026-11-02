"""Thin M5 adapter over M4's authoritative stability contract."""

from dataclasses import dataclass
from typing import Protocol

from robot_cleaner.policy.features.cleaning.models import MastTargetPose
from robot_cleaner.runtime.features.stability.models import (
    StabilityAssessment,
    StabilityInput,
    StabilityReason,
)


class StabilityAssessmentEvaluator(Protocol):
    """Evaluate the shared stability contract without exposing runtime internals."""

    def evaluate(self, inputs: StabilityInput) -> StabilityAssessment: ...


class StabilityInputSource(Protocol):
    """Supplies current scenario/runtime input for M4's stability evaluator."""

    def stability_input_for(
        self,
        *,
        pane_id: str,
        target_pose: MastTargetPose,
        simulation_time_s: float,
    ) -> StabilityInput:
        """Return the full current M4 input for one bounded cleaning target."""
        ...


class CleaningSafetyGate(Protocol):
    """M5 consumes M4's unmodified stability assessment as its sole gate output."""

    def evaluate(
        self,
        *,
        pane_id: str,
        target_pose: MastTargetPose,
        simulation_time_s: float,
    ) -> StabilityAssessment:
        """Return M4's current safe-to-clean decision and limits."""
        ...


@dataclass(frozen=True)
class M4CleaningSafetyGate:
    """Delegate every M5 cleaning authorization to M4 without new stability logic."""

    evaluator: StabilityAssessmentEvaluator
    stability_input_source: StabilityInputSource

    def evaluate(
        self,
        *,
        pane_id: str,
        target_pose: MastTargetPose,
        simulation_time_s: float,
    ) -> StabilityAssessment:
        return self.evaluator.evaluate(
            self.stability_input_source.stability_input_for(
                pane_id=pane_id,
                target_pose=target_pose,
                simulation_time_s=simulation_time_s,
            )
        )


@dataclass(frozen=True)
class FakeCleaningSafetyGate:
    """Fixed M4-shaped test double; production scenarios use M4CleaningSafetyGate."""

    safe_to_clean: bool = True
    maximum_extension_m: float = 6.0
    maximum_yaw_rad: float = 3.14
    maximum_elevation_rad: float = 1.57
    reasons: tuple[StabilityReason, ...] = ()

    def evaluate(
        self,
        *,
        pane_id: str,
        target_pose: MastTargetPose,
        simulation_time_s: float,
    ) -> StabilityAssessment:
        del pane_id, target_pose, simulation_time_s
        return StabilityAssessment(
            parameter_revision="test-fake",
            stable_now=self.safe_to_clean,
            safe_to_move=self.safe_to_clean,
            safe_to_clean=self.safe_to_clean,
            maximum_extension_m=self.maximum_extension_m,
            maximum_yaw_rad=self.maximum_yaw_rad,
            maximum_elevation_rad=self.maximum_elevation_rad,
            stability_margin_g=1.0 if self.safe_to_clean else -1.0,
            support_edge_accelerations=(),
            limiting_support_edge=None,
            wind_force_x_n=0.0,
            wind_force_y_n=0.0,
            reasons=self.reasons,
        )
