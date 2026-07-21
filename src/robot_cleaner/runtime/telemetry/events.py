"""Append-only structured event collection and JSONL persistence."""

import json
from dataclasses import dataclass, field
from pathlib import Path

import structlog

from robot_cleaner.contracts.control.events import EventName, EventValue, RuntimeEvent


def configure_logging(path: Path) -> None:
    """Configure append-only JSONL application logs using structlog's native sink."""
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = path.open("a", encoding="utf-8")
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.WriteLoggerFactory(file=stream),
        cache_logger_on_first_use=False,
    )


logger = structlog.get_logger(__name__)


@dataclass
class EventLog:
    """An ordered event stream with deterministic sequence allocation."""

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
