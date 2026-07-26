"""Append-only, structured telemetry event contracts."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

EventValue = str | int | float | bool


class EventName(StrEnum):
    """Stable event names emitted by the first runtime command lifecycle."""

    RUN_STARTED = "runtime.run_started"
    STATE_TRANSITION = "runtime.state_transition"
    STATE_TRANSITION_REJECTED = "runtime.state_transition_rejected"
    PHYSICAL_MODE_TRANSITION = "runtime.physical_mode_transition"
    PHYSICAL_MODE_TRANSITION_REJECTED = "runtime.physical_mode_transition_rejected"
    COMMAND_ACCEPTED = "runtime.command_accepted"
    COMMAND_REJECTED = "runtime.command_rejected"
    COMMAND_RESULT = "runtime.command_result"
    FAULT = "runtime.fault"
    E_STOP = "runtime.e_stop"
    WATCHDOG_TIMEOUT = "runtime.watchdog_timeout"
    SAFETY_INPUT_LOSS = "runtime.safety_input_loss"
    OPERATOR_INTERVENTION = "runtime.operator_intervention"
    ABORT = "runtime.abort"
    CLEANING_PHASE = "cleaning.phase_transition"
    CLEANING_CONTACT_SAMPLE = "cleaning.contact_sample"
    # Emitted when a stroke is confirmed, carrying how far the head actually was
    # from that stroke's terminal waypoint. Confirmation counts commanded-and-
    # accepted waypoints rather than arrival, so without this a stroke that ended
    # well short of its endpoint is indistinguishable from one that completed.
    CLEANING_STROKE_CONFIRMED = "cleaning.stroke_confirmed"
    # Commanded versus measured mast joints for one approach step. Without this a
    # head that stops short is only visible as a Cartesian tracking error, which
    # cannot distinguish "the axis was told the wrong thing" from "the axis was
    # told the right thing and did not get there" -- six candidate mechanisms were
    # each ruled out by offline arithmetic before this existed.
    CLEANING_MAST_SAMPLE = "cleaning.mast_sample"
    CLEANING_FAULT = "cleaning.fault"
    CLEANING_RESULT = "cleaning.result"
    JOB_STARTED = "job.started"
    JOB_PANE_STATUS = "job.pane_status"
    NAVIGATION_DECISION = "navigation.decision"
    NAVIGATION_ARRIVED = "navigation.arrived"
    NAVIGATION_STOP = "navigation.stop"


class RuntimeEvent(BaseModel):
    """A deterministic event whose timestamp is always simulation time."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sequence_id: Annotated[int, Field(ge=0)]
    event_name: EventName
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    fields: dict[str, EventValue]
