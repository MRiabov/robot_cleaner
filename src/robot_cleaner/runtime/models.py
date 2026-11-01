"""Published runtime event models and their append-only log."""

import json
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import structlog
from pydantic import BaseModel, ConfigDict, Field

EventValue = str | int | float | bool


class EventName(StrEnum):
    """Stable event names emitted by the first runtime actuator command lifecycle."""

    RUN_STARTED = "runtime.run_started"
    WORKFLOW_STATE_TRANSITION = "runtime.workflow_state_transition"
    WORKFLOW_STATE_TRANSITION_REJECTED = "runtime.workflow_state_transition_rejected"
    PHYSICAL_MODE_TRANSITION = "runtime.physical_mode_transition"
    PHYSICAL_MODE_TRANSITION_REJECTED = "runtime.physical_mode_transition_rejected"
    ACTUATOR_COMMAND_ACCEPTED = "runtime.actuator_command_accepted"
    ACTUATOR_COMMAND_REJECTED = "runtime.actuator_command_rejected"
    ACTUATOR_COMMAND_RESULT = "runtime.actuator_command_result"
    FAULT = "runtime.fault"
    E_STOP = "runtime.e_stop"
    FRESHNESS_BOUND_TIMEOUT = "runtime.freshness_bound_timeout"
    SAFETY_INPUT_LOSS = "runtime.safety_input_loss"
    CONTROL_SOURCE_INTERVENTION = "runtime.control_source_intervention"
    ABORT = "runtime.abort"
    CLEANING_PHASE = "cleaning.phase_transition"
    CLEANING_FAULT = "cleaning.fault"
    CLEANING_RESULT = "cleaning.result"
    JOB_STARTED = "job.started"
    JOB_PANE_STATUS = "job.pane_status"
    NAVIGATION_DECISION = "navigation.decision"
    NAVIGATION_ARRIVED = "navigation.arrived"
    NAVIGATION_STOP = "navigation.stop"


class RuntimeEvent(BaseModel):
    """A repeatable event whose timestamp is always simulation time."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sequence_id: Annotated[int, Field(ge=0)]
    event_name: EventName
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    fields: dict[str, EventValue]


logger = structlog.get_logger(__name__)


@dataclass
class EventLog:
    """An ordered event stream with repeatable sequence allocation."""

    events: list[RuntimeEvent] = field(default_factory=list)

    def emit(
        self,
        event_name: EventName,
        simulation_time_s: float,
        fields: dict[str, EventValue],
    ) -> RuntimeEvent:
        """Append and return a structured simulation-time event."""
        event = RuntimeEvent(
            sequence_id=len(self.events),
            event_name=event_name,
            simulation_time_s=simulation_time_s,
            fields=fields,
        )
        self.events.append(event)
        logger.info(
            event.event_name.value,
            event_sequence_id=event.sequence_id,
            simulation_time_s=event.simulation_time_s,
            **event.fields,
        )
        return event

    def write_jsonl(self, path: Path) -> None:
        """Append the event stream as machine-readable newline-delimited JSON."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as stream:
                for event in self.events:
                    stream.write(
                        json.dumps(event.model_dump(mode="json"), sort_keys=True)
                    )
                    stream.write("\n")
        except OSError:
            logger.exception(
                "telemetry.event_log_write_failed",
                event_count=len(self.events),
                events_path=str(path),
            )
            raise
        logger.info(
            "telemetry.event_log_written",
            event_count=len(self.events),
            events_path=str(path),
        )
