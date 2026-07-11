"""Typed runtime state used when authorizing commands."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.domain.state import PhysicalMode, WorkflowState


class RuntimeObservation(BaseModel):
    """The minimum current state needed for the Milestone 1 drive gate."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    # Monotonic revision incremented whenever authoritative runtime state changes.
    sequence_id: Annotated[int, Field(ge=0)]
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    workflow_state: WorkflowState
    physical_mode: PhysicalMode
    e_stop_active: bool
