"""Motion-backed O5/O6 route qualification for one residential Genesis scene."""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot

from robot_cleaner.contracts.control.commands import CommandAuthority
from robot_cleaner.contracts.control.observations import SafetyInputs
from robot_cleaner.contracts.control.state import WorkflowState
from robot_cleaner.contracts.jobs.navigation import (
    LocalizationEstimate,
    NavigationPolicyConfig,
    Point2D,
    SiteGeometry,
    WindowApproachPose,
)
from robot_cleaner.evaluation.evidence.environment_qualification import (
    M8RouteExecutionEvidence,
    M8RouteExecutionStatus,
    canonical_digest,
)
from robot_cleaner.orchestration.scenarios.site_navigation import (
    GenesisNavigationMotionExecutor,
)
from robot_cleaner.policy.navigation.authorization import (
    DeterministicNavigationGate,
    SiteNavigationWorkflow,
)
from robot_cleaner.runtime.control.controller import RuntimeController
from robot_cleaner.scene.model.residential.access import (
    AccessRouteMode,
    ResidentialAccessRoute,
)
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.environment.contracts import (
    SensorId,
    SimulationObservation,
)
from robot_cleaner.simulation.genesis.runtime.adapter import GenesisEnvironment

M8_ROUTE_EXECUTION_REVISION = "m8-o5-o6-route-execution-v1"
_ROUTE_BOUNDARY_BUFFER_M = 0.01
_START_POSITION_TOLERANCE_M = 0.10
_APPROACH_MATCH_TOLERANCE_M = 1.0e-6
_RESET_PLANAR_SPEED_LIMIT_MPS = 0.02
_RESET_ANGULAR_SPEED_LIMIT_RAD_S = 0.05
_RESET_SETTLE_INCREMENT_STEPS = 100
_RESET_SETTLE_LIMIT_STEPS = 500
_ROUTE_CONTROL_STEPS = 50
_WHEEL_CONTACT_IDS = tuple(
    sorted(
        sensor.value
        for sensor in (
            SensorId.WHEEL_FRONT_LEFT_CONTACT,
            SensorId.WHEEL_REAR_LEFT_CONTACT,
            SensorId.WHEEL_FRONT_RIGHT_CONTACT,
            SensorId.WHEEL_REAR_RIGHT_CONTACT,
        )
    )
)


@dataclass(frozen=True)
class M8RouteQualificationRun:
    """All authored route outcomes plus the last measured observation."""

    revision: str
    route_executions: tuple[M8RouteExecutionEvidence, ...]
    final_observation: SimulationObservation
    simulation_step_count: int


@dataclass(frozen=True)
class _CurrentSceneGeometryProvider:
    runtime: RuntimeController
    specification: ResidentialSceneSpec

    def site_geometry(self) -> SiteGeometry:
        return SiteGeometry(
            geometry_revision=(
                f"{self.specification.generator_revision}:"
                f"{self.specification.access_plan.contract_revision}"
            ),
            stay_region=self.specification.stay_region,
            no_go_regions=self.specification.no_go_regions,
            safe_completion_pose=self.specification.safe_completion_pose,
            semantic_confidence=1.0,
            observed_at_s=self.runtime.clock.now_s,
        )


def execute_residential_routes(
    environment: GenesisEnvironment,
    specification: ResidentialSceneSpec,
    baseline_observation: SimulationObservation,
) -> M8RouteQualificationRun:
    """Execute every authored route independently from the qualified reset pose."""
    routes = tuple(
        sorted(specification.access_plan.routes, key=lambda item: item.route_id)
    )
    evidence: list[M8RouteExecutionEvidence] = []
    final_observation = baseline_observation
    total_steps = 0
    for route in routes:
        if not route.executable:
            digest = canonical_digest(baseline_observation)
            evidence.append(
                M8RouteExecutionEvidence(
                    route_id=route.route_id,
                    expected_executable=False,
                    route_mode=route.mode.value,
                    route_reason=route.reason.value,
                    status=M8RouteExecutionStatus.DECLARED_BLOCKED,
                    commanded_waypoint_count=0,
                    reached_waypoint_count=0,
                    required_approach_window_ids=route.approach_window_ids,
                    reached_approach_window_ids=(),
                    safe_retreat_completed=False,
                    simulation_step_count=0,
                    maximum_arrival_error_m=0.0,
                    contacted_wheel_ids=(),
                    chassis_contact_observed=False,
                    mobility_hold_recovery_count=0,
                    initial_observation_digest=digest,
                    final_observation_digest=digest,
                )
            )
            continue
        route_evidence, final_observation = _execute_route(
            environment, specification, route
        )
        evidence.append(route_evidence)
        total_steps += route_evidence.simulation_step_count
    if not evidence:
        raise RuntimeError("M8_ROUTE_EVIDENCE_MISSING")
    return M8RouteQualificationRun(
        revision=M8_ROUTE_EXECUTION_REVISION,
        route_executions=tuple(evidence),
        final_observation=final_observation,
        simulation_step_count=total_steps,
    )


