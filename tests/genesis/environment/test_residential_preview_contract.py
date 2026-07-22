"""M9 admitted-bundle visual preview without constructing Genesis."""

from __future__ import annotations

from json import loads
from pathlib import Path
from typing import Any, Callable, cast

import numpy as np
import pytest

from robot_cleaner.simulation.environment.residential.source import (
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.genesis.environment import residential_preview
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.openusd.residential_source import (
    write_development_residential_source,
)
from robot_cleaner.simulation.openusd.stage import UsdStageSidecar


class KinematicEntity:
    pass


class RigidEntity:
    pass


class FakeCamera:
    def __init__(self, resolution: tuple[int, int]) -> None:
        self.resolution = resolution

    def render(self, **kwargs: object) -> tuple[object, object, object, object]:
        assert kwargs == {"rgb": True, "force_render": True}
        width, height = self.resolution
        rgb = np.full((height, width, 3), 127, dtype=np.uint8)
        return rgb, None, None, None


class FakeScene:
    def __init__(self) -> None:
        self.destroyed = False
        self.stepped = False
        self.robot_arguments: dict[str, object] = {}
        self.camera_arguments: list[dict[str, object]] = []

    def add_entity(self, morph: object, **kwargs: object) -> KinematicEntity:
        self.robot_arguments = {"morph": morph, **kwargs}
        return KinematicEntity()

    def add_camera(self, **kwargs: object) -> FakeCamera:
        self.camera_arguments.append(dict(kwargs))
        return FakeCamera(cast(tuple[int, int], kwargs["res"]))

    def step(self) -> None:
        self.stepped = True

    def destroy(self) -> None:
        self.destroyed = True


class FakeMorphs:
    def URDF(self, **kwargs: object) -> object:
        return kwargs


class FakeMaterials:
    def Kinematic(self) -> object:
        return object()


class FakeGenesis:
    morphs = FakeMorphs()
    materials = FakeMaterials()


def _source(tmp_path: Path) -> Path:
    scene = materialize_o1_runtime_specification(2, "dublin-raised-basement-terrace")
    return write_development_residential_source(
        scene,
        tmp_path / "source",
        renderer_revision="m8-o6-runtime-review-v2",
        terrain_revision="m8-o1-genesis-terrain-v10",
        backend_revision="genesis-1.2.2-cpu",
        sensor_rig_revision="m9-sensor-rig-development-v1",
    )


def _builder(
    scene: FakeScene,
    entity_type: type[object] = KinematicEntity,
) -> tuple[dict[str, object], Callable[..., tuple[FakeScene, dict[str, str]]]]:
    captured: dict[str, object] = {}

    def build(
        stage_path: Path,
        sidecar: UsdStageSidecar,
        **kwargs: object,
    ) -> tuple[FakeScene, dict[str, str]]:
        captured.update(stage_path=stage_path, sidecar=sidecar, kwargs=kwargs)
        runtime_entities = cast(dict[str, object], kwargs["runtime_entities"])
        terrain_id = cast(str, kwargs["native_terrain_semantic_id"])
        terrain = entity_type()
        runtime_entities[terrain_id] = terrain
        mapping: dict[str, str] = {}
        for entry in sidecar.entries:
            runtime_entities[entry.semantic_id] = (
                terrain if entry.semantic_id == terrain_id else entity_type()
            )
            mapping[entry.semantic_id] = entry.geometry_prim_path
        return scene, mapping

    return captured, build


def test_preview_consumes_exact_stage_and_writes_labeled_visual_only_bundle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registration_path = _source(tmp_path)
    source = load_residential_registration_manifest(registration_path)
    scene = FakeScene()
    captured, builder = _builder(scene)
    robot_path = tmp_path / "robot.urdf"
    robot_path.write_text("<robot name='fixture'/>", encoding="utf-8")
    monkeypatch.setattr(residential_preview, "build_usd_fixture_scene", builder)
    monkeypatch.setattr(
        residential_preview, "get_genesis_module", lambda seed: FakeGenesis()
    )
    monkeypatch.setattr(
        residential_preview, "robot_description_path", lambda: robot_path
    )
    monkeypatch.setattr(residential_preview, "build_genesis_scene", lambda value: None)
    monkeypatch.setattr(
        residential_preview, "release_genesis_review_runtime", lambda: None
    )

    manifest_path = residential_preview.render_registered_residential_preview(
        registration_path,
        tmp_path / "preview",
        resolution=(320, 240),
    )

    manifest = loads(manifest_path.read_text(encoding="utf-8"))
    artifacts = source.registration.artifacts
    assert captured["stage_path"] == Path(artifacts.openusd_stage.location)
    kwargs = cast(dict[str, Any], captured["kwargs"])
    assert kwargs["build"] is False
    assert kwargs["visual_only"] is True
    assert kwargs["terrain_horizontal_scale_m"] == 0.25
    assert kwargs["terrain_vertical_scale_m"] == 0.005
    assert manifest["preview_revision"] == "m9-residential-admitted-preview-v6"
    assert manifest["camera_revision"] == "m9-residential-canonical-cameras-v4"
    assert "terrain.entrance-path" in kwargs["terrain_bound_semantic_ids"]
    assert isinstance(kwargs["terrain_diffuse_texture"], np.ndarray)
    assert manifest["preview_mode"] == "FAST_VISUAL_ONLY"
    assert (
        manifest["stage_inventory_digest"] == artifacts.canonical_stage_inventory_digest
    )
    assert manifest["materialization"]["rigid_entity_count"] == 0
    assert manifest["review_status"] == "PENDING_VISUAL_INSPECTION"
    assert set(manifest["artifact_digests"]) == {
        *(
            f"{view_id}.png"
            for view_id in residential_preview.M9_RESIDENTIAL_PREVIEW_VIEWS
        ),
        "contact-sheet.png",
    }
    assert len(scene.camera_arguments) == len(
        residential_preview.M9_RESIDENTIAL_PREVIEW_VIEWS
    )
    resolved_spawn_camera = scene.camera_arguments[3]
    assert (
        cast(tuple[float, float, float], resolved_spawn_camera["pos"])[1]
        < cast(tuple[float, float, float], resolved_spawn_camera["lookat"])[1]
    )
    assert scene.robot_arguments["name"] == "p0_robot"
    assert scene.stepped
    assert scene.destroyed


def test_preview_destroys_scene_when_any_source_entity_is_not_kinematic(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registration_path = _source(tmp_path)
    scene = FakeScene()
    _, builder = _builder(scene, RigidEntity)
    robot_path = tmp_path / "robot.urdf"
    robot_path.write_text("<robot name='fixture'/>", encoding="utf-8")
    monkeypatch.setattr(residential_preview, "build_usd_fixture_scene", builder)
    monkeypatch.setattr(
        residential_preview, "get_genesis_module", lambda seed: FakeGenesis()
    )
    monkeypatch.setattr(
        residential_preview, "robot_description_path", lambda: robot_path
    )
    monkeypatch.setattr(residential_preview, "build_genesis_scene", lambda value: None)
    monkeypatch.setattr(
        residential_preview, "release_genesis_review_runtime", lambda: None
    )

    with pytest.raises(RuntimeError, match="NON_KINEMATIC_ENTITY"):
        residential_preview.render_registered_residential_preview(
            registration_path,
            tmp_path / "preview",
            resolution=(320, 240),
        )

    assert scene.destroyed
    assert not (tmp_path / "preview" / "preview-manifest.json").exists()
