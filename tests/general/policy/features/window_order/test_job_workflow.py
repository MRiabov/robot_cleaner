"""Observable requirements for deterministic multi-window execution."""

import json
from pathlib import Path

import pytest

from robot_cleaner.policy.features.window_order.models import (
    CleaningJob,
    JobPane,
    JobWindow,
    PaneJobStatus,
)
from robot_cleaner.policy.features.window_order.sequencing import JobWorkflow
from robot_cleaner.runtime.models import EventName


def job() -> CleaningJob:
    panes = (
        JobPane(
            pane_id="pane.a",
            window_id="window.a",
            priority=2,
            travel_cost_m=3.0,
            mast_reposition_cost=2.0,
            estimated_execution_s=10.0,
            estimated_water_l=1.0,
            estimated_battery_wh=4.0,
        ),
        JobPane(
            pane_id="pane.b",
            window_id="window.a",
            priority=2,
            travel_cost_m=1.0,
            mast_reposition_cost=3.0,
            estimated_execution_s=12.0,
            estimated_water_l=1.2,
            estimated_battery_wh=5.0,
        ),
        JobPane(
            pane_id="pane.c",
            window_id="window.b",
            priority=1,
            travel_cost_m=1.0,
            mast_reposition_cost=1.0,
            estimated_execution_s=8.0,
            estimated_water_l=0.8,
            estimated_battery_wh=3.0,
        ),
        JobPane(
            pane_id="pane.d",
            window_id="window.c",
            priority=0,
            travel_cost_m=0.0,
            mast_reposition_cost=0.0,
            estimated_execution_s=9.0,
            estimated_water_l=1.0,
            estimated_battery_wh=4.0,
        ),
    )
    return CleaningJob(
        job_id="job.demo",
        windows=(
            JobWindow(window_id="window.a", pane_ids=("pane.a", "pane.b")),
            JobWindow(window_id="window.b", pane_ids=("pane.c",)),
            JobWindow(window_id="window.c", pane_ids=("pane.d",)),
        ),
        panes=panes,
    )


def test_the_start_skips_no_pane_and_the_order_is_deterministic() -> None:
    workflow = JobWorkflow(job())
    workflow.start(1.0)

    assert all(
        status is PaneJobStatus.PENDING for status in workflow.pane_statuses.values()
    )
    assert [event.event_name for event in workflow.event_log.events] == [
        EventName.JOB_STARTED
    ]
    selected = workflow.next_pane(2.0)
    assert selected is not None and selected.pane_id == "pane.b"
    workflow.persist_result("pane.b", PaneJobStatus.COMPLETE, 3.0, "PANE_COVERAGE_MET")
    selected = workflow.next_pane(4.0)
    assert selected is not None and selected.pane_id == "pane.a"
    workflow.persist_result("pane.a", PaneJobStatus.SECOND_PASS, 5.0, "VISUAL_REVIEW")
    selected = workflow.next_pane(6.0)
    assert selected is not None and selected.pane_id == "pane.c"
    workflow.persist_result("pane.c", PaneJobStatus.COMPLETE, 7.0, "PANE_COVERAGE_MET")
    selected = workflow.next_pane(8.0)
    assert selected is not None and selected.pane_id == "pane.d"
    workflow.persist_result("pane.d", PaneJobStatus.COMPLETE, 9.0, "PANE_COVERAGE_MET")
    selected = workflow.next_pane(10.0)
    assert selected is not None and selected.pane_id == "pane.a"


