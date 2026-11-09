"""The working position answers the window, not a constant stand-off."""

from __future__ import annotations

from robot_cleaner.policy.features.cleaning.window.cleaning import (
    WindowTargetSet,
    build_window_target,
)
from robot_cleaner.policy.features.navigation.planning.working_position import (
    plan_working_position,
    reachable_lower_y_m,
)
from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


def _target_and_kinematics(
    scene: ResidentialSceneSpec,
) -> tuple[WindowTargetSet, MastKinematics]:
    """Return the window target and the measured mast at the approach pose."""
    target = build_window_target(scene, scene.approach_poses[0].window_id)
    # This is a working-position test, not a frontage test: it holds one level
    # ground at the street datum so the sampled frontage grade does not set the
    # mast geometry. The window still comes from the generated scene.
    spawn = MuJoCoSpawn.in_front_of_window(
        x_m=target.approach_x_m,
        y_m=target.approach_y_m,
        ground_z_m=0.0,
        heading_rad=target.heading_rad,
        standoff_m=0.0,
        mast_extension_m=0.0,
        mast_elevation_rad=0.18,
    ).model_copy(update={"stabilizer_m": 0.0})
    backend = build_mujoco_backend(spawn=spawn, seed=scene.seed)
    try:
        return target, measure_mast_kinematics(backend)
    finally:
        backend.close()


def test_the_projection_sill_pushes_the_working_position_back_to_reach_the_glass() -> (
    None
):
    """At the qualified approach the sill blocks the lower boom, so park back.

    Backing away makes the boom shallower, which is what carries it in front of
    the projecting sill instead of through it. The policy must find that, and it
    must report a floor the planner can use rather than a fictional one.
    """
    scene = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    target, kinematics = _target_and_kinematics(scene)
    position = plan_working_position(
        target.frame,
        target.geometry,
        kinematics,
        obstacles=target.approach_obstacles,
    )
    assert position.standoff_m < 0.0
    assert position.reachable_lower_y_m < 0.35
    assert position.meets_minimum_pane_coverage


def test_without_a_projecting_member_the_qualified_approach_is_kept() -> None:
    scene = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    target, kinematics = _target_and_kinematics(scene)
    position = plan_working_position(
        target.frame, target.geometry, kinematics, obstacles=()
    )
    assert position.standoff_m == 0.0
    assert position.reachable_lower_y_m == 0.0
    assert position.reachable_pane_coverage_ratio == 1.0


def test_the_clearance_test_is_what_raises_the_floor(
    scene_801: ResidentialSceneSpec,
) -> None:
    """With the glass seated in its frame the sill stands 272.5 mm proud of it."""
    target, kinematics = _target_and_kinematics(scene_801)
    assert reachable_lower_y_m(target.frame, target.geometry, kinematics) == 0.0
    assert (
        reachable_lower_y_m(
            target.frame,
            target.geometry,
            kinematics,
            obstacles=target.approach_obstacles,
        )
        > 0.4
    )
