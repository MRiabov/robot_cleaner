"""Observable M7 acceptance tests for site-bounded autonomous navigation."""

from pathlib import Path

from typer.testing import CliRunner

from robot_cleaner.orchestration.cli.main import app
from robot_cleaner.orchestration.scenarios.site_navigation import (
    run_job_site_navigation_scenario,
)
from robot_cleaner.policy.features.navigation.authorization import (
    FixedRuleNavigationGate,
    JobSiteNavigationWorkflow,
    OracleTruthJobSiteGeometrySource,
)
from robot_cleaner.policy.features.navigation.models import (
    JobSiteGeometry,
    LocalizationEstimate,
    NavigationPolicyConfiguration,
    NavigationRejectionReason,
    WindowApproachPose,
)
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
from robot_cleaner.runtime.models import EventName
from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeSimulatorBackend
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock


def rectangle(left: float, bottom: float, right: float, top: float) -> Polygon2D:
    return Polygon2D(
        vertices=(
            Point2D(x_m=left, y_m=bottom),
            Point2D(x_m=right, y_m=bottom),
            Point2D(x_m=right, y_m=top),
            Point2D(x_m=left, y_m=top),
        )
    )


def job_site(now_s: float = 0.0) -> JobSiteGeometry:
    return JobSiteGeometry(
        geometry_revision="test-site-v1",
        stay_region=rectangle(0.0, 0.0, 10.0, 6.0),
        no_go_regions=(rectangle(4.0, 2.0, 6.0, 4.0),),
        safe_job_completion_pose=Point2D(x_m=1.0, y_m=1.0),
        semantic_confidence=1.0,
        observed_at_s=now_s,
    )


