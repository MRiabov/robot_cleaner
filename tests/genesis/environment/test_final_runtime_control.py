"""Contracts for the runtime-faithful integrated M8 manual-control scene."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest

from robot_cleaner.contracts.control.commands import CommandAuthority
from robot_cleaner.contracts.control.results import CommandResult, CommandResultStatus
from robot_cleaner.contracts.control.state import WorkflowState
from robot_cleaner.contracts.jobs.navigation import Point2D, WindowApproachPose
from robot_cleaner.orchestration.qualification.residential_motion import (
    _apply_dynamic_change,
    _maximum_route_control_cycles,
)
from robot_cleaner.orchestration.scenarios.site_navigation import (
    GenesisNavigationMotionExecutor,
    _mobility_hold_recovery_required,
    _navigation_velocity_targets,
    _resume_assisted_navigation,
    _segment_reverse_required,
)
from robot_cleaner.scene.model.residential.environment import InteractionRole
from robot_cleaner.simulation.environment.residential.generation.site.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.genesis.environment import (
    final_runtime,
    qualification_corpus,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.runtime.adapter import GenesisEnvironment
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import O8CatalogProfile
from scripts.robot.control_final_scene import (
    _optional_grade,
    _require_stationary_reset,
    _settle_stationary_reset,
)


def test_qualification_overview_uses_built_runtime_camera(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    specification = materialize_o1_runtime_specification(
        811, "dublin-street-close", frontage_grade_deg=3.0
    )
    camera = SimpleNamespace(
        render=lambda **_kwargs: (
            np.full((64, 64, 3), 120, dtype=np.uint8),
            None,
            None,
            None,
        )
    )
    loaded = SimpleNamespace(
        benchmark_camera=camera,
        stage_inventory_digest="a" * 64,
        sidecar_inventory_digest="b" * 64,
    )
    assets = qualification_corpus.M8GenesisExecutionAssets(
        texture_catalog=cast(Any, object()),
        vegetation_asset_root=tmp_path / "o7",
        ordinary_asset_root=tmp_path / "o8",
        ordinary_asset_profile=O8CatalogProfile.M8_REVIEW,
        texture_bytes=1,
    )
    monkeypatch.setattr(
        qualification_corpus,
        "load_o7_vegetation_catalog",
        lambda _root: SimpleNamespace(catalog_revision="o7-v2"),
    )
    monkeypatch.setattr(
        qualification_corpus, "prepared_catalog_digest", lambda _catalog: "c" * 64
    )
    pose = qualification_corpus.m8_final_camera_poses(specification)["lot-entry"]

    evidence = qualification_corpus._capture_runtime_overview(
        cast(Any, loaded),
        specification,
        "d" * 64,
        assets,
        tmp_path,
        pose,
    )

    assert evidence.renderer_revision == "m8-final-runtime-overview-v1"
    assert evidence.acceptance_eligible
    assert (tmp_path / evidence.overview_relative_path).is_file()
    assert (tmp_path / evidence.manifest_relative_path).is_file()


class FakeScene:
    def __init__(self) -> None:
        self.destroyed = False
        self.entities: list[object] = []
        self.viewer = SimpleNamespace(
            _pyrender_viewer=SimpleNamespace(set_visible=lambda visible: None)
        )

    def destroy(self) -> None:
        self.destroyed = True


class FakeEntity:
    def __init__(self, kind: str) -> None:
        self.genesis_entity_kind = kind


class FakeTensor:
    def __init__(self, values: object) -> None:
        self.values = values

    def detach(self) -> "FakeTensor":
        return self

    def cpu(self) -> "FakeTensor":
        return self

    def tolist(self) -> object:
        return self.values


class MovableEntity:
    def __init__(self) -> None:
        self.name = "front.clutter.bicycle"
        self.position = [1.0, 2.0, 0.4]
        self.moves: list[tuple[tuple[float, float, float], bool, bool]] = []

    def get_pos(self) -> FakeTensor:
        return FakeTensor(list(self.position))

    def set_pos(
        self,
        position: tuple[float, float, float],
        *,
        zero_velocity: bool,
        relative: bool,
    ) -> None:
        self.position = list(position)
        self.moves.append((position, zero_velocity, relative))

    def get_AABB(self) -> FakeTensor:
        return FakeTensor(
            [
                [self.position[0] - 0.3, self.position[1] - 0.2, 0.0],
                [self.position[0] + 0.3, self.position[1] + 0.2, 0.8],
            ]
        )


def _entry(semantic_id: str, role: InteractionRole) -> object:
    return SimpleNamespace(semantic_id=semantic_id, interaction_role=role)


def test_o9_context_role_validation_distinguishes_tiered_and_all_rigid() -> None:
    entries = (
        _entry("house.main", InteractionRole.STATIC_COLLIDABLE),
        _entry("context.house", InteractionRole.KINEMATIC_VISUAL),
    )
    tiered = {
        "house.main": FakeEntity("RigidEntity"),
        "context.house": FakeEntity("KinematicEntity"),
    }
    all_rigid = {
        "house.main": FakeEntity("RigidEntity"),
        "context.house": FakeEntity("RigidEntity"),
    }

    assert final_runtime._validate_runtime_roles(
        entries,
        cast(Any, tiered),
        frozenset(),
        context_materialization="tiered",
    ) == (1, 1, 0, 1)
    assert final_runtime._validate_runtime_roles(
        entries,
        cast(Any, all_rigid),
        frozenset(),
        context_materialization="all-rigid",
    ) == (2, 0, 1, 0)


def test_runtime_entity_relocation_preserves_identity_and_reports_measured_aabb() -> (
    None
):
    environment = cast(GenesisEnvironment, object.__new__(GenesisEnvironment))
    entity = MovableEntity()
    environment._runtime_entities = {entity.name: entity}
    environment._observation_cache = cast(Any, object())

    bounds = environment.relocate_runtime_entity(entity.name, (4.0, 5.0))

    assert entity.name == "front.clutter.bicycle"
    assert entity.moves == [((4.0, 5.0, 0.4), True, False)]
    assert bounds == ((3.7, 4.8, 0.0), (4.3, 5.2, 0.8))
    assert environment._observation_cache is None


def test_dynamic_change_waits_for_simulation_time_and_replans_measured_aabb() -> None:
    specification = materialize_o1_runtime_specification(
        100004,
        "dublin-raised-basement-terrace",
        frontage_grade_deg=2.4,
    )
    event = specification.task_truth.dynamic_site_changes[0]
    route = next(
        item
        for item in specification.access_plan.routes
        if item.route_id == event.invalidated_route_ids[0]
    )
    affected = next(
        item
        for item in specification.objects
        if item.semantic_id == event.affected_object_ids[0]
    )
    bounds = affected.geometry.world_bounds
    half_width_m = (bounds.maximum.x_m - bounds.minimum.x_m) / 2.0
    half_depth_m = (bounds.maximum.y_m - bounds.minimum.y_m) / 2.0
    clock = SimpleNamespace(now_s=0.0)
    relocations: list[tuple[str, tuple[float, float]]] = []

    def step(steps: int) -> None:
        clock.now_s += steps * 0.1

    def relocate(
        semantic_id: str, target_xy_m: tuple[float, float]
    ) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        relocations.append((semantic_id, target_xy_m))
        return (
            (
                target_xy_m[0] - half_width_m,
                target_xy_m[1] - half_depth_m,
                0.0,
            ),
            (
                target_xy_m[0] + half_width_m,
                target_xy_m[1] + half_depth_m,
                1.0,
            ),
        )

    environment = cast(
        GenesisEnvironment,
        SimpleNamespace(
            clock=clock,
            time_step_s=0.1,
            step=step,
            relocate_runtime_entity=relocate,
        ),
    )

    replanned, evidence, steps = _apply_dynamic_change(
        environment,
        specification,
        route,
        event,
    )

    assert steps == 70
    assert clock.now_s == pytest.approx(event.trigger_time_s)
    assert relocations == [
        (
            event.affected_object_ids[0],
            (event.target_position.x_m, event.target_position.y_m),
        )
    ]
    assert replanned.points != route.points
    assert evidence.stale_route_rejected
    assert evidence.actual_response == "REPLAN"


def test_route_control_horizon_scales_with_authorized_segment_length() -> None:
    specification = materialize_o1_runtime_specification(
        100041,
        "dublin-raised-basement-terrace",
        frontage_grade_deg=0.1,
        require_heightfield_support=True,
    )
    route = next(
        item
        for item in specification.access_plan.routes
        if item.route_id == "route.rear.access"
    )
    environment = cast(GenesisEnvironment, SimpleNamespace(time_step_s=0.01))

    maximum_cycles = _maximum_route_control_cycles(environment, route)

    assert maximum_cycles >= 350


def test_heightfield_runtime_materialization_preserves_frozen_task_truth() -> None:
    cases = (
        (100041, "dublin-raised-basement-terrace", 0.1),
        (100226, "tralee-wide-gated-semi", -2.5),
    )
    for seed, profile_id, grade_deg in cases:
        source = ResidentialSceneGenerator().generate(
            seed,
            profile_id,
            frontage_grade_deg=grade_deg,
            require_heightfield_support=True,
        )

        materialized = materialize_o1_runtime_specification(
            source.seed,
            source.profile_id,
            source.terrain_profile.frontage_grade_deg,
            require_heightfield_support=True,
        )

        assert materialized.task_truth == source.task_truth
        assert materialized.access_plan.routes == source.access_plan.routes
        assert materialized.safe_completion_pose == source.safe_completion_pose
        assert (
            materialized.access_plan.spawn_candidates[
                0
            ].initial_state.position_site_m.x_m
            == source.access_plan.spawn_candidates[0].initial_state.position_site_m.x_m
        )
        assert (
            materialized.access_plan.spawn_candidates[
                0
            ].initial_state.position_site_m.y_m
            == source.access_plan.spawn_candidates[0].initial_state.position_site_m.y_m
        )


def test_imported_runtime_asset_retains_neutral_source_identity() -> None:
    entity = FakeEntity("RigidEntity")
    entities = {"asset.front.clutter.bicycle": entity}
    mapping = {"asset.front.clutter.bicycle": "/World/Bicycle"}

    final_runtime._bind_source_semantic_aliases(
        (_entry("asset.front.clutter.bicycle", InteractionRole.DYNAMIC_RIGID),),
        cast(Any, entities),
        mapping,
        frozenset({"front.clutter.bicycle"}),
    )

    assert entities["front.clutter.bicycle"] is entity
    assert mapping["front.clutter.bicycle"] == "/World/Bicycle"


def test_qualification_registration_records_integrated_runtime_identity(
    tmp_path: Path,
) -> None:
    loaded = SimpleNamespace(
        runtime_mapping_revision="m8-final-o1-o9-runtime-v3",
        terrain_heightmap_digest="a" * 64,
        initial_state_digest="b" * 64,
        runtime_mapping_digest="c" * 64,
        mapped_semantic_ids=("front.clutter.bicycle", "terrain.site.heightfield"),
        sidecar_inventory_digest="d" * 64,
        stage_inventory_digest="f" * 64,
    )

    path = qualification_corpus._write_final_runtime_registration(
        tmp_path,
        "e" * 64,
        cast(Any, loaded),
        O8CatalogProfile.M8_REVIEW,
    )

    payload = path.read_text(encoding="utf-8")
    assert '"registration_revision": "m8-final-o1-o9-runtime-v3"' in payload
    assert '"o8_catalog_profile": "M8_REVIEW"' in payload
    assert '"front.clutter.bicycle"' in payload


def test_final_scene_runtime_builds_viewer_before_one_scene_build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    specification = materialize_o1_runtime_specification(
        811, "dublin-street-close", frontage_grade_deg=3.0
    )
    terrain_alias = "site.road"
    static_id = "house.main"
    visual_id = "vegetation.runtime"
    entries = (
        _entry(terrain_alias, InteractionRole.STATIC_COLLIDABLE),
        _entry(static_id, InteractionRole.STATIC_COLLIDABLE),
        _entry(visual_id, InteractionRole.KINEMATIC_VISUAL),
    )
    sidecar = SimpleNamespace(
        entries=entries,
        inventory_digest="a" * 64,
        stage_inventory_digest="b" * 64,
    )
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
        scene.entities = [terrain, entities[static_id], entities[visual_id], robot]
        return scene, {entry.semantic_id: entry.semantic_id for entry in entries}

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
    )

    builder_options = cast(dict[str, Any], captured["kwargs"])
    assert builder_options["accepted_runtime_rigid_options"] is True
    assert builder_options["aggregate_static_collidables"] is True
    assert builder_options["static_collidable_visuals"] is True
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
    environment_options = cast(dict[str, Any], captured["environment"])
    assert environment_options["show_viewer"] is True
    assert environment_options["manual_viewer_controls"] is True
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


def test_navigation_retries_only_explicit_measured_mobility_hold_rejection() -> None:
    rejected = CommandResult(
        command_sequence_id=1,
        completed_at_s=1.0,
        applied_linear_velocity_mps=0.0,
        applied_angular_velocity_radps=0.0,
        status=CommandResultStatus.REJECTED,
        failure_reason="ACTUATOR_LIMIT",
    )
    mobility_hold = cast(
        Any,
        SimpleNamespace(
            faults=(
                SimpleNamespace(
                    detail=("drive requires measured mobility hold: joint=mast_yaw")
                ),
            )
        ),
    )
    unrelated = cast(
        Any,
        SimpleNamespace(faults=(SimpleNamespace(detail="wheel target invalid"),)),
    )

    assert _mobility_hold_recovery_required(rejected, mobility_hold)
    assert not _mobility_hold_recovery_required(rejected, unrelated)
    assert not _mobility_hold_recovery_required(
        CommandResult(
            command_sequence_id=2,
            completed_at_s=1.0,
            applied_linear_velocity_mps=0.0,
            applied_angular_velocity_radps=0.0,
        ),
        mobility_hold,
    )


def test_navigation_recovery_uses_valid_paused_transition_sequence() -> None:
    calls: list[tuple[str, WorkflowState, CommandAuthority | None]] = []

    class FakeRuntime:
        def resume(self, target: WorkflowState, authority: CommandAuthority) -> None:
            calls.append(("resume", target, authority))

        def transition_workflow(self, target: WorkflowState) -> None:
            calls.append(("transition", target, None))

    _resume_assisted_navigation(cast(Any, FakeRuntime()), CommandAuthority.AUTONOMY)

    assert calls == [
        ("resume", WorkflowState.MANUAL, CommandAuthority.AUTONOMY),
        ("transition", WorkflowState.ASSISTED, None),
    ]


def test_navigation_reverses_only_for_forced_or_behind_segments() -> None:
    assert _segment_reverse_required(
        forced_reverse=True,
        automatic_reverse=False,
        forward_heading_error=0.0,
    )
    assert _segment_reverse_required(
        forced_reverse=False,
        automatic_reverse=True,
        forward_heading_error=2.5,
    )
    assert not _segment_reverse_required(
        forced_reverse=False,
        automatic_reverse=True,
        forward_heading_error=2.0,
    )


def test_m8_curve_profile_countersteers_before_stopping_translation() -> None:
    assert _navigation_velocity_targets(
        heading_error=0.20,
        reverse_motion=False,
        curved_path_tracking=True,
    ) == pytest.approx((0.1111111111, 0.30))
    assert _navigation_velocity_targets(
        heading_error=-0.20,
        reverse_motion=True,
        curved_path_tracking=True,
    ) == pytest.approx((-0.1111111111, -0.30))
    assert _navigation_velocity_targets(
        heading_error=0.50,
        reverse_motion=False,
        curved_path_tracking=True,
    ) == (0.0, 0.30)
    assert _navigation_velocity_targets(
        heading_error=0.20,
        reverse_motion=False,
        curved_path_tracking=False,
    ) == (0.0, 0.30)


def test_navigation_chassis_contact_pauses_before_failing() -> None:
    pauses: list[CommandAuthority] = []

    class FakeRuntime:
        def pause(self, authority: CommandAuthority) -> None:
            pauses.append(authority)

    executor = GenesisNavigationMotionExecutor(
        environment=cast(Any, object()),
        site_offset=Point2D(x_m=0.0, y_m=0.0),
        chassis_contact_observed=True,
    )

    with pytest.raises(
        RuntimeError, match="GENESIS_NAVIGATION_UNINTENDED_CHASSIS_CONTACT"
    ):
        executor._fail_on_chassis_contact(
            cast(Any, FakeRuntime()),
            CommandAuthority.AUTONOMY,
            WindowApproachPose(
                window_id="route.fixture", position=Point2D(x_m=1.0, y_m=2.0)
            ),
        )

    assert pauses == [CommandAuthority.AUTONOMY]