def test_replay_reconstructs_the_same_state_and_summary_artifact(
    tmp_path: Path,
) -> None:
    workflow = JobWorkflow(job())
    workflow.start(0.0)
    workflow.next_pane(1.0)
    workflow.persist_result("pane.b", PaneJobStatus.COMPLETE, 2.0, "PANE_COVERAGE_MET")
    workflow.next_pane(3.0)
    workflow.persist_result("pane.a", PaneJobStatus.MANUAL_CLEANED, 4.0, "OPERATOR")
    workflow.next_pane(5.0)
    workflow.persist_result("pane.c", PaneJobStatus.FAILED, 6.0, "ACTUATOR_LIMIT")

    replayed = JobWorkflow.episode_replay(job(), tuple(workflow.event_log.events))
    assert replayed.summary() == workflow.summary()
    assert [event.event_name for event in workflow.event_log.events][
        0
    ] is EventName.JOB_STARTED
    summary_path = tmp_path / "job-summary.json"
    workflow.write_summary(summary_path)
    assert '"failed_panes": 1' in summary_path.read_text(encoding="utf-8")


def test_window_status_and_summary_include_second_pass_skip_intervention_and_estimates() -> (
    None
):
    workflow = JobWorkflow(job())
    workflow.start(0.0)
    workflow.next_pane(1.0)
    workflow.persist_result("pane.b", PaneJobStatus.COMPLETE, 2.0, "PANE_COVERAGE_MET")
    workflow.next_pane(3.0)
    workflow.persist_result("pane.a", PaneJobStatus.SECOND_PASS, 4.0, "VISUAL_REVIEW")
    workflow.next_pane(5.0)
    workflow.persist_result("pane.c", PaneJobStatus.SKIPPED, 6.0, "STANCE_UNSUPPORTED")

    summary = workflow.summary()
    assert summary.skipped_panes == 1
    assert summary.second_pass_panes == 1
    assert summary.intervention_count == 1
    assert summary.window_statuses["window.a"] is PaneJobStatus.SECOND_PASS
    assert summary.estimated_runtime_s == 12.0


def test_job_writes_events_and_a_summary_that_replay_into_the_same_statuses(
    tmp_path: Path,
) -> None:
    """The job record is the event stream; replay rebuilds the statuses from it."""
    events_path = tmp_path / "job-events.jsonl"
    summary_path = tmp_path / "job-summary.json"
    workflow = JobWorkflow(job())
    simulation_time_s = 0.0
    workflow.start(simulation_time_s)
    while (pane := workflow.next_pane(simulation_time_s)) is not None:
        simulation_time_s += 1.0
        workflow.persist_result(
            pane.pane_id,
            PaneJobStatus.COMPLETE,
            simulation_time_s,
            "PANE_COVERAGE_MET",
        )

    workflow.event_log.write_jsonl(events_path)
    workflow.write_summary(summary_path)

    assert events_path.read_text(encoding="utf-8").count("job.pane_status") == 8
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["completed_panes"] == 4
    assert summary["skipped_panes"] == 0
    replay = JobWorkflow.episode_replay(job(), tuple(workflow.event_log.events))
    assert replay.pane_statuses == workflow.pane_statuses
    assert replay.summary() == workflow.summary()


def test_job_rejects_a_pane_belonging_to_multiple_windows() -> None:
    with pytest.raises(ValueError, match="more than one window"):
        CleaningJob(
            job_id="job.invalid",
            windows=(
                JobWindow(window_id="window.a", pane_ids=("pane.a", "pane.b")),
                JobWindow(window_id="window.b", pane_ids=("pane.a", "pane.c")),
                JobWindow(window_id="window.c", pane_ids=("pane.d",)),
            ),
            panes=job().panes,
        )


def test_unsafe_pane_skip_continues_the_remaining_job() -> None:
    workflow = JobWorkflow(job())
    workflow.start(0.0)
    selected = workflow.next_pane(1.0)

    assert selected is not None and selected.pane_id == "pane.b"
    workflow.persist_result(
        selected.pane_id,
        PaneJobStatus.SKIPPED,
        2.0,
        "SAFETY_GATE_REJECTED",
    )
    next_selected = workflow.next_pane(3.0)

    assert workflow.pane_statuses["pane.b"] is PaneJobStatus.SKIPPED
    assert next_selected is not None and next_selected.pane_id == "pane.a"
