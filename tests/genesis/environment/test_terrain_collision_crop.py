"""Genesis contracts for the reachable terrain crop and lean content cull."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import numpy as np
import pytest

from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.environment.terrain.reachable import (
    reachable_terrain_bounds,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    SceneContentToggles,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.openusd.stage import export_fixture_stage

pytestmark = pytest.mark.genesis

# A KINEMATIC_VISUAL entry from the shared fixture stage (see stage._fixture_role).
_FIXTURE_VISUAL_ID = "fixture.pitched-member"
_FIXTURE_STATIC_ID = "fixture.nested-parent"


def test_reachable_bounds_contain_spawns_routes_and_clamp_to_terrain() -> None:
    specification = materialize_o1_runtime_specification(
        811, "dublin-street-close", frontage_grade_deg=3.0
    )
    bounds = reachable_terrain_bounds(specification)

    terrain = specification.terrain
    max_x_m = (
        terrain.origin_x_m
        + (len(terrain.height_samples) - 1) * terrain.horizontal_scale_m
    )
    max_y_m = (
        terrain.origin_y_m
        + (len(terrain.height_samples[0]) - 1) * terrain.horizontal_scale_m
    )
    # Never exceeds the compiled terrain extent.
    assert bounds.min_x_m >= terrain.origin_x_m
    assert bounds.min_y_m >= terrain.origin_y_m
    assert bounds.max_x_m <= max_x_m
    assert bounds.max_y_m <= max_y_m

    # Every qualified spawn and every driven route waypoint stays collidable.
    for candidate in specification.access_plan.spawn_candidates:
        if not candidate.qualified:
            continue
        position = candidate.initial_state.position_site_m
        assert bounds.contains_xy(position.x_m, position.y_m)
    for route in specification.access_plan.routes:
        for point in route.points:
            assert bounds.contains_xy(point.x_m, point.y_m)

    # A genuine crop: strictly smaller than the full 48 m x 48 m field.
    assert (bounds.max_x_m - bounds.min_x_m) < (max_x_m - terrain.origin_x_m)
    assert (bounds.max_y_m - bounds.min_y_m) < (max_y_m - terrain.origin_y_m)


def test_physics_eval_build_culls_visuals_and_splits_terrain(tmp_path: Path) -> None:
    sidecar = export_fixture_stage(tmp_path)
    stage_path = tmp_path / "p1-fixture.usda"
    # A small flat collidable field with a reachable crop well inside it.
    field = np.zeros((16, 16), dtype=np.int16)
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}

    scene, mapping = build_usd_fixture_scene(
        stage_path,
        sidecar,
        content=SceneContentToggles.physics_eval_only(),
        terrain_height_field=field,
        terrain_horizontal_scale_m=1.0,
        terrain_vertical_scale_m=0.1,
        terrain_position=(-8.0, -8.0, 0.0),
        terrain_collision_bounds=(-3.0, -3.0, 3.0, 3.0),
        native_terrain_semantic_id="fixture.terrain",
        runtime_entities=runtime_entities,
    )
    try:
        # All KINEMATIC_VISUAL dressing is gone from the runtime.
        assert _FIXTURE_VISUAL_ID not in runtime_entities
        assert _FIXTURE_VISUAL_ID not in mapping
        # Collidable / dynamic geometry survives.
        assert _FIXTURE_STATIC_ID in runtime_entities
        # The cropped terrain is a collidable RigidEntity named as the terrain.
        terrain_entity = runtime_entities["fixture.terrain"]
        assert type(terrain_entity).__name__ == "RigidEntity"
        # No non-terrain KinematicEntity remains in the lean build.
        surround = [
            entity
            for entity in cast(list[object], scene.entities)
            if type(entity).__name__ == "KinematicEntity"
        ]
        assert surround == []
    finally:
        scene.destroy()


def test_rendering_build_adds_low_poly_surround_kinematic(tmp_path: Path) -> None:
    sidecar = export_fixture_stage(tmp_path)
    stage_path = tmp_path / "p1-fixture.usda"
    field = np.zeros((16, 16), dtype=np.int16)
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}

    scene, _ = build_usd_fixture_scene(
        stage_path,
        sidecar,
        content=SceneContentToggles.rendering(),
        terrain_height_field=field,
        terrain_horizontal_scale_m=1.0,
        terrain_vertical_scale_m=0.1,
        terrain_position=(-8.0, -8.0, 0.0),
        terrain_colour=(0.3, 0.4, 0.2),
        terrain_collision_bounds=(-3.0, -3.0, 3.0, 3.0),
        terrain_surround_visual_grid_size=8,
        native_terrain_semantic_id="fixture.terrain",
        runtime_entities=runtime_entities,
    )
    try:
        # Collidable terrain stays a RigidEntity; the surround ring is a
        # collision-free KinematicEntity so cameras see continuous ground.
        assert type(runtime_entities["fixture.terrain"]).__name__ == "RigidEntity"
        kinematic = [
            entity
            for entity in cast(list[object], scene.entities)
            if type(entity).__name__ == "KinematicEntity"
        ]
        assert len(kinematic) >= 1
    finally:
        scene.destroy()
