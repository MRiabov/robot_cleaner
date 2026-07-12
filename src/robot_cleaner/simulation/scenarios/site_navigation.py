"""Fixed-seed M7 multi-window navigation evidence without Genesis policy imports."""

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from robot_cleaner.domain.commands import CommandAuthority
from robot_cleaner.domain.job import (
    CleaningJob,
    JobPane,
    JobSummary,
    JobWindow,
    PaneJobStatus,
)
from robot_cleaner.domain.navigation import (
    LocalizationEstimate,
    NavigationPolicyConfig,
    Point2D,
    Polygon2D,
    SiteGeometry,
    WindowApproachPose,
)
from robot_cleaner.domain.observations import SafetyInputs
from robot_cleaner.domain.state import WorkflowState
from robot_cleaner.policy.job import JobWorkflow
from robot_cleaner.policy.navigation import (
    DeterministicNavigationGate,
    DeterministicOracleSiteGeometryProvider,
    SiteNavigationWorkflow,
)
from robot_cleaner.runtime.controller import RuntimeController
from robot_cleaner.simulation.clock import FakeSimulationClock
from robot_cleaner.simulation.fake import FakeEnvironment


class SiteNavigationScenarioManifest(BaseModel):
    """Reproducibility metadata for the deterministic M7 acceptance scenario."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scenario_id: str = "site-navigation-two-window-v1"
    seed: int
    geometry_revision: str
    policy: NavigationPolicyConfig


@dataclass(frozen=True)
class SiteNavigationScenarioRun:
    """Separated navigation/job event streams and final job evidence."""

    manifest: SiteNavigationScenarioManifest
    navigation_events_jsonl: str
    job_events_jsonl: str
    summary: JobSummary
    visited_windows: tuple[str, ...]
    final_position: Point2D


def run_site_navigation_scenario(seed: int = 23) -> SiteNavigationScenarioRun:
    """Visit two window approaches, finish their panes, and park inside the site."""
    if seed < 0:
        raise ValueError("simulation seed must be non-negative")
    clock = FakeSimulationClock()
    environment = FakeEnvironment(clock=clock, seed=seed, command_duration_s=0.05)
    runtime = RuntimeController(
        environment=environment,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    runtime.record_run_seed(seed)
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
    approaches = {
        "window.west": WindowApproachPose(
            window_id="window.west", position=Point2D(x_m=3.0, y_m=2.0)
        ),
        "window.east": WindowApproachPose(
            window_id="window.east", position=Point2D(x_m=8.0, y_m=2.0)
        ),
    }
    while (pane := job.next_pane(clock.now_s)) is not None:
        if not navigation.navigate_to(approaches[pane.window_id]):
            job.record_result(
                pane.pane_id,
                PaneJobStatus.SKIPPED,
                clock.now_s,
                "NAVIGATION_GATE_REJECTED",
            )
            break
        job.record_result(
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
        manifest=SiteNavigationScenarioManifest(
            seed=seed,
            geometry_revision=geometry.geometry_revision,
            policy=policy,
        ),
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
