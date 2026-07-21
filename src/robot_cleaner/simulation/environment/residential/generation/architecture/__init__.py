"""Public residential architecture policy interface.

Implementation is split by shell, opening, roof, and projected-feature responsibility
so each source file remains within the repository's architectural size guardrail.
"""

from robot_cleaner.simulation.environment.residential.generation.architecture.common import (
    HouseLevel,
    HouseShellProfile,
)
from robot_cleaner.simulation.environment.residential.generation.architecture.openings import (
    build_front_openings,
)
from robot_cleaner.simulation.environment.residential.generation.architecture.shell import (
    _validate_window_assembly_clearance,
    build_house_shell,
    build_neighbour_shell,
    house_front_structural_boundary_y_m,
    house_rear_structural_boundary_y_m,
)

__all__ = [
    "HouseShellProfile",
    "HouseLevel",
    "_validate_window_assembly_clearance",
    "build_front_openings",
    "build_house_shell",
    "build_neighbour_shell",
    "house_front_structural_boundary_y_m",
    "house_rear_structural_boundary_y_m",
]
