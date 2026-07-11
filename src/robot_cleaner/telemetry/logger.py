"""Append-only structured event collection and JSONL persistence."""

import json
from dataclasses import dataclass, field
from pathlib import Path

from robot_cleaner.domain.events import EventName, EventValue, RuntimeEvent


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
        return event

    def write_jsonl(self, path: Path) -> None:
        """Persist the event stream as machine-readable newline-delimited JSON."""
        with path.open("w", encoding="utf-8") as stream:
            for event in self.events:
                stream.write(json.dumps(event.model_dump(mode="json"), sort_keys=True))
                stream.write("\n")
