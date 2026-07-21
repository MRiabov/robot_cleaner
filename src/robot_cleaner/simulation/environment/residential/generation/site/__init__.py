"""Public interface for seeded residential scene generation and validation.

Implementation is partitioned by generation, terrain, access, extension, garden,
composition, and validation responsibility to enforce the source-size guardrail.
"""

from robot_cleaner.simulation.environment.residential.generation.site.generation import (
    ASSET_CATALOG_REVISION,
    GENERATOR_REVISION,
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.environment.residential.generation.site.panes import (
    compile_o3_pane_surfaces,
)
from robot_cleaner.simulation.environment.residential.generation.site.profiles import (
    FIXED_PROFILES,
    ExtensionDoorSpec,
    ExtensionWallSpec,
    ExtensionWindowSpec,
    ResidentialProfile,
)
from robot_cleaner.simulation.environment.residential.generation.site.soiling import (
    compile_window_soiling,
)
from robot_cleaner.simulation.environment.residential.generation.site.terrain import (
    sample_frontage_grade_deg,
)
from robot_cleaner.simulation.environment.residential.generation.site.validation import (
    SceneValidator,
    select_cleanable_panes,
)

__all__ = [
    "ASSET_CATALOG_REVISION",
    "FIXED_PROFILES",
    "GENERATOR_REVISION",
    "ExtensionDoorSpec",
    "ExtensionWallSpec",
    "ExtensionWindowSpec",
    "ResidentialProfile",
    "ResidentialSceneGenerator",
    "SceneValidator",
    "sample_frontage_grade_deg",
    "compile_o3_pane_surfaces",
    "compile_window_soiling",
    "select_cleanable_panes",
]
