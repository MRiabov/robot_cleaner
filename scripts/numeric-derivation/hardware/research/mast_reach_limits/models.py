"""The mast reach study's models and constants.

Only the shapes and the constants live here. The arithmetic that fills them,
and the comparison with the document, are in `derive.py`.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.runtime.features.stability.models import (
    StabilityParameters,
    SupportPoint,
)

TOLERANCE_M = 0.01

# The proposed support rectangle and the required centre-of-mass clearance.
# docs/hardware/research/mast-reach-limits/README.md, section "Reproduce".
PROPOSED_SUPPORT_POINTS = (
    SupportPoint(support_id="front_left", x_m=0.492, y_m=0.322, minimum_load_n=50.0),
    SupportPoint(support_id="front_right", x_m=0.492, y_m=-0.322, minimum_load_n=50.0),
    SupportPoint(support_id="rear_left", x_m=-0.30, y_m=0.275, minimum_load_n=10.0),
    SupportPoint(support_id="rear_right", x_m=-0.30, y_m=-0.275, minimum_load_n=10.0),
)
REQUIRED_CLEARANCE_M = 0.15


class StudyMachine(BaseModel):
    """The stability gate configured for the packaging study."""

    model_config = ConfigDict(frozen=True)

    parameters: StabilityParameters
    clearance_m: Annotated[float, Field(gt=0.0)]


class ReachRow(BaseModel):
    """One row of the stroke table, computed from the study."""

    model_config = ConfigDict(frozen=True)

    elevation_deg: Annotated[float, Field(ge=0.0, le=90.0)]
    stroke_m: Annotated[float, Field(ge=0.0)]
    mast_length_m: Annotated[float, Field(gt=0.0)]
    brush_height_m: float
    horizontal_reach_m: float


class DocumentedRow(BaseModel):
    """One row of the document's stroke table."""

    model_config = ConfigDict(frozen=True)

    stroke_m: float
    mast_length_m: float
    brush_height_m: float
    horizontal_reach_m: float


class ReachResults(BaseModel):
    """The values another derivation may read without recomputing them."""

    model_config = ConfigDict(frozen=True)

    derived_at: date
    rows: tuple[ReachRow, ...]


# The document's stroke table, keyed by elevation in degrees.
DOCUMENTED_ROWS: dict[float, DocumentedRow] = {
    30.0: DocumentedRow(
        stroke_m=2.46, mast_length_m=3.96, brush_height_m=2.22, horizontal_reach_m=3.43
    ),
    35.0: DocumentedRow(
        stroke_m=2.68, mast_length_m=4.18, brush_height_m=2.64, horizontal_reach_m=3.42
    ),
    40.0: DocumentedRow(
        stroke_m=2.97, mast_length_m=4.47, brush_height_m=3.11, horizontal_reach_m=3.42
    ),
    45.0: DocumentedRow(
        stroke_m=3.35, mast_length_m=4.85, brush_height_m=3.67, horizontal_reach_m=3.43
    ),
    50.0: DocumentedRow(
        stroke_m=3.83, mast_length_m=5.33, brush_height_m=4.32, horizontal_reach_m=3.43
    ),
    55.0: DocumentedRow(
        stroke_m=4.47, mast_length_m=5.97, brush_height_m=5.13, horizontal_reach_m=3.42
    ),
    60.0: DocumentedRow(
        stroke_m=5.00, mast_length_m=6.50, brush_height_m=5.87, horizontal_reach_m=3.25
    ),
    65.0: DocumentedRow(
        stroke_m=5.00, mast_length_m=6.50, brush_height_m=6.13, horizontal_reach_m=2.75
    ),
    70.0: DocumentedRow(
        stroke_m=5.00, mast_length_m=6.50, brush_height_m=6.35, horizontal_reach_m=2.22
    ),
    75.0: DocumentedRow(
        stroke_m=5.00, mast_length_m=6.50, brush_height_m=6.52, horizontal_reach_m=1.68
    ),
    80.0: DocumentedRow(
        stroke_m=5.00, mast_length_m=6.50, brush_height_m=6.64, horizontal_reach_m=1.13
    ),
}
