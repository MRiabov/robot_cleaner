"""Aggregate authoritative main CI and maintain one deduplicated incident issue."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from zoneinfo import ZoneInfo

from scripts.development.compute.contracts import (
    MainHealthIncident,
    MainHealthResult,
    MainHealthStatus,
)
from scripts.development.compute.github_api import GitHubClient

HEALTH_LABEL = "ci-main-health"
EXPECTED_TIERS = tuple(
    "quality general environment-generation genesis robotics".split()
)
TIER_STEP_NAMES = {
    "quality": "Run static quality on Salad",
    "general": "Run the general responsibility tier on Salad",
    "environment-generation": "Run environment generation on Salad",
    "genesis": "Run genesis tests on Salad",
    "robotics": "Run robotics tests on Salad",
}
_STATE_PREFIX = "<!-- main-health-incident:"
_DUBLIN = ZoneInfo("Europe/Dublin")


def aggregate_health_result(
    *,
    run: dict[str, object],
    jobs: tuple[dict[str, object], ...],
    overall_result: str,
) -> MainHealthResult:
    """Turn every terminal, missing, or failed tier into one strict result."""
    started_at = _parse_time(str(run["run_started_at"] or run["created_at"]))
    finished_at = datetime.now(tz=UTC)
    received: list[str] = []
    failing_jobs: list[str] = []
    failing_nodes: list[str] = []
    steps = tuple(
        step
        for job in jobs
        for step in cast(list[dict[str, object]], job.get("steps", []))
    )
    for tier, expected_name in TIER_STEP_NAMES.items():
        matches = [item for item in steps if expected_name == str(item.get("name", ""))]
        if not matches:
            failing_jobs.append(f"{tier}:missing")
            continue
        if all(step.get("status") == "completed" for step in matches):
            received.append(tier)
        conclusions = {str(step.get("conclusion") or "missing") for step in matches}
        for conclusion in sorted(conclusions - {"success"}):
            failing_jobs.append(f"{tier}:{conclusion}")
    for result_path in _tier_result_paths():
        payload = json.loads(result_path.read_text(encoding="utf-8"))
        failing_nodes.extend(str(item) for item in payload.get("failing_nodes", ()))
    green = (
        overall_result == "success"
        and set(received) == set(EXPECTED_TIERS)
        and not failing_jobs
    )
    status = MainHealthStatus.SUCCESS if green else _failure_status(overall_result)
    signature = None
    if not green:
        signature = _signature(status, failing_jobs, failing_nodes)
    local_start = started_at.astimezone(_DUBLIN)
    target_hour = 4 if local_start.hour < 12 else 16
    return MainHealthResult(
        schedule_window=local_start.replace(
            hour=target_hour, minute=17, second=0, microsecond=0
        ).isoformat(timespec="minutes"),
        main_revision=str(run["head_sha"]),
        workflow_run_id=int(run["id"]),
        workflow_run_url=str(run["html_url"]),
        expected_tiers=EXPECTED_TIERS,
        received_tiers=tuple(received),
        failing_jobs=tuple(sorted(failing_jobs)),
        failing_nodes=tuple(sorted(set(failing_nodes))),
        started_at=started_at,
        finished_at=finished_at,
        failure_signature=signature,
        status=status,
    )


def missing_health_result(
    *,
    watchdog_run_id: int,
    watchdog_run_url: str,
    main_revision: str,
    schedule_window: datetime,
    reason: str,
) -> MainHealthResult:
    """Represent a run that never started or never reached its reporter."""
    now = datetime.now(tz=UTC)
    failing_jobs = (f"watchdog:{reason}",)
    return MainHealthResult(
        schedule_window=schedule_window.astimezone(_DUBLIN).isoformat(
            timespec="minutes"
        ),
        main_revision=main_revision,
        workflow_run_id=watchdog_run_id,
        workflow_run_url=watchdog_run_url,
        expected_tiers=EXPECTED_TIERS,
        received_tiers=(),
        failing_jobs=failing_jobs,
        started_at=schedule_window.astimezone(UTC),
        finished_at=now,
        failure_signature=_signature(MainHealthStatus.MISSING, failing_jobs, ()),
        status=MainHealthStatus.MISSING,
    )


def report_incident(
    client: GitHubClient,
    result: MainHealthResult,
    *,
    notify_login: str,
    now: datetime | None = None,
) -> None:
    """Create, update, remind, recover, or close the single open incident."""
    timestamp = now or datetime.now(tz=UTC)
    client.ensure_label(
        HEALTH_LABEL,
        "b60205",
        "Authoritative twice-daily main CI is not healthy",
    )
    open_issues = client.open_issues(HEALTH_LABEL)
    if len(open_issues) > 1:
        raise ValueError("MAIN_HEALTH_MULTIPLE_OPEN_INCIDENTS")
    issue = open_issues[0] if open_issues else None
    incident = _incident_from_issue(issue) if issue is not None else None
    if result.status is MainHealthStatus.SUCCESS:
        if issue is None:
            return
        duration = (
            timestamp - incident.first_observed_at
            if incident is not None
            else timedelta(0)
        )
        issue_number = (
            incident.issue_number if incident is not None else int(issue["number"])
        )
        client.comment_issue(
            issue_number,
            (
                f"Recovered on `{result.main_revision}` in [run {result.workflow_run_id}]"
                f"({result.workflow_run_url}) after {_format_duration(duration)}."
            ),
        )
        client.update_issue(issue_number, state="closed")
        return
    assert result.failure_signature is not None
    if issue is None:
        body = _issue_body(result, notify_login, mention=True)
        created = client.create_issue(
            title=f"[CI] main is red at {result.main_revision[:8]}",
            body=body,
            labels=(HEALTH_LABEL,),
            assignees=(notify_login,),
        )
        issue_number = int(created["number"])
        state = MainHealthIncident(
            issue_number=issue_number,
            first_failing_run_id=result.workflow_run_id,
            latest_failing_run_id=result.workflow_run_id,
            consecutive_failures=1,
            current_signature=result.failure_signature,
            first_observed_at=timestamp,
            latest_observed_at=timestamp,
            last_notified_at=timestamp,
        )
        client.update_issue(
            issue_number, body=_issue_body(result, notify_login, state=state)
        )
        return
    if incident is None:
        incident = MainHealthIncident(
            issue_number=int(issue["number"]),
            first_failing_run_id=result.workflow_run_id,
            latest_failing_run_id=result.workflow_run_id,
            consecutive_failures=1,
            current_signature=result.failure_signature,
            first_observed_at=timestamp,
            latest_observed_at=timestamp,
            last_notified_at=timestamp,
        )
    signature_changed = incident.current_signature != result.failure_signature
    reminder_due = timestamp - incident.last_notified_at >= timedelta(hours=24)
    last_notified = (
        timestamp if signature_changed or reminder_due else incident.last_notified_at
    )
    state = incident.model_copy(
        update={
            "latest_failing_run_id": result.workflow_run_id,
            "consecutive_failures": incident.consecutive_failures + 1,
            "current_signature": result.failure_signature,
            "latest_observed_at": timestamp,
            "last_notified_at": last_notified,
        }
    )
    client.update_issue(
        incident.issue_number,
        body=_issue_body(result, notify_login, state=state),
    )
    if signature_changed:
        client.comment_issue(
            incident.issue_number,
            (
                f"@{notify_login} failure changed on `{result.main_revision[:8]}`: "
                f"`{result.failure_signature[:12]}`. [Run]({result.workflow_run_url})."
            ),
        )
    elif reminder_due:
        client.comment_issue(
            incident.issue_number,
            (
                f"@{notify_login} main is still red after "
                f"{state.consecutive_failures} health observations. "
                f"[Latest run]({result.workflow_run_url})."
            ),
        )


def evaluate_watchdog(
    client: GitHubClient,
    *,
    workflow: str,
    now: datetime,
) -> tuple[dict[str, object] | None, str | None]:
    """Find the corresponding scheduled run and detect a missing reporter."""
    local_now = now.astimezone(_DUBLIN)
    target_hour = 4 if local_now.hour < 12 else 16
    target = local_now.replace(hour=target_hour, minute=17, second=0, microsecond=0)
    candidates = []
    for run in client.workflow_runs(workflow, branch="main", event="schedule"):
        created_at = _parse_time(str(run["created_at"])).astimezone(_DUBLIN)
        if target <= created_at <= local_now:
            candidates.append(run)
    if not candidates:
        return None, "scheduled-run-absent"
    run = max(candidates, key=lambda item: str(item["created_at"]))
    status = str(run.get("status"))
    if status != "completed":
        return run, "scheduled-run-stuck"
    jobs = client.workflow_jobs(int(run["id"]))
    reporters = [
        item for item in jobs if "Report main health" in str(item.get("name", ""))
    ]
    if not reporters or reporters[-1].get("conclusion") != "success":
        return run, "reporter-missing-or-failed"
    return run, None


def write_result(path: Path, result: MainHealthResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    report = subparsers.add_parser("report")
    report.add_argument("--run-id", type=int, required=True)
    report.add_argument("--overall-result", required=True)
    report.add_argument("--output", type=Path, required=True)
    watchdog = subparsers.add_parser("watchdog")
    watchdog.add_argument("--workflow", default="main-health.yml")
    watchdog.add_argument("--run-id", type=int, required=True)
    watchdog.add_argument("--run-url", required=True)
    watchdog.add_argument("--main-sha", required=True)
    watchdog.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    repository = os.environ["GITHUB_REPOSITORY"]
    client = GitHubClient(repository=repository, token_environment="GITHUB_TOKEN")
    notify_login = (
        os.environ.get("CI_HEALTH_NOTIFY_LOGIN") or repository.split("/", 1)[0]
    )
    if arguments.command == "report":
        run = client.workflow_run(arguments.run_id)
        jobs = client.workflow_jobs(arguments.run_id)
        result = aggregate_health_result(
            run=run,
            jobs=jobs,
            overall_result=arguments.overall_result,
        )
    else:
        now = datetime.now(tz=UTC)
        run, failure = evaluate_watchdog(client, workflow=arguments.workflow, now=now)
        if failure is None:
            return
        local_now = now.astimezone(_DUBLIN)
        target_hour = 4 if local_now.hour < 12 else 16
        target = local_now.replace(hour=target_hour, minute=17, second=0, microsecond=0)
        result = missing_health_result(
            watchdog_run_id=arguments.run_id,
            watchdog_run_url=arguments.run_url,
            main_revision=(
                str(run["head_sha"]) if run is not None else arguments.main_sha
            ),
            schedule_window=target,
            reason=cast(str, failure),
        )
    write_result(arguments.output, result)
    report_incident(client, result, notify_login=notify_login)


def _tier_result_paths() -> tuple[Path, ...]:
    root = os.environ.get("MAIN_HEALTH_TIER_RESULTS")
    if not root:
        return ()
    return tuple(sorted(Path(root).rglob("*-tier-result.json")))


def _failure_status(overall_result: str) -> MainHealthStatus:
    return {
        "cancelled": MainHealthStatus.CANCELLED,
        "timed_out": MainHealthStatus.TIMED_OUT,
    }.get(overall_result, MainHealthStatus.FAILURE)


def _signature(
    status: MainHealthStatus,
    failing_jobs: list[str] | tuple[str, ...],
    failing_nodes: list[str] | tuple[str, ...],
) -> str:
    payload = json.dumps(
        {
            "status": status,
            "failing_jobs": sorted(failing_jobs),
            "failing_nodes": sorted(set(failing_nodes)),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _issue_body(
    result: MainHealthResult,
    notify_login: str,
    *,
    mention: bool = False,
    state: MainHealthIncident | None = None,
) -> str:
    failure_kind = result.status.value
    lines = []
    if mention:
        lines.extend((f"@{notify_login} authoritative main CI is red.", ""))
    lines.extend(
        (
            f"- SHA: `{result.main_revision}`",
            f"- Run: [{result.workflow_run_id}]({result.workflow_run_url})",
            f"- Window: `{result.schedule_window}`",
            f"- Failure kind: `{failure_kind}`",
            f"- Signature: `{result.failure_signature}`",
            f"- Failing jobs: {', '.join(result.failing_jobs) or 'none reported'}",
            f"- Failing tests: {', '.join(result.failing_nodes) or 'none reported'}",
        )
    )
    if state is not None:
        lines.extend(
            (
                "",
                f"Consecutive failing observations: {state.consecutive_failures}.",
                "",
                f"{_STATE_PREFIX}{state.model_dump_json()} -->",
            )
        )
    return "\n".join(lines)


def _incident_from_issue(issue: dict[str, object] | None) -> MainHealthIncident | None:
    if issue is None:
        return None
    body = str(issue.get("body") or "")
    start = body.find(_STATE_PREFIX)
    if start < 0:
        return None
    start += len(_STATE_PREFIX)
    end = body.find(" -->", start)
    if end < 0:
        return None
    return MainHealthIncident.model_validate_json(body[start:end])


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _format_duration(duration: timedelta) -> str:
    total_minutes = max(0, int(duration.total_seconds() // 60))
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


if __name__ == "__main__":
    main()
