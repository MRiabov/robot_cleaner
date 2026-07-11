"""Stable multi-window job entities, statuses, and summary contracts."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class PaneJobStatus(StrEnum):
    """The durable status of one pane within a cleaning job."""

    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETE = "COMPLETE"
    SECOND_PASS = "SECOND_PASS"
    SKIPPED = "SKIPPED"
    MANUAL_CLEANED = "MANUAL_CLEANED"
    FAILED = "FAILED"


class JobPane(BaseModel):
    """One stable pane target and deterministic planning estimates."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    pane_id: Annotated[str, Field(min_length=1)]
    window_id: Annotated[str, Field(min_length=1)]
    reachable: bool
    priority: int = 0
    travel_cost_m: Annotated[float, Field(ge=0.0)]
    mast_reposition_cost: Annotated[float, Field(ge=0.0)]
    estimated_execution_s: Annotated[float, Field(ge=0.0)]
    estimated_water_l: Annotated[float, Field(ge=0.0)]
    estimated_battery_wh: Annotated[float, Field(ge=0.0)]


class JobWindow(BaseModel):
    """A stable window identity containing one or more stable pane identifiers."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    pane_ids: tuple[Annotated[str, Field(min_length=1)], ...]


class CleaningJob(BaseModel):
    """Static definition of a deterministic P0 multi-window cleaning job."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    job_id: Annotated[str, Field(min_length=1)]
    windows: tuple[JobWindow, ...]
    panes: tuple[JobPane, ...]


class JobSummary(BaseModel):
    """Machine-readable terminal or in-progress job accounting artifact."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    job_id: str
    pane_statuses: dict[str, PaneJobStatus]
    window_statuses: dict[str, PaneJobStatus]
    completed_panes: Annotated[int, Field(ge=0)]
    skipped_panes: Annotated[int, Field(ge=0)]
    failed_panes: Annotated[int, Field(ge=0)]
    second_pass_panes: Annotated[int, Field(ge=0)]
    intervention_count: Annotated[int, Field(ge=0)]
    estimated_runtime_s: Annotated[float, Field(ge=0.0)]
    estimated_water_l: Annotated[float, Field(ge=0.0)]
    estimated_battery_wh: Annotated[float, Field(ge=0.0)]
