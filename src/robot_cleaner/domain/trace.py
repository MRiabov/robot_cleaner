"""M9 TRACE-1 append-only raw record and deterministic replay contracts."""

from hashlib import sha256
from json import dumps

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TraceIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    environment_configuration_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sidecar_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime_mapping_revision: str = Field(min_length=1)
    runtime_mapping_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sensor_rig_revision: str = Field(min_length=1)
    scene_id: str = Field(min_length=1)
    sensor_id: str = Field(min_length=1)
    sensor_frame_id: str = Field(min_length=1)
    frame_id: str = Field(min_length=1)


class RawTraceRecord(BaseModel):
    """One immutable aligned raw episode record; payload remains uninterpreted."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    identity: TraceIdentity
    sequence_id: int = Field(ge=0)
    simulation_time_s: float = Field(ge=0.0)
    observation_reference: str | None = Field(default=None, min_length=1)
    command_reference: str | None = Field(default=None, min_length=1)
    command_result_reference: str | None = Field(default=None, min_length=1)
    faults_reference: str | None = Field(default=None, min_length=1)
    dynamic_events_reference: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def require_observable_aligned_payload(self) -> "RawTraceRecord":
        if (self.command_reference is None) != (self.command_result_reference is None):
            raise ValueError("TRACE_COMMAND_RESULT_ALIGNMENT")
        if not any(
            (
                self.observation_reference,
                self.command_reference,
                self.faults_reference,
                self.dynamic_events_reference,
            )
        ):
            raise ValueError("TRACE_UNOBSERVABLE_RECORD")
        return self


class RawTrace(BaseModel):
    """Append-only trace; evaluator truth is held separately and never embedded."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    trace_id: str = Field(min_length=1)
    records: tuple[RawTraceRecord, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_ordered_aligned_records(self) -> "RawTrace":
        previous: RawTraceRecord | None = None
        for record in self.records:
            if previous is not None:
                if record.identity != previous.identity:
                    raise ValueError("TRACE_IDENTITY_MISMATCH")
                if record.sequence_id <= previous.sequence_id:
                    raise ValueError("TRACE_SEQUENCE_NOT_APPEND_ONLY")
                if record.simulation_time_s < previous.simulation_time_s:
                    raise ValueError("TRACE_TIME_REORDERED")
            previous = record
        return self

    @property
    def digest(self) -> str:
        encoded = dumps(
            self.model_dump(mode="json"),
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode()
        return sha256(encoded).hexdigest()


def replay_raw_trace(trace: RawTrace) -> tuple[RawTraceRecord, ...]:
    """Return the exact preserved record order after validation; never repair it."""
    return trace.records