def _execute_route(
    environment: GenesisEnvironment,
    specification: ResidentialSceneSpec,
    route: ResidentialAccessRoute,
) -> tuple[M8RouteExecutionEvidence, SimulationObservation]:
    initial = environment.reset(specification.seed)
    initial, settlement_steps = _settle_stationary(environment, initial)
    start = route.points[0]
    start_error_m = hypot(
        initial.chassis_position_m[0] - start.x_m,
        initial.chassis_position_m[1] - start.y_m,
    )
    if start_error_m > _START_POSITION_TOLERANCE_M:
        raise RuntimeError(
            f"M8_ROUTE_RESET_POSE_MISMATCH:{route.route_id}:{start_error_m:.9f}"
        )
    runtime = _autonomy_mobility_runtime(environment, specification.seed)
    gate = DeterministicNavigationGate(
        NavigationPolicyConfig(boundary_buffer_m=_ROUTE_BOUNDARY_BUFFER_M)
    )
    executor = GenesisNavigationMotionExecutor(
        environment=environment,
        site_offset=Point2D(x_m=0.0, y_m=0.0),
        control_steps=_ROUTE_CONTROL_STEPS,
        automatic_segment_reverse=True,
        curved_path_tracking=True,
        reverse_motion=route.mode
        in {AccessRouteMode.REVERSE_ONLY, AccessRouteMode.NO_TURNAROUND},
    )
    navigation = SiteNavigationWorkflow(
        runtime=runtime,
        geometry_provider=_CurrentSceneGeometryProvider(runtime, specification),
        gate=gate,
        localization=LocalizationEstimate(
            position=Point2D(
                x_m=initial.chassis_position_m[0],
                y_m=initial.chassis_position_m[1],
            ),
            confidence=1.0,
            observed_at_s=runtime.clock.now_s,
        ),
        motion_executor=executor,
    )
    approaches = {
        item.window_id: item.position for item in specification.approach_poses
    }
    reached_approaches: list[str] = []
    for index, point in enumerate(route.points[1:], start=1):
        if not navigation.navigate_to(
            WindowApproachPose(
                window_id=f"{route.route_id}:waypoint:{index}",
                position=point,
            )
        ):
            raise RuntimeError(f"M8_ROUTE_NAVIGATION_REJECTED:{route.route_id}:{index}")
        for window_id in route.approach_window_ids:
            approach = approaches[window_id]
            if (
                window_id not in reached_approaches
                and hypot(point.x_m - approach.x_m, point.y_m - approach.y_m)
                <= _APPROACH_MATCH_TOLERANCE_M
            ):
                reached_approaches.append(window_id)
    final = environment.observe()
    final_error_m = hypot(
        final.chassis_position_m[0] - specification.safe_completion_pose.x_m,
        final.chassis_position_m[1] - specification.safe_completion_pose.y_m,
    )
    contacted_wheels = tuple(
        sorted(sensor.value for sensor in executor.contacted_wheels)
    )
    if contacted_wheels != _WHEEL_CONTACT_IDS:
        raise RuntimeError(
            f"M8_ROUTE_WHEEL_SUPPORT_INCOMPLETE:{route.route_id}:{contacted_wheels}"
        )
    step_count = settlement_steps + executor.simulation_step_count
    return (
        M8RouteExecutionEvidence(
            route_id=route.route_id,
            expected_executable=True,
            route_mode=route.mode.value,
            route_reason=route.reason.value,
            status=M8RouteExecutionStatus.COMPLETED_SAFE_RETREAT,
            commanded_waypoint_count=len(route.points) - 1,
            reached_waypoint_count=len(route.points) - 1,
            required_approach_window_ids=route.approach_window_ids,
            reached_approach_window_ids=tuple(reached_approaches),
            safe_retreat_completed=final_error_m <= executor.position_tolerance_m,
            simulation_step_count=step_count,
            maximum_arrival_error_m=max(executor.arrival_errors_m, default=0.0),
            contacted_wheel_ids=contacted_wheels,
            chassis_contact_observed=executor.chassis_contact_observed,
            mobility_hold_recovery_count=executor.mobility_hold_recovery_count,
            initial_observation_digest=canonical_digest(initial),
            final_observation_digest=canonical_digest(final),
        ),
        final,
    )


def _autonomy_mobility_runtime(
    environment: GenesisEnvironment, seed: int
) -> RuntimeController:
    runtime = RuntimeController(
        environment=environment,
        clock=environment.clock,
        safety_inputs=SafetyInputs(observed_at_s=environment.clock.now_s),
    )
    runtime.record_run_seed(seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_workflow(WorkflowState.ASSISTED)
    runtime.select_control_source(CommandAuthority.AUTONOMY)
    return runtime


def _settle_stationary(
    environment: GenesisEnvironment, observation: SimulationObservation
) -> tuple[SimulationObservation, int]:
    steps = 0
    while (
        hypot(*observation.chassis_velocity[:2]) > _RESET_PLANAR_SPEED_LIMIT_MPS
        or hypot(*observation.chassis_velocity[3:]) > _RESET_ANGULAR_SPEED_LIMIT_RAD_S
    ):
        if steps >= _RESET_SETTLE_LIMIT_STEPS:
            raise RuntimeError("M8_ROUTE_RESET_DID_NOT_SETTLE")
        environment.step(_RESET_SETTLE_INCREMENT_STEPS)
        steps += _RESET_SETTLE_INCREMENT_STEPS
        observation = environment.observe()
    return observation, steps


def expected_wheel_contact_ids() -> tuple[str, ...]:
    """Expose the exact four-wheel support contract to focused tests."""
    return _WHEEL_CONTACT_IDS
