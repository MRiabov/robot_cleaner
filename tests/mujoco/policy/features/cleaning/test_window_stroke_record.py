"""One glass stroke on the built robot writes the record a person checks.

End to end: the generated scene, the MuJoCo backend, the runtime controller,
and the executor are all real. The test reads the run's own record, not the
plan it was given (the next-hours plan's PR 3 acceptance).
"""

from __future__ import annotations

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.policy.features.cleaning.window.cleaning import build_window_target
from robot_cleaner.policy.features.cleaning.window.executor import (
    WindowCleaningExecutor,
    prepare_window_cleaning,
)
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStroke,
    CleaningStrokePhase,
    RegionContactDepths,
    WindowCleaningPathPlan,
)
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
from robot_cleaner.policy.features.cleaning.window.records import (
    ContactInputSource,
    PaneSurfaceSource,
    ToolPoseSource,
    WindowCleaningResult,
)
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    ChannelState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.simulation.hardware_definition.brush import BrushParameters
from robot_cleaner.simulation.models import ActuatorId
from robot_cleaner.simulation.mujoco.backend import MuJoCoSpawn, build_mujoco_backend
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

# The planter beside the front elevation is solid, so a 0.4 m stand-off
# leaves the left outrigger blocked below its deployment interlock.
_STANDOFF_M = 0.20


def test_one_glass_stroke_writes_a_carrier_record_that_reads_back(
    scene_801: ResidentialSceneSpec,
) -> None:
    target = build_window_target(scene_801, scene_801.approach_poses[0].window_id)
    spawn = MuJoCoSpawn.in_front_of_window(
        x_m=target.approach_x_m,
        y_m=target.approach_y_m,
        ground_z_m=scene_801.terrain.height_at_m(
            target.approach_x_m, target.approach_y_m
        ),
        heading_rad=target.heading_rad,
        standoff_m=_STANDOFF_M,
        mast_extension_m=0.0,
        mast_elevation_rad=0.18,
    ).model_copy(update={"stabilizer_m": 0.0})
    backend = build_mujoco_backend(scene=scene_801, spawn=spawn, seed=801)
    runtime = RuntimeController(
        simulator_backend=backend,
        clock=backend.clock,
        safety_inputs=SafetyInputs(
            observed_at_s=backend.clock.now_s,
            mast_head_mobility_safe=True,
            stabilizers_retracted=True,
            chassis_stationary=False,
        ),
    )
    runtime.persist_run_seed(801)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    prepare_window_cleaning(backend, runtime)
    panel = target.geometry.panels[1]
    centre_x_m = (panel.lower_x_m + panel.upper_x_m) / 2.0
    stroke = CleaningStroke(
        stroke_index=0,
        phase=CleaningStrokePhase.UPPER_BOX,
        contact_region_id=target.geometry.window_id,
        start=PanePoint(x_m=centre_x_m - 0.075, y_m=0.9),
        end=PanePoint(x_m=centre_x_m + 0.075, y_m=0.9),
        nominal_scale_m=0.15,
    )
    executor = WindowCleaningExecutor(
        runtime=runtime,
        machine=backend,
        frame=target.frame,
        geometry=target.geometry,
        kinematics=measure_mast_kinematics(backend),
        planner=TopFirstWindowPlanner(brush_width_m=0.38, brush_height_m=0.12),
        region_depths=RegionContactDepths(
            proud_of_glass_m=target.region_proud_of_glass_m
        ),
    )

    result = executor.execute(
        WindowCleaningPathPlan(
            window_id=target.geometry.window_id,
            strokes=(stroke,),
            top_sweep_count=0,
            planned_pane_coverage_ratio=0.8,
            minimum_pane_coverage_ratio=0.8,
            reachable_lower_y_m=0.0,
            path_within_window=True,
        )
    )
    backend.close()

    assert WindowCleaningResult.model_validate_json(result.model_dump_json()) == result
    assert result.contact_input_source is ContactInputSource.CARRIER_CLEARANCE
    assert result.pane_surface_source is PaneSurfaceSource.DECLARED_JOB_SPECIFICATION
    # The loop closed on the optical channel, not on the simulator's head pose.
    assert result.tool_pose_source is ToolPoseSource.BRUSH_POSE_CHANNEL
    assert len(result.strokes) == 1
    assert len(result.reward_sequence) == 1
    recorded = result.strokes[0]
    assert recorded.attempted_waypoint_count == 2
    assert [waypoint.waypoint_index for waypoint in recorded.waypoints] == [0, 1]
    minimum_m = BrushParameters().minimum_carrier_clearance_m
    for waypoint in recorded.waypoints:
        assert waypoint.pose_channel_state is ChannelState.AVAILABLE
        assert waypoint.measured_deflection_m is not None
        assert waypoint.carrier_point is not None
        assert waypoint.carrier_gap_m is not None
        assert waypoint.commanded_pose is not None
        if waypoint.accepted:
            assert waypoint.carrier_gap_m >= minimum_m
            assert ActuatorId.MAST_ELEVATION in waypoint.effort_residual
