"""Fast subprocess tests for the process-scoped Genesis lifecycle owner."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.genesis


def test_lifecycle_session_builds_and_tears_down_exactly_once_with_fakes() -> None:
    source = r"""
from robot_cleaner.simulation.genesis.runtime import lifecycle

class Options:
    def SimOptions(self, **kwargs): return kwargs
    def VisOptions(self, **kwargs): return kwargs

class Scene:
    def __init__(self):
        self.build_count = 0
        self.destroy_count = 0
        self.reset_count = 0
    def build(self): self.build_count += 1
    def destroy(self): self.destroy_count += 1
    def reset(self): self.reset_count += 1
    def step(self): pass

class Module:
    cpu = object()
    options = Options()
    morphs = object()
    def __init__(self):
        self.scene = Scene()
        self.init_count = 0
        self.seed_count = 0
    def init(self, **kwargs): self.init_count += 1
    def set_random_seed(self, seed): self.seed_count += 1
    def Scene(self, **kwargs): return self.scene
    def destroy(self): pass

module = Module()
lifecycle.import_module = lambda name: module

def prepare():
    scene = lifecycle.create_genesis_scene(lifecycle.get_genesis_module(7))
    lifecycle.build_genesis_scene(scene)

session = lifecycle.GenesisSceneSession()
blueprint = lifecycle.GenesisSceneBlueprint("fake-slot", prepare, 7)
session.register(blueprint)
session.freeze_registration()
try:
    session.register(blueprint)
except RuntimeError as error:
    assert str(error) == "GENESIS_ATLAS_REGISTRATION_FROZEN"
else:
    raise AssertionError("registration did not freeze")
session.build_once()
try:
    session.build_once()
except RuntimeError as error:
    assert str(error) == "GENESIS_ATLAS_BUILD_ALREADY_COMPLETED"
else:
    raise AssertionError("second build was accepted")
with session.lease(("fake-slot",), seed=9):
    pass
try:
    with session.lease(("missing",), seed=9):
        pass
except RuntimeError as error:
    assert str(error) == "GENESIS_ATLAS_UNKNOWN_SLOT:missing"
else:
    raise AssertionError("unknown slot was accepted")
session.close()
session.close()
metrics = lifecycle.genesis_lifecycle_metrics()
assert module.init_count == 1
assert module.scene.build_count == 1
assert module.scene.destroy_count == 1
assert metrics.initialization_count == 1
assert metrics.scene_creation_count == 1
assert metrics.scene_build_count == 1
assert metrics.scene_teardown_count == 1
print("fake lifecycle passed")
"""
    result = subprocess.run(
        [sys.executable, "-c", source],
        check=False,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(
                (
                    str(Path(__file__).parents[2] / "src"),
                    os.environ.get("PYTHONPATH", ""),
                )
            ),
        },
    )

    assert result.returncode == 0, result.stderr
    assert "fake lifecycle passed" in result.stdout
