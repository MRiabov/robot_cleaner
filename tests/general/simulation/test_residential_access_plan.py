"""O5/O6 robot spawn and access-route contract coverage."""

from __future__ import annotations

import pytest

from robot_cleaner.contracts.jobs.navigation import Point2D, Polygon2D
from robot_cleaner.scene.model.residential.access import (
    AccessRouteMode,
    AccessRouteReason,
    SpawnQualificationCheck,
    SpawnQualificationMethod,
)
from robot_cleaner.scene.model.residential.environment import (
    ResidentialSceneSpec,
    SceneObject,
)
from robot_cleaner.simulation.environment.residential.generation.site import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.environment.residential.generation.site.access_geometry import (
    point_in_polygon,
    route_region_clearance,
)
from robot_cleaner.simulation.environment.residential.generation.site.access_plan import (
    compile_residential_access_plan,
)
from robot_cleaner.simulation.environment.residential.generation.site.route_obstacles import (
    bounds_polygon as _bounds_polygon,
)
from robot_cleaner.simulation.environment.residential.generation.site.route_obstacles import (
    project_route_obstacles,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_pose import (
    terrain_aligned_reset,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_sampling import (
    RESET_ENVELOPE_RADIUS_M,
)


def test_entry_extension_projects_as_one_conservative_route_obstacle() -> None:
    scene = ResidentialSceneGenerator().generate(3012, "dublin-raised-basement-terrace")

    obstacles = project_route_obstacles(
        tuple((item, item.geometry.world_bounds) for item in scene.objects),
        maximum_y_m=100.0,
    )
    obstacle_ids = tuple(semantic_id for semantic_id, _ in obstacles)

    assert obstacle_ids.count("house.entry.extension") == 1
    assert not any(
        semantic_id.startswith("house.entry.extension.") for semantic_id in obstacle_ids
    )
    assert "access.front-gate" in obstacle_ids
    assert not any(
        semantic_id.startswith("access.") and ".frame." in semantic_id
        for semantic_id in obstacle_ids
    )
    assert not any("hinge-strap" in semantic_id for semantic_id in obstacle_ids)


@pytest.mark.parametrize(
    "profile_id",
    (
        "dublin-raised-basement-terrace",
        "tralee-wide-gated-semi",
        "dublin-mixed-lawn-drive-row",
        "tralee-multi-glazed-bungalow",
    ),
)
def test_o5_default_spawn_has_complete_robot_bound_qualification(
    profile_id: str,
) -> None:
    scene = ResidentialSceneGenerator().generate(3012, profile_id)
    plan = scene.access_plan

    candidate = next(
        item
        for item in plan.spawn_candidates
        if item.candidate_id == plan.default_spawn_candidate_id
    )
    assert candidate.qualified
    assert candidate.scene_seed == 3012
    assert candidate.sampler_revision == "m8-o5-frontage-spawn-v2"
    assert len(candidate.wheel_support_gaps_m) == 4
    assert max(candidate.wheel_support_gaps_m) <= 0.01
    assert candidate.initial_state.robot_revision == plan.robot_revision
    assert sum(
        value * value for value in candidate.initial_state.quaternion_xyzw
    ) == pytest.approx(1.0)
    assert candidate.initial_state.base_linear_velocity_m_s == (0.0, 0.0, 0.0)
    assert candidate.initial_state.base_angular_velocity_rad_s == (0.0, 0.0, 0.0)
    assert set(candidate.initial_state.actuator_positions) == {
        "mast.yaw",
        "mast.elevation",
        "mast.extension",
        "stabilizer.left",
        "stabilizer.right",
        "camera.elevated.extension",
    }
    assert candidate.initial_state.actuator_positions == {
        "mast.yaw": 0.0,
        "mast.elevation": 0.26,
        "mast.extension": 0.0,
        "stabilizer.left": 0.0,
        "stabilizer.right": 0.0,
        "camera.elevated.extension": 0.0,
    }
    assert {item.check for item in candidate.evidence} == set(SpawnQualificationCheck)
    assert all(item.passed for item in candidate.evidence)
    assert {item.method for item in candidate.evidence} == {
        SpawnQualificationMethod.DETERMINISTIC_SCENE_PREFLIGHT
    }
    stability = next(
        item
        for item in candidate.evidence
        if item.check is SpawnQualificationCheck.STABILITY
    )
    assert stability.maximum_height_variation_m is not None
    route = next(
        item
        for item in candidate.evidence
        if item.check is SpawnQualificationCheck.ROUTE
    )
    assert route.minimum_clearance_m is not None
    assert route.minimum_clearance_m >= 0.12


def test_o5_nominal_route_starts_at_default_and_visits_two_approaches_and_safe_pose() -> (
    None
):
    scene = ResidentialSceneGenerator().generate(3012, "dublin-raised-basement-terrace")

    route = next(
        item
        for item in scene.access_plan.routes
        if item.route_id == "route.front.nominal"
    )

    assert (
        route.start_spawn_candidate_id == scene.access_plan.default_spawn_candidate_id
    )
    assert route.executable
    assert route.mode is AccessRouteMode.FORWARD
    assert route.reason is AccessRouteReason.VALID
    assert len(route.approach_window_ids) == 2
    assert "house.window.front.lower-ground" not in route.approach_window_ids
    assert route.safe_completion_pose_included
    assert route.points[-1] == scene.safe_completion_pose


def test_o5_front_route_fails_closed_when_frontage_requires_steps() -> None:
    scene = ResidentialSceneGenerator().generate(
        200699, "dublin-raised-basement-terrace"
    )
    route = next(
        item
        for item in scene.access_plan.routes
        if item.route_id == "route.front.nominal"
    )

    assert abs(scene.terrain_profile.frontage_grade_deg) > 3.0
    assert not route.executable
    assert route.mode is AccessRouteMode.BLOCKED
    assert route.reason is AccessRouteReason.GRADE_BLOCKED
    assert route.minimum_clearance_m == 0.0


def test_o6_rear_route_exposes_narrow_or_blocked_recovery_truth() -> None:
    outcomes = {
        (
            route.mode,
            route.reason,
            route.executable,
        )
        for seed in range(6)
        for route in (
            next(
                item
                for item in ResidentialSceneGenerator()
                .generate(seed, "dublin-mixed-lawn-drive-row")
                .access_plan.routes
                if item.route_id == "route.rear.access"
            ),
        )
    }

    assert outcomes
    assert all(
        mode
        in {
            AccessRouteMode.FORWARD,
            AccessRouteMode.REVERSE_ONLY,
            AccessRouteMode.NO_TURNAROUND,
            AccessRouteMode.BLOCKED,
        }
        for mode, _, _ in outcomes
    )
    assert all(
        executable is (mode is not AccessRouteMode.BLOCKED)
        for mode, _, executable in outcomes
    )


def test_partial_reset_state_fails_closed() -> None:
    scene = ResidentialSceneGenerator().generate(8, "dublin-raised-basement-terrace")
    candidate = scene.access_plan.spawn_candidates[0]
    payload = candidate.initial_state.model_dump()
    payload["actuator_positions"] = {"mast.yaw": 0.0}

    with pytest.raises(ValueError, match="O5_SPAWN_INITIAL_ACTUATORS_INCOMPLETE"):
        type(candidate.initial_state).model_validate(payload)


def test_spawn_preflight_rejects_unstable_terrain_instead_of_marking_it_passed() -> (
    None
):
    scene = ResidentialSceneGenerator().generate(8, "dublin-raised-basement-terrace")

    with pytest.raises(
        ValueError,
        match="O5_FRONTAGE_SPAWN_SAMPLE_EXHAUSTED",
    ):
        compile_residential_access_plan(
            scene.objects,
            scene.stay_region,
            scene.no_go_regions,
            scene.safe_completion_pose,
            scene.approach_poses,
            scene_seed=scene.seed,
            terrain_height_at=lambda x_m, _y_m: x_m,
        )


def test_spawn_records_four_wheel_support_gaps_without_requiring_verticality() -> None:
    scene = ResidentialSceneGenerator().generate(72, "dublin-mixed-lawn-drive-row")
    candidate = scene.access_plan.spawn_candidates[0]

    assert len(candidate.wheel_support_gaps_m) == 4
    assert all(0.0 <= gap_m <= 0.01 for gap_m in candidate.wheel_support_gaps_m)


def test_native_heightfield_spawn_does_not_treat_terrain_bound_path_as_obstacle() -> (
    None
):
    scene = ResidentialSceneGenerator().generate(
        100833,
        "tralee-reference-02",
        require_heightfield_support=True,
    )

    candidate = scene.access_plan.spawn_candidates[0]
    assert candidate.qualified
    assert max(candidate.wheel_support_gaps_m) <= 0.01


def test_spawn_sampling_replays_one_seed_and_varies_across_scene_seeds() -> None:
    first = (
        ResidentialSceneGenerator()
        .generate(101, "dublin-raised-basement-terrace")
        .access_plan.spawn_candidates[0]
    )
    replay = (
        ResidentialSceneGenerator()
        .generate(101, "dublin-raised-basement-terrace")
        .access_plan.spawn_candidates[0]
    )
    different = (
        ResidentialSceneGenerator()
        .generate(102, "dublin-raised-basement-terrace")
        .access_plan.spawn_candidates[0]
    )

    assert replay == first
    assert different.sampling_seed != first.sampling_seed
    assert (
        different.initial_state.position_site_m != first.initial_state.position_site_m
    )


def test_sloped_support_aligns_complete_reset_instead_of_dropping_level_robot() -> None:
    quaternion, center_z_m, wheel_gaps_m = terrain_aligned_reset(
        (0.425, 0.575, 0.425, 0.575)
    )

    assert sum(value * value for value in quaternion) == pytest.approx(1.0)
    assert quaternion[0] > 0.0
    assert quaternion[1] == pytest.approx(0.0)
    assert center_z_m > 0.655
    assert center_z_m < 0.662
    assert wheel_gaps_m == pytest.approx((0.0, 0.0, 0.0, 0.0))


def test_default_spawn_keeps_robot_envelope_clear_of_customer_vehicle() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    candidate = scene.access_plan.spawn_candidates[0]
    center = candidate.initial_state.position_site_m
    vehicle = next(
        item for item in scene.objects if item.semantic_id == "vehicle.customer"
    )

    bounds = vehicle.geometry.world_bounds
    assert (
        center.x_m + 0.46 + 0.12 <= bounds.minimum.x_m
        or center.x_m - 0.46 - 0.12 >= bounds.maximum.x_m
        or center.y_m + 0.37 + 0.12 <= bounds.minimum.y_m
        or center.y_m - 0.37 - 0.12 >= bounds.maximum.y_m
    )


def test_o5_front_route_keeps_complete_chassis_clear_of_customer_vehicle() -> None:
    scene = ResidentialSceneGenerator().generate(3012, "dublin-raised-basement-terrace")
    route = next(
        item
        for item in scene.access_plan.routes
        if item.route_id == "route.front.nominal"
    )
    vehicle = next(
        item for item in scene.objects if item.semantic_id == "vehicle.customer"
    )

    assert route.executable
    assert (
        route_region_clearance(
            route.points,
            scene.stay_region,
            (_bounds_polygon(vehicle),),
        )
        - RESET_ENVELOPE_RADIUS_M
        >= 0.12
    )


def test_o5_front_route_reports_sealed_procedural_site_as_blocked() -> None:
    scene = ResidentialSceneGenerator().generate(23, "dublin-mixed-lawn-drive-row")
    sealed_objects = _sealed_frontage_objects(scene)
    access_plan = compile_residential_access_plan(
        sealed_objects,
        scene.stay_region,
        scene.no_go_regions,
        scene.safe_completion_pose,
        scene.approach_poses,
        scene_seed=scene.seed,
        terrain_height_at=scene.terrain.height_at_m,
    )
    route = next(
        item for item in access_plan.routes if item.route_id == "route.front.nominal"
    )

    assert not route.executable
    assert route.mode is AccessRouteMode.BLOCKED
    assert route.reason is AccessRouteReason.OBSTACLE_BLOCKED
    assert route.minimum_clearance_m == 0.0


def _sealed_frontage_objects(
    scene: ResidentialSceneSpec,
) -> tuple[SceneObject, ...]:
    stay_minimum_x_m = min(point.x_m for point in scene.stay_region.vertices)
    stay_maximum_x_m = max(point.x_m for point in scene.stay_region.vertices)
    seal = next(
        item for item in scene.objects if item.semantic_id == "boundary.front-wall"
    )
    return tuple(
        item.model_copy(
            update={
                "geometry": item.geometry.model_copy(
                    update={
                        "center_x_m": (stay_minimum_x_m + stay_maximum_x_m) / 2.0,
                        "center_y_m": 4.5,
                        "size_x_m": stay_maximum_x_m - stay_minimum_x_m,
                        "size_y_m": 0.30,
                    }
                )
            }
        )
        if item.semantic_id == seal.semantic_id
        else item
        for item in scene.objects
    )


def test_o5_seeded_frontage_spawn_fails_when_site_has_no_qualified_route() -> None:
    scene = ResidentialSceneGenerator().generate(23, "dublin-mixed-lawn-drive-row")
    with pytest.raises(ValueError, match="O5_FRONTAGE_SPAWN_SAMPLE_EXHAUSTED"):
        compile_residential_access_plan(
            _sealed_frontage_objects(scene),
            scene.stay_region,
            scene.no_go_regions,
            scene.safe_completion_pose,
            scene.approach_poses,
            scene_seed=scene.seed,
            terrain_height_at=scene.terrain.height_at_m,
            require_executable_front_route=True,
        )


def test_atlas_reference_seed_retains_two_bounded_front_approaches() -> None:
    scene = ResidentialSceneGenerator().generate(303, "tralee-reference-09")

    assert len(scene.approach_poses) == 2
    assert all(
        point_in_polygon(approach.position, scene.stay_region)
        for approach in scene.approach_poses
    )


def test_rear_route_fails_closed_when_a_no_go_region_crosses_its_retreat() -> None:
    scene = ResidentialSceneGenerator().generate(8, "dublin-raised-basement-terrace")
    rear = next(
        route
        for route in scene.access_plan.routes
        if route.route_id == "route.rear.access"
    )
    rear_point = rear.points[-3]
    blocker = Polygon2D(
        vertices=(
            Point2D(x_m=rear_point.x_m - 0.2, y_m=rear_point.y_m - 0.2),
            Point2D(x_m=rear_point.x_m + 0.2, y_m=rear_point.y_m - 0.2),
            Point2D(x_m=rear_point.x_m + 0.2, y_m=rear_point.y_m + 0.2),
            Point2D(x_m=rear_point.x_m - 0.2, y_m=rear_point.y_m + 0.2),
        )
    )

    plan = compile_residential_access_plan(
        scene.objects,
        scene.stay_region,
        (*scene.no_go_regions, blocker),
        scene.safe_completion_pose,
        scene.approach_poses,
        scene_seed=scene.seed,
        terrain_height_at=scene.terrain.height_at_m,
    )
    blocked = next(
        route for route in plan.routes if route.route_id == "route.rear.access"
    )

    assert not blocked.executable
    assert blocked.mode is AccessRouteMode.BLOCKED
    assert blocked.reason is AccessRouteReason.OBSTACLE_BLOCKED
    assert blocked.minimum_clearance_m == 0.0
