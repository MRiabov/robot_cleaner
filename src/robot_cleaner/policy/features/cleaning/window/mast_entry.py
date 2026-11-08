"""The mast path entry parameters the cleaning executor uses.

The executor itself holds the stroke and the press; this module holds the
resolution and the declared travel the mast path planner searches, and builds
the planner from the measured kinematics and the map's keep-out set.
"""

from __future__ import annotations

import numpy as np

from robot_cleaner.policy.features.mast_path_planning.body_source import (
    MastKinematicsBodySource,
)
from robot_cleaner.policy.features.mast_path_planning.planner import MastPathPlanner
from robot_cleaner.policy.features.mast_path_planning.search import MastPathLimits
from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAST_ELEVATION_MAX_RAD,
    MAST_ELEVATION_MIN_RAD,
    MAST_EXTENSION_MAX_M,
    MAST_EXTENSION_MIN_M,
    MAST_YAW_MAX_RAD,
    MAST_YAW_MIN_RAD,
)
from robot_cleaner.runtime.features.mast_guardrail.models import (
    P0_MAST_GUARDRAIL_PARAMETERS,
    MastGuardrailKeepOutVolumeSet,
)
from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics

# The mast path planner searches the joints' declared travel, not the stroke
# envelope: the envelope bounds the cleaning pass, and the approach may use a
# mast pose the pass itself does not.
MAST_AXIS_LIMITS = np.array(
    [
        [MAST_YAW_MIN_RAD, MAST_YAW_MAX_RAD],
        [MAST_ELEVATION_MIN_RAD, MAST_ELEVATION_MAX_RAD],
        [MAST_EXTENSION_MIN_M, MAST_EXTENSION_MAX_M],
    ],
    dtype=float,
)
# The first measured seed 801 approach sets this resolution: 201 expanded mast
# poses in 3.2 s at `0.1 rad, 0.05 rad, 0.2 m`. The `0.05, 0.025, 0.1` grid
# keeps 0.03 m of clearance in about 20 s, which is too slow for a stroke entry.
DEFAULT_MAST_PATH_STEP = np.array([0.1, 0.05, 0.2], dtype=float)
# A path pose is a setpoint the adapter ramps at the mast's declared axis rates;
# this bounds one pose's settle before the next is sent.
APPROACH_TICK_LIMIT_S = 3.0


def mast_path_planner_for(
    kinematics: MastKinematics,
    keep_out: MastGuardrailKeepOutVolumeSet | None,
    step: np.ndarray,
) -> MastPathPlanner | None:
    """Return the mast path planner for one run, or `None` without a set."""
    if keep_out is None:
        return None
    return MastPathPlanner(
        MastKinematicsBodySource(kinematics),
        MastPathLimits(step=step),
        height_ceiling_margin_m=P0_MAST_GUARDRAIL_PARAMETERS.height_ceiling_margin_m,
    )
