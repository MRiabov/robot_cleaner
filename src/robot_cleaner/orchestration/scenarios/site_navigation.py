"""Fixed-seed M7 multi-window navigation evidence without Genesis policy imports."""

from collections.abc import Callable
from dataclasses import dataclass, field
from math import atan2, hypot, pi

from pydantic import BaseModel, ConfigDict

from robot_cleaner.policy.features.navigation.authorization import (
    DeterministicNavigationGate,
    DeterministicOracleSiteGeometryProvider,
    NavigationRuntimePort,
    SiteNavigationWorkflow,
)
from robot_cleaner.policy.features.navigation.models import (
    LocalizationEstimate,
    NavigationPolicyConfig,
    SiteGeometry,
    Trajectory2D,
    WindowApproachPose,
)
from robot_cleaner.policy.features.window_order.models import (
    CleaningJob,
    JobPane,
    JobSummary,
    JobWindow,
    PaneJobStatus,
)
from robot_cleaner.policy.features.window_order.sequencing import JobWorkflow
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    CommandAuthority,
    DriveVelocityCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    CommandResultStatus,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D
from robot_cleaner.simulation.genesis.runtime.adapter import GenesisEnvironment
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeEnvironment
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock
from robot_cleaner.simulation.models import SensorId

_M7_PHYSICS_SEED = 41
_WHEEL_CONTACT_SENSORS = (
    SensorId.WHEEL_FRONT_LEFT_CONTACT,
    SensorId.WHEEL_REAR_LEFT_CONTACT,
    SensorId.WHEEL_FRONT_RIGHT_CONTACT,
    SensorId.WHEEL_REAR_RIGHT_CONTACT,
)


@dataclass(frozen=True)
class SiteNavigationScenarioRun:
    """Separated navigation and job event streams and the final job result."""

    navigation_events_jsonl: str
    job_events_jsonl: str
    summary: JobSummary
    visited_windows: tuple[str, ...]
    final_position: Point2D
    motion_evidence: "SiteNavigationMotionEvidence | None" = None


