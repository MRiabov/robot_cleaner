"""Versioned contracts for repeatable stability evaluation."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.hardware_definition.mass_components import MassComponent


class MastMassCase(StrEnum):
    """Measurement-backed mast mass cases used during P0 feasibility work."""

    LIGHT = "mast_1_5kg"
    DESIGN = "mast_4_5kg"


class WindProfileType(StrEnum):
    """Repeatable lateral-wind profiles required by the scenario matrix."""

    MEAN = "mean"
    RAMP = "ramp"
    STEP = "step"
    REPEATED = "repeated"
    DIRECTION_REVERSAL = "direction_reversal"


class StabilityReason(StrEnum):
    """Stable, machine-readable reasons that make the gate refuse."""

    MISSING_SUPPORT_LOAD = "MISSING_SUPPORT_LOAD"
    INSUFFICIENT_SUPPORT_LOAD = "INSUFFICIENT_SUPPORT_LOAD"
    STALE_SUPPORT_LOAD = "STALE_SUPPORT_LOAD"
    STALE_WIND = "STALE_WIND"
    STALE_TILT = "STALE_TILT"
    EXCESSIVE_WIND_UNCERTAINTY = "EXCESSIVE_WIND_UNCERTAINTY"
    UNSAFE_SLOPE = "UNSAFE_SLOPE"
    NEGATIVE_MARGIN = "NEGATIVE_MARGIN"


class Point2D(BaseModel):
    """A ground-plane point in the robot frame, in metres."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    x_m: float
    y_m: float


class Point3D(Point2D):
    """A robot-frame point, in metres."""

    z_m: float


class SupportPoint(Point2D):
    """Named support contact used to form the active support polygon."""

    support_id: Annotated[str, Field(min_length=1)]
    minimum_load_n: Annotated[float, Field(ge=0.0)] = 0.0


class MastSectionMass(BaseModel):
    """One telescopic section, counted from the top (lightest) down."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    stroke_m: Annotated[float, Field(gt=0.0)]
    mass_kg: Annotated[float, Field(gt=0.0)]


class MastMassApproximation(BaseModel):
    """A telescopic mast that extends its lightest section first.

    The sections above a section ride inside it, so extracting a lower section
    moves every section above it as well. The mass centre is the first moment of
    the section masses, not one point at half the extended length.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    mass_kg: Annotated[float, Field(gt=0.0)]
    sections: Annotated[tuple[MastSectionMass, ...], Field(min_length=1)]
    # The nested sections sit near the middle of the retracted mast.
    center_fraction: Annotated[float, Field(ge=0.0, le=1.0)] = 0.5

    @model_validator(mode="after")
    def validate_section_masses(self) -> "MastMassApproximation":
        if abs(sum(section.mass_kg for section in self.sections) - self.mass_kg) > 1e-9:
            raise ValueError("MAST_SECTION_MASSES_DO_NOT_SUM")
        return self

    @property
    def stroke_m(self) -> float:
        return sum(section.stroke_m for section in self.sections)

    def center_offset_m(self, extension_m: float, retracted_length_m: float) -> float:
        """Return the mass centre along the boom, measured from the mast base."""
        remaining_m = max(0.0, extension_m)
        extractions: list[float] = []
        for section in self.sections:
            extraction_m = min(remaining_m, section.stroke_m)
            extractions.append(extraction_m)
            remaining_m -= extraction_m
        base_m = retracted_length_m * self.center_fraction
        moment = 0.0
        for index, section in enumerate(self.sections):
            # A section moves by its own extraction and by every extraction
            # below it, because the sections above ride inside the ones below.
            displacement_m = sum(extractions[index:])
            moment += section.mass_kg * (base_m + displacement_m)
        return moment / self.mass_kg


