"""Contracts for the runtime-faithful integrated M8 manual-control scene."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from robot_cleaner.scene.model.residential.environment import InteractionRole
from robot_cleaner.simulation.genesis.environment import final_runtime
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from scripts.robot.benchmark_final_scene import _scheduled_camera_render
from scripts.robot.control_final_scene import (
    _optional_grade,
    _require_stationary_reset,
    _settle_stationary_reset,
)


class FakeScene:
    def __init__(self) -> None:
        self.destroyed = False
        self.entities: list[object] = []
        self.viewer = SimpleNamespace(
            _pyrender_viewer=SimpleNamespace(set_visible=lambda visible: None)
        )
        self.cameras: list[dict[str, object]] = []

    def add_camera(self, **kwargs: object) -> object:
        self.cameras.append(kwargs)
        return self.cameras[-1]

    def destroy(self) -> None:
        self.destroyed = True


class FakeEntity:
    def __init__(self, kind: str) -> None:
        self.genesis_entity_kind = kind


def _entry(semantic_id: str, role: InteractionRole) -> object:
    return SimpleNamespace(semantic_id=semantic_id, interaction_role=role)


def test_final_scene_runtime_builds_viewer_before_one_scene_build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    specification = materialize_o1_runtime_specification(
        811, "dublin-street-close", frontage_grade_deg=3.0
    )
    terrain_alias = "site.road"
    static_id = "house.main"
    visual_id = "visual.hedge.foliage-core"
    occluded_visual_id = "visual.hedge.foliage.1"
    entries = (
        _entry(terrain_alias, InteractionRole.STATIC_COLLIDABLE),
        _entry(static_id, InteractionRole.STATIC_COLLIDABLE),
        _entry(visual_id, InteractionRole.KINEMATIC_VISUAL),
        _entry(occluded_visual_id, InteractionRole.KINEMATIC_VISUAL),
    )
    sidecar = SimpleNamespace(entries=entries)
    scene = FakeScene()
    captured: dict[str, Any] = {}
    terrain = FakeEntity("RigidEntity")
    robot = FakeEntity("RigidEntity")
    build_calls: list[object] = []
    visibility_calls: list[bool] = []
    reset_states: list[object] = []
    sentinel_environment = cast(Any, object())

    def builder(*args: object, **kwargs: object) -> tuple[FakeScene, dict[str, str]]:
        captured.update(args=args, kwargs=kwargs)
        entities = cast(dict[str, object], kwargs["runtime_entities"])
        entities[specification.terrain.semantic_id] = terrain
        entities[terrain_alias] = terrain
        entities[static_id] = FakeEntity("RigidEntity")
        entities[visual_id] = FakeEntity("KinematicEntity")
        excluded = cast(frozenset[str], kwargs["excluded_visual_semantic_ids"])
        assert excluded == {occluded_visual_id}
        scene.entities = [terrain, entities[static_id], entities[visual_id], robot]
        return scene, {
            entry.semantic_id: entry.semantic_id
            for entry in entries
            if entry.semantic_id not in excluded
        }

    monkeypatch.setattr(
        final_runtime,
        "materialize_o1_runtime_specification",
        lambda *args: specification,
    )
    monkeypatch.setattr(
        final_runtime, "load_o7_vegetation_catalog", lambda root: object()
    )
    monkeypatch.setattr(final_runtime, "load_o8_asset_catalog", lambda *a, **k: {})
    monkeypatch.setattr(final_runtime, "load_o7_runtime_meshes", lambda root: {})
    monkeypatch.setattr(final_runtime, "load_o8_runtime_meshes", lambda *a, **k: {})
    monkeypatch.setattr(final_runtime, "load_o7_runtime_textures", lambda root: {})
    monkeypatch.setattr(
        final_runtime, "export_o9_neighbourhood_stage", lambda *a, **k: sidecar
    )
    monkeypatch.setattr(
        final_runtime, "genesis_review_surface_resolver", lambda *a: object()
    )
    monkeypatch.setattr(final_runtime, "genesis_review_uv_resolver", lambda *a: None)
    monkeypatch.setattr(
        final_runtime, "genesis_review_visual_batch_key_resolver", lambda *a: None
    )
    monkeypatch.setattr(final_runtime, "genesis_terrain_surface", lambda *a: object())
    monkeypatch.setattr(final_runtime, "build_usd_fixture_scene", builder)
    monkeypatch.setattr(
        final_runtime, "add_residential_runtime_robot", lambda *a: robot
    )
    monkeypatch.setattr(
        final_runtime, "build_genesis_scene", lambda value: build_calls.append(value)
    )
    scene.viewer._pyrender_viewer.set_visible = visibility_calls.append
    monkeypatch.setattr(
        final_runtime,
        "register_initial_robot_state",
        lambda *args: reset_states.append(args[-1]),
    )

    def environment_factory(**kwargs: object) -> object:
        captured["environment"] = kwargs
        return sentinel_environment

    monkeypatch.setattr(final_runtime, "GenesisEnvironment", environment_factory)

    result = final_runtime.load_m8_final_runtime_scene(
        811,
        "dublin-street-close",
        3.0,
        tmp_path / "stage",
        texture_catalog=cast(Any, object()),
        o7_asset_root=tmp_path / "o7",
        o8_asset_root=tmp_path / "o8",
        show_viewer=True,
        defer_viewer_presentation=True,
        add_benchmark_camera=True,
    )

    builder_options = cast(dict[str, Any], captured["kwargs"])
    assert builder_options["accepted_runtime_rigid_options"] is True
    assert builder_options["aggregate_static_collidables"] is True
    assert builder_options["static_collidable_visuals"] is True
    assert builder_options["excluded_visual_semantic_ids"] == {occluded_visual_id}
    assert builder_options["visual_batch_key_resolver"] is None
    assert builder_options["show_viewer"] is True
    assert builder_options["manual_viewer_controls"] is True
    assert builder_options["realtime_manual_viewer"] is True
    assert builder_options["review_shadows"] is False
    assert builder_options["terrain_sdf_resolution"] == 16
    assert builder_options["rigid_sdf_resolution"] == 16
    assert build_calls == [scene]
    assert visibility_calls == [False]
    assert reset_states == [result.spawn_candidate.initial_state]
    assert result.environment is sentinel_environment
    assert result.rigid_semantic_count == 2
    assert result.kinematic_semantic_count == 1
    assert result.rigid_entity_count == 3
    assert result.kinematic_entity_count == 1
    assert result.omitted_visual_semantic_count == 1
    assert result.benchmark_camera is scene.cameras[0]
    assert scene.cameras[0]["GUI"] is False
    environment_options = cast(dict[str, Any], captured["environment"])
    assert environment_options["show_viewer"] is True
    assert environment_options["manual_viewer_controls"] is True
    assert (
        environment_options["execution_profile"] is GenesisExecutionProfile.DEVELOPMENT
    )
    assembly = environment_options["prebuilt_assembly"]
    assert assembly.scene is scene
    assert assembly.ground is terrain
    assert assembly.robot is robot
    assert assembly.show_viewer is True
    assert assembly.viewer_presentation_deferred is True


def test_final_scene_runtime_rejects_deferred_headless_viewer(tmp_path: Path) -> None:
    with pytest.raises(
        ValueError, match="M8_FINAL_RUNTIME_DEFERRED_VIEWER_REQUIRES_VIEWER"
    ):
        final_runtime.load_m8_final_runtime_scene(
            811,
            "dublin-street-close",
            3.0,
            tmp_path / "stage",
            texture_catalog=cast(Any, object()),
            o7_asset_root=tmp_path / "o7",
            o8_asset_root=tmp_path / "o8",
            show_viewer=False,
            defer_viewer_presentation=True,
        )


def test_occluded_foliage_is_development_only() -> None:
    buried_id = "visual.hedge.foliage.1"
    sidecar = SimpleNamespace(
        entries=(_entry(buried_id, InteractionRole.KINEMATIC_VISUAL),)
    )

    assert final_runtime._excluded_development_visual_ids(  # noqa: SLF001
        sidecar,
        GenesisExecutionProfile.DEVELOPMENT,
        None,
    ) == {buried_id}
    assert not final_runtime._excluded_development_visual_ids(  # noqa: SLF001
        sidecar,
        GenesisExecutionProfile.PRODUCTION,
        None,
    )
    assert not final_runtime._excluded_development_visual_ids(  # noqa: SLF001
        sidecar,
        GenesisExecutionProfile.DEVELOPMENT,
        True,
    )


def test_offscreen_camera_schedule_is_exactly_thirty_of_one_hundred() -> None:
    selected = tuple(tick for tick in range(100) if _scheduled_camera_render(tick))

    assert len(selected) == 30
    assert selected == tuple(sorted(set(selected)))


def test_final_scene_runtime_destroys_role_mismatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    specification = materialize_o1_runtime_specification(
        811, "dublin-street-close", frontage_grade_deg=3.0
    )
    visual_id = "vegetation.runtime"
    sidecar = SimpleNamespace(
        entries=(_entry(visual_id, InteractionRole.KINEMATIC_VISUAL),)
    )
    scene = FakeScene()
    releases: list[None] = []

    def builder(*args: object, **kwargs: object) -> tuple[FakeScene, dict[str, str]]:
        del args
        entities = cast(dict[str, object], kwargs["runtime_entities"])
        entities[specification.terrain.semantic_id] = FakeEntity("RigidEntity")
        entities[visual_id] = FakeEntity("RigidEntity")
        return scene, {visual_id: visual_id}

    monkeypatch.setattr(
        final_runtime,
        "materialize_o1_runtime_specification",
        lambda *args: specification,
    )
    monkeypatch.setattr(final_runtime, "load_o7_vegetation_catalog", lambda root: None)
    monkeypatch.setattr(final_runtime, "load_o8_asset_catalog", lambda *a, **k: {})
    monkeypatch.setattr(final_runtime, "load_o7_runtime_meshes", lambda root: {})
    monkeypatch.setattr(final_runtime, "load_o8_runtime_meshes", lambda *a, **k: {})
    monkeypatch.setattr(final_runtime, "load_o7_runtime_textures", lambda root: {})
    monkeypatch.setattr(
        final_runtime, "export_o9_neighbourhood_stage", lambda *a, **k: sidecar
    )
    monkeypatch.setattr(
        final_runtime, "genesis_review_surface_resolver", lambda *a: object()
    )
    monkeypatch.setattr(final_runtime, "genesis_review_uv_resolver", lambda *a: None)
    monkeypatch.setattr(
        final_runtime, "genesis_review_visual_batch_key_resolver", lambda *a: None
    )
    monkeypatch.setattr(final_runtime, "genesis_terrain_surface", lambda *a: object())
    monkeypatch.setattr(final_runtime, "build_usd_fixture_scene", builder)
    monkeypatch.setattr(
        final_runtime,
        "add_residential_runtime_robot",
        lambda *a: FakeEntity("RigidEntity"),
    )
    monkeypatch.setattr(final_runtime, "build_genesis_scene", lambda value: None)
    monkeypatch.setattr(
        final_runtime,
        "release_genesis_review_runtime",
        lambda: releases.append(None),
    )

    with pytest.raises(RuntimeError, match="M8_FINAL_RUNTIME_ROLE_MISMATCH"):
        final_runtime.load_m8_final_runtime_scene(
            811,
            "dublin-street-close",
            3.0,
            tmp_path / "stage",
            texture_catalog=cast(Any, object()),
            o7_asset_root=tmp_path / "o7",
            o8_asset_root=tmp_path / "o8",
            show_viewer=True,
        )

    assert scene.destroyed
    assert len(releases) == 2


def test_viewer_camera_starts_behind_the_qualified_robot() -> None:
    specification = materialize_o1_runtime_specification(
        811, "dublin-street-close", frontage_grade_deg=3.0
    )
    candidate = next(
        item
        for item in specification.access_plan.spawn_candidates
        if item.candidate_id == specification.access_plan.default_spawn_candidate_id
    )

    position, lookat = final_runtime._viewer_pose(candidate)  # noqa: SLF001

    assert position[2] > candidate.initial_state.position_site_m.z_m
    assert lookat[2] > candidate.initial_state.position_site_m.z_m
    assert position != lookat


def test_control_parses_optional_grade_and_rejects_moving_reset() -> None:
    assert _optional_grade("auto") is None
    assert _optional_grade("3.5") == 3.5
    _require_stationary_reset(
        cast(Any, SimpleNamespace(chassis_velocity=(0.01, 0.0, 0.0, 0.02, 0.0, 0.0)))
    )

    with pytest.raises(ValueError, match="could not convert string to float"):
        _optional_grade("steep")
    with pytest.raises(RuntimeError, match="RESET_PLANAR_SPEED_EXCEEDED"):
        _require_stationary_reset(
            cast(
                Any,
                SimpleNamespace(chassis_velocity=(0.021, 0.0, 0.0, 0.0, 0.0, 0.0)),
            )
        )
    with pytest.raises(RuntimeError, match="RESET_ANGULAR_SPEED_EXCEEDED"):
        _require_stationary_reset(
            cast(
                Any,
                SimpleNamespace(chassis_velocity=(0.0, 0.0, 0.0, 0.051, 0.0, 0.0)),
            )
        )


def test_control_waits_bounded_simulation_time_for_stationary_reset() -> None:
    observations = [
        SimpleNamespace(chassis_velocity=(0.0, 0.0, 0.0, 0.08, 0.0, 0.0)),
        SimpleNamespace(chassis_velocity=(0.0, 0.0, 0.0, 0.04, 0.0, 0.0)),
    ]

    class FakeEnvironment:
        def __init__(self) -> None:
            self.step_counts: list[int] = []

        def step(self, count: int) -> None:
            self.step_counts.append(count)

        def observe(self) -> object:
            return observations.pop(0)

    environment = FakeEnvironment()
    initial = cast(
        Any, SimpleNamespace(chassis_velocity=(0.0, 0.0, 0.0, 0.12, 0.0, 0.0))
    )

    result = _settle_stationary_reset(cast(Any, environment), initial)

    assert result.additional_steps == 200
    assert result.angular_speed_samples_rad_s == (0.12, 0.08, 0.04)
    assert environment.step_counts == [100, 100]


def test_control_fails_closed_when_reset_never_settles() -> None:
    moving = cast(
        Any, SimpleNamespace(chassis_velocity=(0.0, 0.0, 0.0, 0.08, 0.0, 0.0))
    )

    class FakeEnvironment:
        def __init__(self) -> None:
            self.step_counts: list[int] = []

        def step(self, count: int) -> None:
            self.step_counts.append(count)

        def observe(self) -> object:
            return moving

    environment = FakeEnvironment()

    with pytest.raises(RuntimeError, match="RESET_ANGULAR_SPEED_EXCEEDED"):
        _settle_stationary_reset(cast(Any, environment), moving)

    assert environment.step_counts == [100, 100, 100, 100, 100]
