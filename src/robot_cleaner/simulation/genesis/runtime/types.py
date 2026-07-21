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


@dataclass(frozen=True)
class GenesisStaticBoxAsset:
    """One exact neutral box materialized before the Genesis scene is built."""

    center_m: tuple[float, float, float]
    size_m: tuple[float, float, float]
    euler_deg: tuple[float, float, float]
    name: str
    colour: tuple[float, float, float]
    collision: bool = False
    opacity: float | None = None
    runtime_mutable: bool = False

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("GENESIS_STATIC_BOX_NAME_REQUIRED")
        if any(dimension <= 0.0 for dimension in self.size_m):
            raise ValueError("GENESIS_STATIC_BOX_SIZE_INVALID")
        if self.runtime_mutable and self.collision:
            raise ValueError("GENESIS_MUTABLE_STATIC_BOX_MUST_BE_VISUAL_ONLY")


@dataclass(frozen=True)
class GenesisCameraSpec:
    """Deterministic camera configuration for runtime-backed review evidence."""

    resolution: tuple[int, int]
    position_m: tuple[float, float, float]
    lookat_m: tuple[float, float, float]
    up: tuple[float, float, float] = (0.0, 0.0, 1.0)
    field_of_view_deg: float = 42.0

    def __post_init__(self) -> None:
        if any(dimension < 64 for dimension in self.resolution):
            raise ValueError("GENESIS_CAMERA_RESOLUTION_TOO_SMALL")
        if not 1.0 <= self.field_of_view_deg <= 179.0:
            raise ValueError("GENESIS_CAMERA_FIELD_OF_VIEW_INVALID")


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
