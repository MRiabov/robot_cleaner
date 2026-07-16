"""Small state and binding types shared by the Genesis environment adapter."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


@dataclass
class GenesisSimulationClock:
    """Simulation time advanced exclusively by Genesis scene steps."""

    time_step_s: float
    step_count: int = 0

    @property
    def now_s(self) -> float:
        return self.step_count * self.time_step_s

    def advanced(self) -> None:
        self.step_count += 1

    def reset(self) -> None:
        self.step_count = 0


@dataclass(frozen=True)
class GenesisStaticUrdfAsset:
    """A fixed static URDF asset owned exclusively by the Genesis boundary."""

    path: Path
    position_m: tuple[float, float, float]
    name: str
    collision: bool = False


class GenesisRobotEntityMode(StrEnum):
    """Physics capability required from the process-scoped robot entity."""

    KINEMATIC_VISUAL = "visual"
    RIGID_ARTICULATED = "rigid"


@dataclass(frozen=True)
class JointBinding:
    """Resolved physical DOFs and their aggregate simulator-neutral limits."""

    dof_indices: tuple[int, ...]
    component_limits: tuple[tuple[float, float], ...]

    @property
    def limits(self) -> tuple[float, float]:
        return (
            sum(lower for lower, _ in self.component_limits),
            sum(upper for _, upper in self.component_limits),
        )
