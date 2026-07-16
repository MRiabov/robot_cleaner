"""Fast contract tests for selection-aware robot atlas assembly."""

from dataclasses import dataclass, field
from types import SimpleNamespace

import pytest

from robot_cleaner.simulation.genesis.runtime import robot_atlas
from robot_cleaner.simulation.genesis.runtime.types import GenesisRobotEntityMode


@dataclass
class _FakeScene:
    entities: list[tuple[object, dict[str, object]]] = field(default_factory=list)
    cameras: list[dict[str, object]] = field(default_factory=list)

    def add_entity(self, morph: object, **kwargs: object) -> object:
        self.entities.append((morph, kwargs))
        return object()

    def add_camera(self, **kwargs: object) -> object:
        self.cameras.append(kwargs)
        return object()


class _FakeMorphs:
    @staticmethod
    def Box(**kwargs: object) -> tuple[str, dict[str, object]]:
        return ("Box", kwargs)

    @staticmethod
    def URDF(**kwargs: object) -> tuple[str, dict[str, object]]:
        return ("URDF", kwargs)


@pytest.fixture
def atlas_fakes(monkeypatch: pytest.MonkeyPatch) -> _FakeScene:
    scene = _FakeScene()
    module = SimpleNamespace(
        options=SimpleNamespace(
            SimOptions=lambda **kwargs: kwargs,
            VisOptions=lambda **kwargs: kwargs,
        ),
        morphs=_FakeMorphs(),
        materials=SimpleNamespace(
            Kinematic=lambda: "kinematic",
            Rigid=lambda **kwargs: ("rigid", kwargs),
        ),
        surfaces=SimpleNamespace(Rough=lambda **kwargs: kwargs),
    )
    monkeypatch.setattr(robot_atlas, "get_genesis_module", lambda seed: module)
    monkeypatch.setattr(robot_atlas, "create_genesis_scene", lambda *_a, **_k: scene)
    monkeypatch.setattr(robot_atlas, "build_genesis_scene", lambda selected: None)
    return scene


def test_visual_selection_builds_only_noncolliding_kinematic_robot(
    atlas_fakes: _FakeScene,
) -> None:
    robot_atlas.prepare_robot_atlas(GenesisRobotEntityMode.KINEMATIC_VISUAL)

    assert [kwargs["name"] for _, kwargs in atlas_fakes.entities] == [
        "ground",
        "p0_robot",
    ]
    assert [morph[1]["collision"] for morph, _ in atlas_fakes.entities] == [
        False,
        False,
    ]
    assert all(kwargs["material"] == "kinematic" for _, kwargs in atlas_fakes.entities)
    assert len(atlas_fakes.cameras) == 3


def test_rigid_selection_builds_one_robot_and_visual_only_pane(
    atlas_fakes: _FakeScene,
) -> None:
    robot_atlas.prepare_robot_atlas(GenesisRobotEntityMode.RIGID_ARTICULATED)

    assert [kwargs["name"] for _, kwargs in atlas_fakes.entities] == [
        "ground",
        "single_pane",
        "p0_robot",
    ]
    assert [morph[1]["collision"] for morph, _ in atlas_fakes.entities] == [
        True,
        False,
        True,
    ]
    assert atlas_fakes.entities[1][1]["material"] == "kinematic"
    assert atlas_fakes.entities[0][1]["material"] == (
        "rigid",
        {"sdf_min_res": 32, "sdf_max_res": 32},
    )
    assert atlas_fakes.entities[2][1]["material"] == (
        "rigid",
        {"sdf_min_res": 32, "sdf_max_res": 32},
    )
    robot_morph = atlas_fakes.entities[2][0][1]
    assert robot_morph["merge_fixed_links"] is True
    assert set(robot_morph["links_to_keep"]) == {
        "cleaning_head",
        "front_chassis_camera",
        "rear_chassis_camera",
        "elevated_camera",
        "cleaning_head_camera",
        "stabilizer_left_foot",
        "stabilizer_right_foot",
    }
    assert len(atlas_fakes.cameras) == 3