class SiteNavigationMotionEvidence(BaseModel):
    """Measured wheel/contact evidence retained by the Genesis R6 episode."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    drive_controller_revision: str
    physics_seed: int
    control_samples: int
    contacted_wheels: tuple[SensorId, ...]
    chassis_contact_observed: bool
    maximum_arrival_error_m: float


@dataclass
class GenesisNavigationMotionExecutor:
    """Follow authorized segments using wheel targets and measured body pose."""

    simulator_backend: GenesisEnvironment
    site_offset: Point2D
    position_tolerance_m: float = 0.08
    control_steps: int = 200
    maximum_cycles: int = 60
    control_samples: int = 0
    contacted_wheels: set[SensorId] = field(default_factory=set)
    chassis_contact_observed: bool = False
    arrival_errors_m: list[float] = field(default_factory=list)

    def move_to(
        self,
        *,
        runtime: NavigationRuntimePort,
        localization: LocalizationEstimate,
        target: WindowApproachPose,
        site: SiteGeometry,
        gate: DeterministicNavigationGate,
        authority: CommandAuthority,
        next_sequence_id: Callable[[], int],
    ) -> LocalizationEstimate | None:
        del localization
        if not isinstance(runtime, RuntimeController):
            raise TypeError("GENESIS_NAVIGATION_RUNTIME_NOT_CONTROLLER")
        last_command: tuple[float, float] | None = None
        last_measured: LocalizationEstimate | None = None
        last_distance_m: float | None = None
        for _ in range(self.maximum_cycles):
            observation = self.simulator_backend.observe()
            measured = self._localization(observation.chassis_position_m, runtime)
            dx = target.position.x_m - measured.position.x_m
            dy = target.position.y_m - measured.position.y_m
            distance = hypot(dx, dy)
            last_measured = measured
            last_distance_m = distance
            stop_trigger_m = max(0.01, self.position_tolerance_m - 0.04)
            if distance <= stop_trigger_m:
                break
            refreshed_site = site.model_copy(
                update={"observed_at_s": runtime.clock.now_s}
            )
            decision = gate.authorize(
                trajectory=Trajectory2D(points=(measured.position, target.position)),
                target=target,
                site=refreshed_site,
                localization=measured,
                simulation_time_s=runtime.clock.now_s,
            )
            if not decision.authorized:
                raise RuntimeError(
                    f"GENESIS_NAVIGATION_REVALIDATION_REJECTED:{decision.reason}"
                )
            yaw = _yaw(observation.chassis_quaternion_wxyz)
            heading_error = _wrap_angle(atan2(dy, dx) - yaw)
            heading_aligned = abs(heading_error) < 0.05
            angular = (
                0.0 if heading_aligned else max(-0.30, min(0.30, 1.5 * heading_error))
            )
            # Rotate before translating so the measured chassis cannot cut outside
            # the already-authorized straight segment while acquiring its heading.
            linear = 0.20 if heading_aligned else 0.0
            step_count = (
                self.control_steps if heading_aligned else min(self.control_steps, 50)
            )
            if heading_aligned:
                estimated_steps = int(
                    max(
                        1.0,
                        (distance - stop_trigger_m)
                        / linear
                        / self.simulator_backend.time_step_s,
                    )
                )
                step_count = min(step_count, estimated_steps)
            if last_command is None or (
                abs(linear - last_command[0]) >= 0.02
                or abs(angular - last_command[1]) >= 0.03
            ):
                result = runtime.execute_drive(
                    DriveVelocityCommand(
                        sequence_id=next_sequence_id(),
                        issued_at_s=runtime.clock.now_s,
                        authority=authority,
                        linear_velocity_mps=linear,
                        angular_velocity_radps=angular,
                    )
                )
                if isinstance(result, CommandRejectionReason) or (
                    result.status is not CommandResultStatus.SUCCEEDED
                ):
                    detail = (
                        self.simulator_backend.faults[-1].detail
                        if self.simulator_backend.faults
                        else str(result)
                    )
                    raise RuntimeError(f"GENESIS_NAVIGATION_COMMAND_REJECTED:{detail}")
                last_command = (linear, angular)
                remaining_steps = step_count - 1
            else:
                remaining_steps = step_count
            if remaining_steps > 0:
                self.simulator_backend.step(remaining_steps)
            _refresh_safety_inputs(runtime)
            self._capture_contacts(self.simulator_backend.observe().contacts)
            self.control_samples += 1
        else:
            raise RuntimeError(
                "GENESIS_NAVIGATION_TARGET_TIMEOUT:"
                f"target={target.position}:"
                f"measured={None if last_measured is None else last_measured.position}:"
                f"distance={last_distance_m}:"
                f"wheel_targets={self.simulator_backend.desired_wheel_targets_rad_s}"
            )
        stop = runtime.execute_drive(
            DriveVelocityCommand(
                sequence_id=next_sequence_id(),
                issued_at_s=runtime.clock.now_s,
                authority=authority,
                linear_velocity_mps=0.0,
                angular_velocity_radps=0.0,
            )
        )
        if isinstance(stop, CommandRejectionReason) or (
            stop.status is not CommandResultStatus.SUCCEEDED
        ):
            raise RuntimeError(f"GENESIS_NAVIGATION_STOP_REJECTED:{stop}")
        self.simulator_backend.step(100)
        _refresh_safety_inputs(runtime)
        observation = self.simulator_backend.observe()
        self._capture_contacts(observation.contacts)
        measured = self._localization(observation.chassis_position_m, runtime)
        error = hypot(
            target.position.x_m - measured.position.x_m,
            target.position.y_m - measured.position.y_m,
        )
        self.arrival_errors_m.append(error)
        if error > self.position_tolerance_m:
            raise RuntimeError(
                "GENESIS_NAVIGATION_SETTLED_OUTSIDE_TOLERANCE:"
                f"target={target.position}:measured={measured.position}:error={error}"
            )
        return measured

    def _localization(
        self,
        chassis_position_m: tuple[float, float, float],
        runtime: NavigationRuntimePort,
    ) -> LocalizationEstimate:
        return LocalizationEstimate(
            position=Point2D(
                x_m=self.site_offset.x_m + chassis_position_m[0],
                y_m=self.site_offset.y_m + chassis_position_m[1],
            ),
            confidence=1.0,
            observed_at_s=runtime.clock.now_s,
        )

    def _capture_contacts(self, contacts: dict[SensorId, bool]) -> None:
        self.contacted_wheels.update(
            sensor for sensor in _WHEEL_CONTACT_SENSORS if contacts[sensor]
        )
        self.chassis_contact_observed |= contacts[SensorId.CHASSIS_CONTACT]


@dataclass(frozen=True)
class CurrentOracleSiteGeometryProvider:
    runtime: RuntimeController

    def site_geometry(self) -> SiteGeometry:
        return _scenario_geometry(self.runtime.clock.now_s)


def run_site_navigation_scenario(seed: int = 23) -> SiteNavigationScenarioRun:
    """Visit two window approaches, finish their panes, and park inside the site."""
    if seed < 0:
        raise ValueError("simulation seed must be non-negative")
    clock = FakeSimulationClock()
    environment = FakeEnvironment(clock=clock, seed=seed, command_duration_s=0.05)
    runtime = RuntimeController(
        simulator_backend=environment,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    runtime.persist_run_seed(seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_workflow(WorkflowState.ASSISTED)
    runtime.select_control_source(CommandAuthority.AUTONOMY)

    policy = NavigationPolicyConfig()
    geometry = _scenario_geometry(clock.now_s)
    navigation = SiteNavigationWorkflow(
        runtime=runtime,
        geometry_provider=DeterministicOracleSiteGeometryProvider(geometry),
        gate=DeterministicNavigationGate(policy),
        localization=LocalizationEstimate(
            position=Point2D(x_m=1.0, y_m=2.0),
            confidence=1.0,
            observed_at_s=clock.now_s,
        ),
    )
    job = JobWorkflow(_scenario_job())
    job.start(clock.now_s)
    approaches = _approach_poses()
    while (pane := job.next_pane(clock.now_s)) is not None:
        if not navigation.navigate_to(approaches[pane.window_id]):
            job.persist_result(
                pane.pane_id,
                PaneJobStatus.SKIPPED,
                clock.now_s,
                "NAVIGATION_GATE_REJECTED",
            )
            break
        job.persist_result(
            pane.pane_id,
            PaneJobStatus.COMPLETE,
            clock.now_s,
            "NAVIGATED_AND_CLEANED",
        )
    if not navigation.navigate_to_safe_completion_pose():
        raise RuntimeError(
            "safe completion pose was rejected by the M7 navigation gate"
        )
    return SiteNavigationScenarioRun(
        navigation_events_jsonl="".join(
            event.model_dump_json() + "\n" for event in runtime.event_log.events
        ),
        job_events_jsonl="".join(
            event.model_dump_json() + "\n" for event in job.event_log.events
        ),
        summary=job.summary(),
        visited_windows=tuple(navigation.visited_windows),
        final_position=navigation.localization.position,
    )


def run_site_navigation_genesis_scenario(
    seed: int = 23,
) -> SiteNavigationScenarioRun:
    """Visit both approaches using the accepted seed-41 Genesis drivetrain."""
    if seed < 0:
        raise ValueError("simulation seed must be non-negative")
    environment = GenesisEnvironment(
        seed=_M7_PHYSICS_SEED,
        execution_profile=GenesisExecutionProfile.PRODUCTION,
    )
    try:
        initial = environment.reset(_M7_PHYSICS_SEED)
        runtime = RuntimeController(
            simulator_backend=environment,
            clock=environment.clock,
            safety_inputs=SafetyInputs(observed_at_s=environment.clock.now_s),
        )
        runtime.persist_run_seed(seed)
        runtime.boot_complete()
        runtime.enable_manual()
        runtime.enter_mobility()
        runtime.transition_workflow(WorkflowState.ASSISTED)
        runtime.select_control_source(CommandAuthority.AUTONOMY)
        site_offset = Point2D(
            x_m=1.0 - initial.chassis_position_m[0],
            y_m=2.0 - initial.chassis_position_m[1],
        )
        executor = GenesisNavigationMotionExecutor(environment, site_offset)
        policy = NavigationPolicyConfig()
        geometry_provider = CurrentOracleSiteGeometryProvider(runtime)
        navigation = SiteNavigationWorkflow(
            runtime=runtime,
            geometry_provider=geometry_provider,
            gate=DeterministicNavigationGate(policy),
            localization=LocalizationEstimate(
                position=Point2D(x_m=1.0, y_m=2.0),
                confidence=1.0,
                observed_at_s=runtime.clock.now_s,
            ),
            motion_executor=executor,
        )
        job = JobWorkflow(_scenario_job())
        job.start(runtime.clock.now_s)
        approaches = _approach_poses()
        while (pane := job.next_pane(runtime.clock.now_s)) is not None:
            if not navigation.navigate_to(approaches[pane.window_id]):
                raise RuntimeError(f"GENESIS_NAVIGATION_FAILED:{pane.window_id}")
            job.persist_result(
                pane.pane_id,
                PaneJobStatus.COMPLETE,
                runtime.clock.now_s,
                "MEASURED_GENESIS_NAVIGATION_AND_CLEANING",
            )
        if not navigation.navigate_to_safe_completion_pose():
            raise RuntimeError("GENESIS_SAFE_COMPLETION_FAILED")
        if executor.contacted_wheels != set(_WHEEL_CONTACT_SENSORS):
            raise RuntimeError("GENESIS_NAVIGATION_WHEEL_CONTACT_INCOMPLETE")
        if executor.chassis_contact_observed:
            raise RuntimeError("GENESIS_NAVIGATION_CHASSIS_CONTACT")
        return SiteNavigationScenarioRun(
            navigation_events_jsonl="".join(
                event.model_dump_json() + "\n" for event in runtime.event_log.events
            ),
            job_events_jsonl="".join(
                event.model_dump_json() + "\n" for event in job.event_log.events
            ),
            summary=job.summary(),
            visited_windows=tuple(navigation.visited_windows),
            final_position=navigation.localization.position,
            motion_evidence=SiteNavigationMotionEvidence(
                drive_controller_revision=environment.drive_controller_revision,
                physics_seed=_M7_PHYSICS_SEED,
                control_samples=executor.control_samples,
                contacted_wheels=tuple(
                    sensor
                    for sensor in _WHEEL_CONTACT_SENSORS
                    if sensor in executor.contacted_wheels
                ),
                chassis_contact_observed=executor.chassis_contact_observed,
                maximum_arrival_error_m=max(executor.arrival_errors_m),
            ),
        )
    finally:
        environment.close()


def _scenario_geometry(now_s: float) -> SiteGeometry:
    return SiteGeometry(
        geometry_revision="site-navigation-oracle-v1",
        stay_region=Polygon2D(
            vertices=(
                Point2D(x_m=0.0, y_m=0.0),
                Point2D(x_m=10.0, y_m=0.0),
                Point2D(x_m=10.0, y_m=6.0),
                Point2D(x_m=0.0, y_m=6.0),
            )
        ),
        no_go_regions=(
            Polygon2D(
                vertices=(
                    Point2D(x_m=4.0, y_m=4.0),
                    Point2D(x_m=6.0, y_m=4.0),
                    Point2D(x_m=6.0, y_m=5.0),
                    Point2D(x_m=4.0, y_m=5.0),
                )
            ),
        ),
        safe_completion_pose=Point2D(x_m=1.0, y_m=1.0),
        semantic_confidence=1.0,
        observed_at_s=now_s,
    )


def _approach_poses() -> dict[str, WindowApproachPose]:
    return {
        "window.west": WindowApproachPose(
            window_id="window.west", position=Point2D(x_m=3.0, y_m=2.0)
        ),
        "window.east": WindowApproachPose(
            window_id="window.east", position=Point2D(x_m=8.0, y_m=2.0)
        ),
    }


def _yaw(quaternion_wxyz: tuple[float, float, float, float]) -> float:
    w, x, y, z = quaternion_wxyz
    return atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def _wrap_angle(angle: float) -> float:
    return (angle + pi) % (2.0 * pi) - pi


def _refresh_safety_inputs(runtime: RuntimeController) -> None:
    inputs = runtime.safety_inputs
    if inputs is None:
        raise RuntimeError("GENESIS_NAVIGATION_SAFETY_INPUTS_MISSING")
    runtime.update_safety_inputs(
        inputs.model_copy(update={"observed_at_s": runtime.clock.now_s})
    )


def _scenario_job() -> CleaningJob:
    return CleaningJob(
        job_id="site-navigation-demo",
        windows=(
            JobWindow(window_id="window.west", pane_ids=("pane.west",)),
            JobWindow(window_id="window.east", pane_ids=("pane.east",)),
        ),
        panes=(
            JobPane(
                pane_id="pane.west",
                window_id="window.west",
                reachable=True,
                priority=2,
                travel_cost_m=2.0,
                mast_reposition_cost=1.0,
                estimated_execution_s=18.0,
                estimated_water_l=0.8,
                estimated_battery_wh=6.0,
            ),
            JobPane(
                pane_id="pane.east",
                window_id="window.east",
                reachable=True,
                priority=1,
                travel_cost_m=5.0,
                mast_reposition_cost=1.0,
                estimated_execution_s=16.0,
                estimated_water_l=0.7,
                estimated_battery_wh=5.0,
            ),
        ),
    )
