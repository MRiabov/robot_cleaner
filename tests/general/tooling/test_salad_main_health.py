"""Main-health behavior for authoritative Salad CI."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from scripts.development.compute.contracts import MainHealthResult, MainHealthStatus
from scripts.development.compute.main_health import (
    aggregate_health_result,
    evaluate_watchdog,
    report_incident,
)
from scripts.development.compute.tier_result import failing_nodes

REVISION = "1" * 40
NOW = datetime(2026, 7, 19, 17, 17, tzinfo=UTC)


class FakeIssueClient:
    def __init__(self) -> None:
        self.issue: dict[str, object] | None = None
        self.comments: list[str] = []
        self.created_count = 0
        self.closed_count = 0

    def ensure_label(self, name: str, color: str, description: str) -> None:
        assert name == "ci-main-health"
        assert color and description

    def open_issues(self, label: str) -> tuple[dict[str, object], ...]:
        assert label == "ci-main-health"
        return (self.issue,) if self.issue is not None else ()

    def create_issue(self, **fields: object) -> dict[str, object]:
        self.created_count += 1
        assert fields["assignees"] == ("owner",)
        self.issue = {"number": 7, "body": fields["body"]}
        return self.issue

    def update_issue(
        self,
        issue_number: int,
        *,
        body: str | None = None,
        state: str | None = None,
    ) -> dict[str, object]:
        assert issue_number == 7
        assert self.issue is not None
        if body is not None:
            self.issue["body"] = body
        if state == "closed":
            self.closed_count += 1
            self.issue = None
        return {"number": 7}

    def comment_issue(self, issue_number: int, body: str) -> dict[str, object]:
        assert issue_number == 7
        self.comments.append(body)
        return {"id": len(self.comments)}


class FakeWatchdogClient:
    def __init__(
        self,
        runs: tuple[dict[str, object], ...],
        jobs: tuple[dict[str, object], ...] = (),
    ) -> None:
        self.runs = runs
        self.jobs = jobs

    def workflow_runs(
        self, workflow: str, *, branch: str, event: str
    ) -> tuple[dict[str, object], ...]:
        assert workflow == "main-health.yml"
        assert branch == "main"
        assert event == "schedule"
        return self.runs

    def workflow_jobs(self, run_id: int) -> tuple[dict[str, object], ...]:
        assert run_id == 42
        return self.jobs


def _result(
    signature: str | None,
    *,
    status: MainHealthStatus = MainHealthStatus.FAILURE,
    run_id: int = 42,
) -> MainHealthResult:
    green = status is MainHealthStatus.SUCCESS
    return MainHealthResult(
        schedule_window="2026-07-19T16:17+01:00",
        main_revision=REVISION,
        workflow_run_id=run_id,
        workflow_run_url=f"https://github.com/owner/repository/actions/runs/{run_id}",
        expected_tiers=(
            "quality",
            "general",
            "environment-generation",
            "genesis",
            "robotics",
        ),
        received_tiers=(
            "quality",
            "general",
            "environment-generation",
            "genesis",
            "robotics",
        )
        if green
        else ("quality", "general"),
        failing_jobs=() if green else ("genesis:failure",),
        started_at=NOW - timedelta(minutes=10),
        finished_at=NOW,
        failure_signature=signature,
        status=status,
    )


def test_aggregation_rejects_missing_or_failed_salad_tiers() -> None:
    run = {
        "id": 42,
        "head_sha": REVISION,
        "html_url": "https://github.com/owner/repository/actions/runs/42",
        "created_at": "2026-07-19T15:17:00Z",
        "run_started_at": "2026-07-19T15:18:00Z",
    }
    jobs = (
        {
            "name": "Execute on Salad",
            "steps": [
                {
                    "name": "Run static quality on Salad",
                    "status": "completed",
                    "conclusion": "success",
                },
                {
                    "name": "Run the general responsibility tier on Salad",
                    "status": "completed",
                    "conclusion": "failure",
                },
            ],
        },
    )

    health = aggregate_health_result(run=run, jobs=jobs, overall_result="failure")

    assert health.status is MainHealthStatus.FAILURE
    assert health.received_tiers == ("quality", "general")
    assert health.failing_jobs == (
        "environment-generation:missing",
        "general:failure",
        "genesis:missing",
        "robotics:missing",
    )
    assert health.failure_signature is not None


def test_aggregation_normalizes_manual_run_to_the_afternoon_window() -> None:
    run = {
        "id": 42,
        "head_sha": REVISION,
        "html_url": "https://github.com/owner/repository/actions/runs/42",
        "created_at": "2026-07-22T12:48:00Z",
        "run_started_at": "2026-07-22T12:48:00Z",
    }

    health = aggregate_health_result(run=run, jobs=(), overall_result="failure")

    assert health.schedule_window == "2026-07-22T16:17+01:00"


def test_incident_deduplicates_changes_reminds_and_closes_on_recovery() -> None:
    client = FakeIssueClient()
    first = _result("a" * 64)

    report_incident(client, first, notify_login="owner", now=NOW)  # type: ignore[arg-type]
    report_incident(  # type: ignore[arg-type]
        client, first, notify_login="owner", now=NOW + timedelta(hours=1)
    )
    assert client.created_count == 1
    assert client.comments == []

    changed = _result("b" * 64, run_id=43)
    report_incident(  # type: ignore[arg-type]
        client, changed, notify_login="owner", now=NOW + timedelta(hours=2)
    )
    assert "@owner failure changed" in client.comments[-1]

    report_incident(  # type: ignore[arg-type]
        client, changed, notify_login="owner", now=NOW + timedelta(hours=27)
    )
    assert "still red" in client.comments[-1]

    recovered = _result(None, status=MainHealthStatus.SUCCESS, run_id=44)
    report_incident(  # type: ignore[arg-type]
        client, recovered, notify_login="owner", now=NOW + timedelta(hours=28)
    )
    assert client.closed_count == 1
    assert "Recovered" in client.comments[-1]

    report_incident(  # type: ignore[arg-type]
        client, first, notify_login="owner", now=NOW + timedelta(hours=29)
    )
    assert client.created_count == 2


def test_watchdog_detects_absent_stuck_and_failed_reporter() -> None:
    absent = FakeWatchdogClient(())
    assert evaluate_watchdog(  # type: ignore[arg-type]
        absent, workflow="main-health.yml", now=NOW
    ) == (None, "scheduled-run-absent")

    base_run = {
        "id": 42,
        "created_at": "2026-07-19T15:18:00Z",
        "head_sha": REVISION,
        "status": "in_progress",
    }
    stuck = FakeWatchdogClient((base_run,))
    assert (
        evaluate_watchdog(  # type: ignore[arg-type]
            stuck, workflow="main-health.yml", now=NOW
        )[1]
        == "scheduled-run-stuck"
    )

    failed_reporter = FakeWatchdogClient(
        ({**base_run, "status": "completed"},),
        ({"name": "Report main health", "conclusion": "failure"},),
    )
    assert (
        evaluate_watchdog(  # type: ignore[arg-type]
            failed_reporter, workflow="main-health.yml", now=NOW
        )[1]
        == "reporter-missing-or-failed"
    )


def test_junit_conversion_records_failed_node_ids(tmp_path: Path) -> None:
    report = tmp_path / "junit.xml"
    report.write_text(
        '<testsuite><testcase classname="tests.test_ci" name="test_ok" />'
        '<testcase classname="tests.test_ci" name="test_bad"><failure />'
        "</testcase></testsuite>",
        encoding="utf-8",
    )

    assert failing_nodes((report,)) == ("tests/test_ci.py::test_bad",)
