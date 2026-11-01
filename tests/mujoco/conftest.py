"""The MuJoCo physics tier.

This tier owns every test that imports `mujoco`. It is not part of the
always-on general gate, and it does not render: OpenGL rendering is an owner-run
review surface.
"""

from __future__ import annotations

import pytest

from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


@pytest.fixture(scope="session")
def scene_801() -> ResidentialSceneSpec:
    return ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
