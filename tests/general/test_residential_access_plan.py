"""O5/O6 robot spawn and access-route contract coverage."""

from __future__ import annotations

import pytest

from robot_cleaner.domain.residential_access import (
    AccessRouteMode,
    AccessRouteReason,
    SpawnQualificationCheck,
    SpawnQualificationMethod,
)
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.environment.site.residential.access_plan import (
    compile_residential_access_plan,
)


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
    assert candidate.initial_state.robot_revision == plan.robot_revision
    assert candidate.initial_state.quaternion_xyzw == (0.0, 0.0, 0.0, 1.0)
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
    assert route.safe_completion_pose_included
    assert route.points[-1] == scene.safe_completion_pose


def test_o6_rear_route_exposes_narrow_or_blocked_recovery_truth() -> None:
    outcomes = {
        (
            route.mode,
            route.reason,
            route.executable,
        )
        for seed in range(100)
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
        match="O5_DEFAULT_SPAWN_UNSTABLE_TERRAIN_VARIATION",
    ):
        compile_residential_access_plan(
            scene.objects,
            scene.stay_region,
            scene.no_go_regions,
            scene.safe_completion_pose,
            scene.approach_poses,
            terrain_height_at=lambda x_m, _y_m: x_m,
        )
