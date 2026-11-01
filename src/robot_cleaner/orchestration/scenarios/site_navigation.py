"""Fixed-seed M7 multi-window navigation evidence without a simulator import."""

from dataclasses import dataclass
from math import atan2, pi

from robot_cleaner.policy.features.navigation.authorization import (
    FixedRuleNavigationGate,
    JobSiteNavigationWorkflow,
    OracleTruthJobSiteGeometrySource,
)
from robot_cleaner.policy.features.navigation.models import (
    JobSiteGeometry,
    LocalizationEstimate,
    NavigationPolicyConfiguration,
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
    ActuatorCommandAuthority,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeSimulatorBackend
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
class JobSiteNavigationScenarioRun:
    """Separated navigation and job event streams and the final job result."""

    navigation_events_jsonl: str
    job_events_jsonl: str
    summary: JobSummary
    visited_windows: tuple[str, ...]
    final_position: Point2D


@dataclass(frozen=True)
class CurrentOracleTruthJobSiteGeometrySource:
    runtime: RuntimeController

    def job_site_geometry(self) -> JobSiteGeometry:
        return _scenario_geometry(self.runtime.clock.now_s)


def run_job_site_navigation_scenario(seed: int = 23) -> JobSiteNavigationScenarioRun:
    """Visit two window approaches, finish their panes, and park inside the job job_site."""
    if seed < 0:
        raise ValueError("simulation seed must be non-negative")
    clock = FakeSimulationClock()
    simulator_backend = FakeSimulatorBackend(
        clock=clock, seed=seed, actuator_command_duration_s=0.05
    )
    runtime = RuntimeController(
        simulator_backend=simulator_backend,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    runtime.persist_run_seed(seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_workflow(WorkflowState.ASSISTED)
    runtime.select_control_source(ActuatorCommandAuthority.AUTONOMY)

    policy = NavigationPolicyConfiguration()
    geometry = _scenario_geometry(clock.now_s)
    navigation = JobSiteNavigationWorkflow(
        runtime=runtime,
        job_site_geometry_source=OracleTruthJobSiteGeometrySource(geometry),
        gate=FixedRuleNavigationGate(policy),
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
    if not navigation.navigate_to_safe_job_completion_pose():
        raise RuntimeError(
            "safe job completion pose was rejected by the M7 navigation gate"
        )
    return JobSiteNavigationScenarioRun(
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


def _scenario_geometry(now_s: float) -> JobSiteGeometry:
    return JobSiteGeometry(
        geometry_revision="job-site-navigation-oracle-truth-v1",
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
        safe_job_completion_pose=Point2D(x_m=1.0, y_m=1.0),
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
        raise RuntimeError("NAVIGATION_SAFETY_INPUTS_MISSING")
    runtime.update_safety_inputs(
        inputs.model_copy(update={"observed_at_s": runtime.clock.now_s})
    )


def _scenario_job() -> CleaningJob:
    return CleaningJob(
        job_id="job-site-navigation-demo",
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
