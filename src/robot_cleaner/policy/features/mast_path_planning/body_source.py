"""The planner's bodies from the measured mast kinematics.

The mast path planner knows mast poses, volumes, and clearance. It does not
know a boom from a telescope. This is the adapter that turns the calibrated mechanism into the
oriented boxes the search measures, and it is the only place the two meet.
"""

from __future__ import annotations

from typing import override

import numpy as np

from robot_cleaner.policy.features.mast_path_planning.search import (
    MastPathBodies,
    MastPathBodySource,
)
from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics
from robot_cleaner.simulation.hardware_definition.mast_bodies import mast_bodies


class MastKinematicsBodySource(MastPathBodySource):
    """Places the measured mast's bodies at a set of mast poses."""

    def __init__(self, kinematics: MastKinematics) -> None:
        self._kinematics = kinematics

    @override
    def bodies(self, poses: np.ndarray) -> MastPathBodies:
        placed = mast_bodies(self._kinematics, poses)
        return MastPathBodies(
            centers_m=placed.centers_m,
            rotations=placed.rotations,
            half_extents_m=placed.half_extents_m,
            tips=placed.tips,
        )
