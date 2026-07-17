"""Fast subprocess tests for the process-scoped Genesis lifecycle owner."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from time import sleep

import pytest

pytestmark = pytest.mark.genesis


def test_lifecycle_session_builds_and_tears_down_exactly_once_with_fakes() -> None:
    source = r"""
from robot_cleaner.simulation.genesis.runtime import lifecycle

class Options:
    def SimOptions(self, **kwargs): return kwargs
    def VisOptions(self, **kwargs): return kwargs
    def RigidOptions(self, **kwargs): return kwargs

class ConstraintSolver:
    CG = "cg"

class Integrator:
    implicitfast = "implicitfast"

class Camera:
    def __init__(self):
        self.render_calls = []
    def set_pose(self, **kwargs): pass
    def render(self, **kwargs):
        self.render_calls.append(kwargs)
        return (None, None, None, None)

class Scene:
    def __init__(self):
        self.build_count = 0
        self.destroy_count = 0
        self.reset_count = 0
        self.camera = Camera()
    def build(self): self.build_count += 1
    def destroy(self): self.destroy_count += 1
    def reset(self): self.reset_count += 1
    def step(self): pass
    def add_camera(self, **kwargs): return self.camera

class Module:
    cpu = object()
    options = Options()
    constraint_solver = ConstraintSolver()
    integrator = Integrator()
    morphs = object()
    def __init__(self):
        self.scene = Scene()
        self.scene_options = None
        self.init_count = 0
        self.seed_count = 0
    def init(self, **kwargs): self.init_count += 1
    def set_random_seed(self, seed): self.seed_count += 1
    def Scene(self, **kwargs):
        self.scene_options = kwargs
        return self.scene
    def destroy(self): pass

module = Module()
lifecycle.import_module = lambda name: module

def prepare():
    scene = lifecycle.create_genesis_scene(lifecycle.get_genesis_module(7))
    scene.add_camera(
        res=(16, 16), pos=(1.0, 0.0, 0.0), lookat=(0.0, 0.0, 0.0),
        up=(0.0, 0.0, 1.0), fov=45.0, GUI=False, far=10.0,
    )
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
session.warm_renderer()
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
assert module.scene.camera.render_calls == [{
    "rgb": True,
    "segmentation": True,
    "colorize_seg": True,
    "normal": True,
    "force_render": True,
}]
assert module.scene_options["rigid_options"]["constraint_solver"] == "cg"
assert module.scene_options["rigid_options"]["use_gjk_collision"] is True
assert module.scene_options["rigid_options"]["enable_collision"] is True
assert module.scene_options["rigid_options"]["enable_self_collision"] is False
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
            "GENESIS_CI_ATLAS_TIMEOUT_SECONDS": "30",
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


def test_ci_atlas_bounds_terrain_grid_without_changing_its_extent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    import numpy as np

    from robot_cleaner.simulation.genesis.runtime import lifecycle

    captured: dict[str, object] = {}

    def terrain(**kwargs: object) -> object:
        captured.update(kwargs)
        return object()

    monkeypatch.setenv("GENESIS_CI_TERRAIN_GRID_SIZE", "16")
    morphs = lifecycle._TranslatedMorphs(
        SimpleNamespace(Terrain=terrain), (4096.0, 0.0, 0.0)
    )
    morphs.Terrain(
        height_field=np.arange(193 * 193, dtype=np.int16).reshape(193, 193),
        horizontal_scale=0.25,
        vertical_scale=0.01,
        pos=(-24.0, -24.0, 0.0),
        collision=False,
    )

    assert np.asarray(captured["height_field"]).shape == (16, 16)
    assert captured["horizontal_scale"] == pytest.approx(3.2)
    assert 15 * float(captured["horizontal_scale"]) == pytest.approx(48.0)


def test_ci_atlas_deadline_has_a_stable_failure_reason(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from robot_cleaner.simulation.genesis.runtime import lifecycle

    monkeypatch.setenv("GENESIS_CI_ATLAS_TIMEOUT_SECONDS", "0.01")

    @lifecycle._enforce_ci_atlas_deadline  # noqa: SLF001
    def delayed_build() -> None:
        sleep(0.05)

    with pytest.raises(RuntimeError, match=r"^GENESIS_CI_ATLAS_TIMEOUT:0.01s$"):
        delayed_build()