def navigation(
    *,
    authority: ActuatorCommandAuthority = ActuatorCommandAuthority.AUTONOMY,
    localization: LocalizationEstimate | None = None,
    geometry: JobSiteGeometry | None = None,
) -> tuple[
    JobSiteNavigationWorkflow,
    RuntimeController,
    FakeSimulatorBackend,
    FakeSimulationClock,
]:
    clock = FakeSimulationClock()
    simulator_backend = FakeSimulatorBackend(
        clock=clock, actuator_command_duration_s=0.05
    )
    runtime = RuntimeController(
        simulator_backend=simulator_backend,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_workflow(WorkflowState.ASSISTED)
    if authority is ActuatorCommandAuthority.REMOTE:
        runtime.enable_remote_control()
    runtime.select_control_source(authority)
    return (
        JobSiteNavigationWorkflow(
            runtime=runtime,
            job_site_geometry_source=OracleTruthJobSiteGeometrySource(
                geometry or job_site()
            ),
            gate=FixedRuleNavigationGate(NavigationPolicyConfiguration()),
            localization=localization
            or LocalizationEstimate(
                position=Point2D(x_m=1.0, y_m=1.0),
                confidence=1.0,
                observed_at_s=clock.now_s,
            ),
        ),
        runtime,
        simulator_backend,
        clock,
    )


def test_autonomy_visits_an_in_region_window_approach_and_stops() -> None:
    workflow, runtime, simulator_backend, _ = navigation()

    accepted = workflow.navigate_to(
        WindowApproachPose(window_id="window.west", position=Point2D(x_m=3.0, y_m=1.0))
    )

    assert accepted
    assert workflow.localization.position == Point2D(x_m=3.0, y_m=1.0)
    assert workflow.visited_windows == ["window.west"]
    assert [
        actuator_command.linear_velocity_mps
        for actuator_command in simulator_backend.received_commands
    ] == [
        0.2,
        0.0,
    ]
    assert runtime.event_log.events[-1].event_name is EventName.NAVIGATION_ARRIVED


def test_autonomous_and_remote_trajectories_cannot_cross_no_go_region() -> None:
    for authority in (
        ActuatorCommandAuthority.AUTONOMY,
        ActuatorCommandAuthority.REMOTE,
    ):
        workflow, runtime, simulator_backend, _ = navigation(authority=authority)

        accepted = workflow.navigate_to(
            WindowApproachPose(
                window_id="window.blocked", position=Point2D(x_m=8.0, y_m=3.0)
            ),
            authority,
        )

        assert not accepted
        assert workflow.last_decision is not None
        assert workflow.last_decision.reason is NavigationRejectionReason.NO_GO_REGION
        assert simulator_backend.received_commands == []
        assert runtime.workflow_state is WorkflowState.PAUSED
        assert workflow.localization.position == Point2D(x_m=1.0, y_m=1.0)


def test_low_confidence_stale_localization_and_boundary_buffer_fail_closed() -> None:
    low_confidence = LocalizationEstimate(
        position=Point2D(x_m=1.0, y_m=1.0), confidence=0.79, observed_at_s=0.0
    )
    workflow, _, simulator_backend, _ = navigation(localization=low_confidence)
    assert not workflow.navigate_to(
        WindowApproachPose(window_id="window.west", position=Point2D(x_m=3.0, y_m=1.0))
    )
    assert workflow.last_decision is not None
    assert (
        workflow.last_decision.reason
        is NavigationRejectionReason.LOCALIZATION_CONFIDENCE_LOW
    )
    assert simulator_backend.received_commands == []

    low_semantic_geometry = job_site().model_copy(update={"semantic_confidence": 0.79})
    workflow, _, _, _ = navigation(geometry=low_semantic_geometry)
    assert not workflow.navigate_to(
        WindowApproachPose(window_id="window.west", position=Point2D(x_m=3.0, y_m=1.0))
    )
    assert workflow.last_decision is not None
    assert (
        workflow.last_decision.reason
        is NavigationRejectionReason.SEMANTIC_CONFIDENCE_LOW
    )

    workflow, _, _, clock = navigation()
    clock.advance(0.6)
    assert not workflow.navigate_to(
        WindowApproachPose(window_id="window.west", position=Point2D(x_m=3.0, y_m=1.0))
    )
    assert workflow.last_decision is not None
    assert (
        workflow.last_decision.reason
        is NavigationRejectionReason.SEMANTIC_GEOMETRY_STALE
    )

    workflow, _, _, clock = navigation(geometry=job_site(now_s=0.6))
    clock.advance(0.6)
    assert not workflow.navigate_to(
        WindowApproachPose(window_id="window.west", position=Point2D(x_m=3.0, y_m=1.0))
    )
    assert workflow.last_decision is not None
    assert workflow.last_decision.reason is NavigationRejectionReason.LOCALIZATION_STALE

    workflow, _, _, _ = navigation()
    assert not workflow.navigate_to(
        WindowApproachPose(
            window_id="window.boundary", position=Point2D(x_m=0.2, y_m=1.0)
        )
    )
    assert workflow.last_decision is not None
    assert (
        workflow.last_decision.reason is NavigationRejectionReason.JOB_SITE_EDGE_BUFFER
    )

    workflow, _, _, _ = navigation()
    assert not workflow.navigate_to(
        WindowApproachPose(
            window_id="window.other-frame",
            position=Point2D(x_m=3.0, y_m=1.0),
            frame_id="job_site.other",
        )
    )
    assert workflow.last_decision is not None
    assert workflow.last_decision.reason is NavigationRejectionReason.FRAME_MISMATCH


def test_completion_fault_and_connectivity_loss_never_create_an_exit_trajectory() -> (
    None
):
    workflow, runtime, simulator_backend, _ = navigation(
        localization=LocalizationEstimate(
            position=Point2D(x_m=3.0, y_m=1.0),
            confidence=1.0,
            observed_at_s=0.0,
        )
    )
    assert workflow.navigate_to_safe_job_completion_pose()
    safe_position = workflow.localization.position

    workflow.stop_for_fault_or_connectivity_loss("CONNECTIVITY_LOSS")
    assert runtime.workflow_state is WorkflowState.PAUSED
    assert workflow.localization.position == safe_position

    assert not workflow.navigate_to(
        WindowApproachPose(
            window_id="outside-site", position=Point2D(x_m=11.0, y_m=1.0)
        )
    )
    assert workflow.localization.position == safe_position
    assert [
        actuator_command.linear_velocity_mps
        for actuator_command in simulator_backend.received_commands
    ] == [
        0.2,
        0.0,
    ]


def test_two_window_scenario_completes_panes_and_writes_reproducible_evidence(
    tmp_path: Path,
) -> None:
    run = run_job_site_navigation_scenario(seed=23)

    assert run.visited_windows == ("window.west", "window.east", "job-completion")
    assert run.summary.completed_panes == 2
    assert run.final_position == Point2D(x_m=1.0, y_m=1.0)
    assert '"navigation.arrived"' in run.navigation_events_jsonl
    assert '"job.pane_status"' in run.job_events_jsonl

    result = CliRunner().invoke(
        app,
        [
            "--logs-dir",
            str(tmp_path / "logs"),
            "job-site-navigation-demo",
            "--seed",
            "23",
            "--output-dir",
            str(tmp_path / "artifacts"),
        ],
    )
    assert result.exit_code == 0, result.output
    assert (tmp_path / "artifacts" / "job-site-navigation-events.jsonl").is_file()
    assert (tmp_path / "artifacts" / "job-site-navigation-job-events.jsonl").is_file()
    assert '"completed_panes": 2' in (
        tmp_path / "artifacts" / "job-site-navigation-summary.json"
    ).read_text(encoding="utf-8")
