"""Public interface for seeded residential scene generation and validation.

Implementation is partitioned by generation, terrain, access, extension, garden,
composition, and validation responsibility to enforce the source-size guardrail.
"""

from robot_cleaner.policy.procedural_environment.generation import (
    ASSET_CATALOG_REVISION,
    GENERATOR_REVISION,
    ResidentialSceneGenerator,
)
from robot_cleaner.policy.procedural_environment.profiles import (
    FIXED_PROFILES,
    ExtensionWallSpec,
    ExtensionWindowSpec,
    ResidentialProfile,
)
from robot_cleaner.policy.procedural_environment.terrain import (
    sample_frontage_grade_deg,
)
from robot_cleaner.policy.procedural_environment.validation import (
    SceneValidator,
    select_cleanable_panes,
)

__all__ = [
    "ASSET_CATALOG_REVISION",
    "FIXED_PROFILES",
    "GENERATOR_REVISION",
    "ExtensionWallSpec",
    "ExtensionWindowSpec",
    "ResidentialProfile",
    "ResidentialSceneGenerator",
    "SceneValidator",
    "sample_frontage_grade_deg",
    "select_cleanable_panes",
]