class StabilityParameters(BaseModel):
    """Versioned, explicit feasibility assumptions at the safety seam."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: Annotated[str, Field(min_length=1)]
    # The machine's dry mass, one row per component, in the chassis frame.
    components: Annotated[tuple[MassComponent, ...], Field(min_length=1)]
    # How far the chassis frame origin sits above the plane the supports rest on.
    chassis_height_m: Annotated[float, Field(gt=0.0)]
    tank_capacity_kg: Annotated[float, Field(ge=0.0)]
    tank_com_m: Point3D
    mast_base_m: Point3D
    mast_retracted_length_m: Annotated[float, Field(ge=0.0)]
    mast_cases: dict[MastMassCase, MastMassApproximation]
    cleaning_head_mass_kg: Annotated[float, Field(ge=0.0)]
    support_points: tuple[SupportPoint, ...]
    # The horizontal acceleration every support edge must be able to absorb for
    # the pose to be permitted, quoted in multiples of standard gravity.
    minimum_tipping_acceleration_g: Annotated[float, Field(ge=0.0)]
    minimum_support_load_n: Annotated[float, Field(ge=0.0)]
    maximum_extension_m: Annotated[float, Field(gt=0.0)]
    maximum_yaw_rad: Annotated[float, Field(gt=0.0)]
    maximum_elevation_rad: Annotated[float, Field(gt=0.0)]
    mobility_max_extension_m: Annotated[float, Field(ge=0.0)] = 0.05
    maximum_slope_rad: Annotated[float, Field(gt=0.0)] = 0.12
    maximum_wind_uncertainty_n: Annotated[float, Field(ge=0.0)] = 10.0
    wind_freshness_s: Annotated[float, Field(gt=0.0)] = 0.5
    support_freshness_s: Annotated[float, Field(gt=0.0)] = 0.5
    tilt_freshness_s: Annotated[float, Field(gt=0.0)] = 0.1
    gravity_mps2: Annotated[float, Field(gt=0.0)] = 9.81


class SupportLoad(BaseModel):
    """Measured or scenario-provided normal load at a named support, in newtons."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    support_id: Annotated[str, Field(min_length=1)]
    load_n: Annotated[float, Field(ge=0.0)]


class WindProfile(BaseModel):
    """A reproducible mean/gust load profile applied in the ground plane."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    wind_profile_type: WindProfileType
    observed_at_s: Annotated[float, Field(ge=0.0)]
    started_at_s: Annotated[float, Field(ge=0.0)]
    mean_force_n: Annotated[float, Field(ge=0.0)]
    gust_force_n: Annotated[float, Field(ge=0.0)] = 0.0
    direction_rad: float = 0.0
    ramp_duration_s: Annotated[float, Field(gt=0.0)] = 1.0
    period_s: Annotated[float, Field(gt=0.0)] = 1.0
    uncertainty_n: Annotated[float, Field(ge=0.0)] = 0.0


class StabilityInput(BaseModel):
    """Fresh runtime/simulation snapshot required for one repeatable decision."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    evaluated_at_s: Annotated[float, Field(ge=0.0)]
    mast_case: MastMassCase
    extension_m: Annotated[float, Field(ge=0.0)]
    yaw_rad: float
    elevation_rad: Annotated[float, Field(ge=0.0)]
    tank_fill_fraction: Annotated[float, Field(ge=0.0, le=1.0)]
    # The measured chassis tilt (hardware ADR 17): the gravity direction in the
    # chassis frame. The terrain slope is the plan's prior, not this input.
    tilt_roll_rad: float = 0.0
    tilt_pitch_rad: float = 0.0
    tilt_observed_at_s: Annotated[float, Field(ge=0.0)]
    support_observed_at_s: Annotated[float, Field(ge=0.0)]
    support_loads: tuple[SupportLoad, ...]
    wind: WindProfile


class SupportEdgeAcceleration(BaseModel):
    """The horizontal acceleration one support edge can absorb."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    support_edge: tuple[str, str]
    available_acceleration_g: float
    required_acceleration_g: Annotated[float, Field(ge=0.0)]
    margin_g: float


class StabilityAssessment(BaseModel):
    """Interpretable safety result with explicit limits and failure reasons."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    parameter_revision: str
    stable_now: bool
    safe_to_move: bool
    safe_to_clean: bool
    maximum_extension_m: Annotated[float, Field(ge=0.0)]
    maximum_yaw_rad: Annotated[float, Field(ge=0.0)]
    maximum_elevation_rad: Annotated[float, Field(ge=0.0)]
    stability_margin_g: float
    support_edge_accelerations: tuple[SupportEdgeAcceleration, ...]
    limiting_support_edge: tuple[str, str] | None
    wind_force_x_n: float
    wind_force_y_n: float
    reasons: tuple[StabilityReason, ...]


class StabilityReviewScenario(BaseModel):
    """A fixed-seed scenario kept for Milestone 4 review."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scenario_id: Annotated[str, Field(min_length=1)]
    seed: Annotated[int, Field(ge=0)]
    inputs: StabilityInput


class StabilityReviewManifest(BaseModel):
    """Versioned collection of repeatable stability review scenarios."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: Annotated[str, Field(min_length=1)]
    scenarios: tuple[StabilityReviewScenario, ...]
