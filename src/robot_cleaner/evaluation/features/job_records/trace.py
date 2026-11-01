"""M9 TRACE-1 append-only raw entry and repeatable episode replay contracts."""

from hashlib import sha256
from json import dumps

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TraceIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scene_configuration_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    openusd_stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sidecar_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime_mapping_revision: str = Field(min_length=1)
    runtime_mapping_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sensor_rig_revision: str = Field(min_length=1)
    scene_id: str = Field(min_length=1)
    sensor_id: str = Field(min_length=1)
    sensor_frame_id: str = Field(min_length=1)
    frame_id: str = Field(min_length=1)


class RawTraceEntry(BaseModel):
    """One kept, aligned raw episode trace entry; the referenced data stays uninterpreted."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    identity: TraceIdentity
    sequence_id: int = Field(ge=0)
    simulation_time_s: float = Field(ge=0.0)
    policy_observation_reference: str | None = Field(default=None, min_length=1)
    actuator_command_reference: str | None = Field(default=None, min_length=1)
    actuator_command_result_reference: str | None = Field(default=None, min_length=1)
    faults_reference: str | None = Field(default=None, min_length=1)
    dynamic_events_reference: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def require_observable_aligned_entry(self) -> "RawTraceEntry":
        if (self.actuator_command_reference is None) != (
            self.actuator_command_result_reference is None
        ):
            raise ValueError("TRACE_ACTUATOR_COMMAND_RESULT_ALIGNMENT")
        if not any(
            (
                self.policy_observation_reference,
                self.actuator_command_reference,
                self.faults_reference,
                self.dynamic_events_reference,
            )
        ):
            raise ValueError("TRACE_UNOBSERVABLE_ENTRY")
        return self


class RawTrace(BaseModel):
    """Append-only trace; evaluator truth is held separately and never embedded."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    trace_id: str = Field(min_length=1)
    records: tuple[RawTraceEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_ordered_aligned_records(self) -> "RawTrace":
        previous: RawTraceEntry | None = None
        for entry in self.records:
            if previous is not None:
                if entry.identity != previous.identity:
                    raise ValueError("TRACE_IDENTITY_MISMATCH")
                if entry.sequence_id <= previous.sequence_id:
                    raise ValueError("TRACE_SEQUENCE_NOT_APPEND_ONLY")
                if entry.simulation_time_s < previous.simulation_time_s:
                    raise ValueError("TRACE_TIME_REORDERED")
            previous = entry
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


def episode_replay_raw_trace(trace: RawTrace) -> tuple[RawTraceEntry, ...]:
    """Return the exact preserved entry order after validation; never repair it."""
    return trace.records
