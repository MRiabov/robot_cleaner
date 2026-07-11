"""Consumer-only seam for M4's authoritative safe-to-clean decision."""

from dataclasses import dataclass
from typing import Protocol

from robot_cleaner.domain.cleaning import MastTargetPose


@dataclass(frozen=True)
class CleaningSafetyDecision:
    """The M5 subset of M4's future versioned safety-gate output."""

    safe_to_clean: bool
    observed_at_s: float
    maximum_extension_m: float
    maximum_yaw_rad: float
    maximum_elevation_rad: float
    reason_codes: tuple[str, ...] = ()


class CleaningSafetyGate(Protocol):
    """M5 consumes this authoritative decision; it never calculates stability."""

    def evaluate(
        self,
        *,
        pane_id: str,
        target_pose: MastTargetPose,
        simulation_time_s: float,
    ) -> CleaningSafetyDecision:
        """Return M4's current authorization and bounded mast envelope."""
        ...


@dataclass(frozen=True)
class FakeCleaningSafetyGate:
    """Deterministic test double with fixed envelopes, not a stability algorithm."""

    safe_to_clean: bool = True
    maximum_extension_m: float = 6.0
    maximum_yaw_rad: float = 3.14
    maximum_elevation_rad: float = 1.57
    observed_at_offset_s: float = 0.0
    reason_codes: tuple[str, ...] = ()

    def evaluate(
        self,
        *,
        pane_id: str,
        target_pose: MastTargetPose,
        simulation_time_s: float,
    ) -> CleaningSafetyDecision:
        del pane_id, target_pose
        return CleaningSafetyDecision(
            safe_to_clean=self.safe_to_clean,
            observed_at_s=simulation_time_s + self.observed_at_offset_s,
            maximum_extension_m=self.maximum_extension_m,
            maximum_yaw_rad=self.maximum_yaw_rad,
            maximum_elevation_rad=self.maximum_elevation_rad,
            reason_codes=self.reason_codes,
        )
