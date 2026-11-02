"""Fixed-seed single-pane case for the simulator-neutral policy workflow.

The case composes one pane-cleaning run. The simulator backend and the clock are
passed in by the entry point that runs the case, so this module never imports
another epic's infrastructure.
"""

from dataclasses import dataclass

from robot_cleaner.policy.features.cleaning.models import (
    MastTargetPose,
    PaneGeometry,
    PaneTarget,
)
from robot_cleaner.policy.features.cleaning.oracle_reference_policy import (
    OracleTruthPaneTargetSource,
)
from robot_cleaner.policy.features.cleaning.pane_cleaning import (
    PaneCleaningPhase,
    PaneCleaningResult,
    PaneCleaningWorkflow,
)
from robot_cleaner.policy.features.cleaning.planning import VerticalPassPlanner
from robot_cleaner.policy.features.cleaning.safety import M4CleaningSafetyGate
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.contract.clock import SimulationClock
from robot_cleaner.runtime.features.control_loop.contract.simulator_backend import (
    RuntimeSimulatorBackend,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.runtime.features.stability.evaluator import (
    StabilityEvaluator,
    load_stability_parameters,
)
from robot_cleaner.runtime.features.stability.models import (
    MastMassCase,
    StabilityInput,
    StabilityParameters,
    SupportLoad,
    WindProfile,
    WindProfileType,
)
from robot_cleaner.runtime.models import RuntimeEvent
from robot_cleaner.shared.machine_parameters import (
    stability_parameters_path,
)
from robot_cleaner.simulation.hardware_definition.brush import (
    BrushParameters,
)


@dataclass(frozen=True)
class SinglePaneScenarioRun:
    """The cleaning result and the repeatable event stream the case produced."""

    result: PaneCleaningResult
    events: tuple[RuntimeEvent, ...]


def run_single_pane_scenario(
    seed: int, *, simulator_backend: RuntimeSimulatorBackend, clock: SimulationClock
) -> SinglePaneScenarioRun:
    """Complete one pane using only simulation time and the stability gate."""
    parameters = load_stability_parameters(stability_parameters_path())
    planner = _planner()
    target = _target()
    runtime = RuntimeController(
        simulator_backend=simulator_backend,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    runtime.persist_run_seed(seed)
    _prepare_for_stabilized_autonomy(runtime, clock)
    workflow = PaneCleaningWorkflow(
        runtime=runtime,
        pane_target_source=OracleTruthPaneTargetSource(target),
        safety_gate=M4CleaningSafetyGate(
            evaluator=StabilityEvaluator(parameters),
            stability_input_source=SinglePaneStabilityInputSource(parameters),
        ),
        planner=planner,
        safety_input_source=lambda: _scenario_safety_inputs(clock),
    )
    workflow.start(target.geometry.pane_id)
    for _ in range(20):
        if workflow.phase is PaneCleaningPhase.COMPLETED:
            break
        workflow.advance()
    if workflow.phase is not PaneCleaningPhase.COMPLETED:
        raise RuntimeError(
            "single-pane scenario did not complete within its step bound"
        )
    return SinglePaneScenarioRun(
        result=workflow.result(),
        events=tuple(runtime.event_log.events),
    )


@dataclass(frozen=True)
class SinglePaneStabilityInputSource:
    """Exact scenario inputs supplied to M4; M5 never derives stability itself."""

    parameters: StabilityParameters
    mast_case: MastMassCase = MastMassCase.DESIGN

    def stability_input_for(
        self,
        *,
        pane_id: str,
        target_pose: MastTargetPose,
        simulation_time_s: float,
    ) -> StabilityInput:
        del pane_id
        return StabilityInput(
            evaluated_at_s=simulation_time_s,
            mast_case=self.mast_case,
            extension_m=target_pose.extension_m,
            yaw_rad=target_pose.yaw_rad,
            elevation_rad=target_pose.elevation_rad,
            tank_fill_fraction=0.5,
            # This fixed workflow case supplies a level, fresh tilt as its
            # scenario input. A real run reads the chassis IMU; this scenario
            # exists to exercise the workflow, not to qualify a stance.
            tilt_roll_rad=0.0,
            tilt_pitch_rad=0.0,
            tilt_observed_at_s=simulation_time_s,
            support_observed_at_s=simulation_time_s,
            support_loads=tuple(
                SupportLoad(
                    support_id=support.support_id,
                    load_n=max(
                        support.minimum_load_n,
                        self.parameters.minimum_support_load_n,
                    )
                    + 50.0,
                )
                for support in self.parameters.support_points
            ),
            wind=WindProfile(
                wind_profile_type=WindProfileType.MEAN,
                observed_at_s=simulation_time_s,
                started_at_s=simulation_time_s,
                mean_force_n=0.0,
            ),
        )


def _scenario_safety_inputs(clock: SimulationClock) -> SafetyInputs:
    """The fixed scenario's current safety input, with a fresh level tilt.

    This workflow case has no chassis IMU, so it supplies a level measurement at
    the current simulation time. It exercises the workflow and the tilt's
    freshness bound; it does not assess a stance or the sensor.
    """
    return SafetyInputs(
        observed_at_s=clock.now_s,
        mast_head_mobility_safe=False,
        stabilizers_retracted=False,
        chassis_stationary=True,
        drive_hold_engaged=True,
        front_stabilizers_deployed=True,
        left_support_load_n=60.0,
        right_support_load_n=60.0,
        tilt_roll_rad=0.0,
        tilt_pitch_rad=0.0,
        tilt_observed_at_s=clock.now_s,
    )


def _prepare_for_stabilized_autonomy(
    runtime: RuntimeController, clock: SimulationClock
) -> None:
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    runtime.update_safety_inputs(_scenario_safety_inputs(clock))
    runtime.transition_workflow(WorkflowState.ASSISTED)


def _target() -> PaneTarget:
    return PaneTarget(
        geometry=PaneGeometry(
            pane_id="pane.front.upstairs.left",
            frame_id="pane.front.upstairs.left.frame",
            width_m=1.2,
            height_m=1.0,
        ),
        cleaning_start_pose=MastTargetPose(
            yaw_rad=0.0, elevation_rad=0.4, extension_m=1.0
        ),
        retracted_pose=MastTargetPose(yaw_rad=0.0, elevation_rad=0.2, extension_m=0.0),
    )


def _planner() -> VerticalPassPlanner:
    """Keep the recorded scenario planner configuration in one inspectable place."""
    return VerticalPassPlanner(
        brush_width_m=BrushParameters().design_swath_width_m,
        overlap_ratio=0.2,
        include_edge_or_rinse_pass=True,
    )
