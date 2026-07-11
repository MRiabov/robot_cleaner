"""Deterministic multi-window sequencing, event replay, and job summaries."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from robot_cleaner.domain.events import EventName, EventValue, RuntimeEvent
from robot_cleaner.domain.job import CleaningJob, JobPane, JobSummary, PaneJobStatus
from robot_cleaner.telemetry.logger import EventLog


@dataclass
class JobWorkflow:
    """Append-only state machine for sequencing a static multi-window job."""

    definition: CleaningJob
    event_log: EventLog = field(default_factory=EventLog)
    pane_statuses: dict[str, PaneJobStatus] = field(init=False)
    started_at_s: float | None = field(default=None, init=False)
    last_event_at_s: float = field(default=0.0, init=False)

    def __post_init__(self) -> None:
        pane_by_id = {pane.pane_id: pane for pane in self.definition.panes}
        pane_ids = set(pane_by_id)
        if len(pane_ids) != len(self.definition.panes):
            raise ValueError("job pane identifiers must be unique")
        if len({window.window_id for window in self.definition.windows}) != len(
            self.definition.windows
        ):
            raise ValueError("job window identifiers must be unique")
        if any(
            pane_id not in pane_ids
            for window in self.definition.windows
            for pane_id in window.pane_ids
        ):
            raise ValueError("window references a pane not present in the job")
        listed_pane_ids = [
            pane_id for window in self.definition.windows for pane_id in window.pane_ids
        ]
        window_pane_ids = set(listed_pane_ids)
        if window_pane_ids != pane_ids:
            raise ValueError("every job pane must belong to exactly one window")
        if len(listed_pane_ids) != len(window_pane_ids):
            raise ValueError("a job pane cannot belong to more than one window")
        if any(
            pane_by_id[pane_id].window_id != window.window_id
            for window in self.definition.windows
            for pane_id in window.pane_ids
        ):
            raise ValueError("pane window identifier must match its containing window")
        self.pane_statuses = {
            pane.pane_id: PaneJobStatus.PENDING for pane in self.definition.panes
        }

    def start(self, simulation_time_s: float) -> None:
        """Start once and skip panes that cannot be reached without aborting the job."""
        if self.started_at_s is not None:
            raise ValueError("job has already started")
        self.started_at_s = simulation_time_s
        self.last_event_at_s = simulation_time_s
        self._emit(
            EventName.JOB_STARTED, simulation_time_s, {"job_id": self.definition.job_id}
        )
        for pane in self.definition.panes:
            if not pane.reachable:
                self._transition(
                    pane.pane_id,
                    PaneJobStatus.SKIPPED,
                    simulation_time_s,
                    "UNREACHABLE",
                )

    def next_pane(self, simulation_time_s: float) -> JobPane | None:
        """Select the next reachable pane via a stable, inspectable cost ordering."""
        self._require_started()
        candidates = [
            pane
            for pane in self.definition.panes
            if pane.reachable
            and self.pane_statuses[pane.pane_id]
            in {PaneJobStatus.PENDING, PaneJobStatus.SECOND_PASS}
        ]
        if not candidates:
            return None
        selected = min(
            candidates,
            key=lambda pane: _sequence_key(pane, self.pane_statuses[pane.pane_id]),
        )
        self._transition(
            selected.pane_id,
            PaneJobStatus.IN_PROGRESS,
            simulation_time_s,
            "SEQUENCED",
        )
        return selected

    def record_result(
        self,
        pane_id: str,
        status: PaneJobStatus,
        simulation_time_s: float,
        reason: str,
    ) -> None:
        """Record a result for the currently active pane using a stable reason."""
        if status in {PaneJobStatus.PENDING, PaneJobStatus.IN_PROGRESS}:
            raise ValueError("a pane result must be a durable outcome")
        if self.pane_statuses.get(pane_id) is not PaneJobStatus.IN_PROGRESS:
            raise ValueError("pane result requires an in-progress pane")
        self._transition(pane_id, status, simulation_time_s, reason)

    def summary(self) -> JobSummary:
        """Return status and estimates derived from the append-only event state."""
        pane_by_id = {pane.pane_id: pane for pane in self.definition.panes}
        complete = _count(self.pane_statuses.values(), PaneJobStatus.COMPLETE)
        skipped = _count(self.pane_statuses.values(), PaneJobStatus.SKIPPED)
        failed = _count(self.pane_statuses.values(), PaneJobStatus.FAILED)
        second = _count(self.pane_statuses.values(), PaneJobStatus.SECOND_PASS)
        estimated_panes = [
            pane_by_id[pane_id]
            for pane_id, status in self.pane_statuses.items()
            if status in {PaneJobStatus.COMPLETE, PaneJobStatus.MANUAL_CLEANED}
        ]
        return JobSummary(
            job_id=self.definition.job_id,
            pane_statuses=dict(self.pane_statuses),
            window_statuses={
                window.window_id: self._window_status(window.pane_ids)
                for window in self.definition.windows
            },
            completed_panes=complete,
            skipped_panes=skipped,
            failed_panes=failed,
            second_pass_panes=second,
            intervention_count=skipped
            + failed
            + _count(self.pane_statuses.values(), PaneJobStatus.MANUAL_CLEANED),
            estimated_runtime_s=sum(
                pane.estimated_execution_s for pane in estimated_panes
            ),
            estimated_water_l=sum(pane.estimated_water_l for pane in estimated_panes),
            estimated_battery_wh=sum(
                pane.estimated_battery_wh for pane in estimated_panes
            ),
        )

    def write_summary(self, path: Path) -> None:
        """Persist a single machine-readable job-summary artifact."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            self.summary().model_dump_json(indent=2) + "\n", encoding="utf-8"
        )

    @classmethod
    def replay(
        cls, definition: CleaningJob, events: tuple[RuntimeEvent, ...]
    ) -> "JobWorkflow":
        """Reconstruct pane state from the append-only job events without resequencing."""
        workflow = cls(definition)
        for event in events:
            if event.event_name is EventName.JOB_STARTED:
                workflow.started_at_s = event.simulation_time_s
            elif event.event_name is EventName.JOB_PANE_STATUS:
                pane_id = _event_string(event, "pane_id")
                workflow.pane_statuses[pane_id] = PaneJobStatus(
                    _event_string(event, "to_status")
                )
            workflow.last_event_at_s = event.simulation_time_s
        return workflow

    def _transition(
        self,
        pane_id: str,
        target: PaneJobStatus,
        simulation_time_s: float,
        reason: str,
    ) -> None:
        previous = self.pane_statuses[pane_id]
        self.pane_statuses[pane_id] = target
        self._emit(
            EventName.JOB_PANE_STATUS,
            simulation_time_s,
            {
                "job_id": self.definition.job_id,
                "pane_id": pane_id,
                "from_status": previous,
                "to_status": target,
                "reason": reason,
            },
        )

    def _emit(
        self,
        event_name: EventName,
        simulation_time_s: float,
        fields: dict[str, EventValue],
    ) -> None:
        if simulation_time_s < self.last_event_at_s:
            raise ValueError("job event time cannot move backwards")
        self.event_log.emit(event_name, simulation_time_s, fields)
        self.last_event_at_s = simulation_time_s

    def _window_status(self, pane_ids: tuple[str, ...]) -> PaneJobStatus:
        statuses = [self.pane_statuses[pane_id] for pane_id in pane_ids]
        if any(status is PaneJobStatus.IN_PROGRESS for status in statuses):
            return PaneJobStatus.IN_PROGRESS
        if any(status is PaneJobStatus.SECOND_PASS for status in statuses):
            return PaneJobStatus.SECOND_PASS
        if any(status is PaneJobStatus.PENDING for status in statuses):
            return PaneJobStatus.PENDING
        if any(status is PaneJobStatus.FAILED for status in statuses):
            return PaneJobStatus.FAILED
        if any(status is PaneJobStatus.SKIPPED for status in statuses):
            return PaneJobStatus.SKIPPED
        if any(status is PaneJobStatus.MANUAL_CLEANED for status in statuses):
            return PaneJobStatus.MANUAL_CLEANED
        return PaneJobStatus.COMPLETE

    def _require_started(self) -> None:
        if self.started_at_s is None:
            raise ValueError("job has not started")


def _sequence_key(
    pane: JobPane, status: PaneJobStatus
) -> tuple[int, int, float, float, str]:
    return (
        0 if status is PaneJobStatus.PENDING else 1,
        -pane.priority,
        pane.travel_cost_m,
        pane.mast_reposition_cost,
        pane.pane_id,
    )


def _count(statuses: Iterable[PaneJobStatus], target: PaneJobStatus) -> int:
    return sum(status is target for status in statuses)


def _event_string(event: RuntimeEvent, field: str) -> str:
    value = event.fields.get(field)
    if not isinstance(value, str):
        raise ValueError(f"job event field {field} must be a string")
    return value
