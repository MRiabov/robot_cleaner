"""Versioned contracts for deterministic stability evaluation."""

from enum import StrEnum
from math import cos, pi, sin
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class MastMassCase(StrEnum):
    """Evidence-backed mast mass cases used during P0 feasibility work."""

    LIGHT = "mast_1_5kg"
    NOMINAL = "mast_5kg"
    HEAVY = "mast_8kg"


class WindProfileKind(StrEnum):
    """Deterministic lateral-wind profiles required by the scenario matrix."""

    MEAN = "mean"
    RAMP = "ramp"
    STEP = "step"
    REPEATED = "repeated"
    DIRECTION_REVERSAL = "direction_reversal"


class MastElevationReference(StrEnum):
    """Reference axis used by a versioned stability parameter set."""

    GROUND_PLANE = "ground_plane"
    VERTICAL_HOME = "vertical_home"


class StabilityReason(StrEnum):
    """Stable, machine-readable reasons that make the gate fail closed."""

    MISSING_SUPPORT_LOAD = "MISSING_SUPPORT_LOAD"
    INSUFFICIENT_SUPPORT_LOAD = "INSUFFICIENT_SUPPORT_LOAD"
    STALE_SUPPORT_LOAD = "STALE_SUPPORT_LOAD"
    STALE_WIND = "STALE_WIND"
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


class MastMassModel(BaseModel):
    """A deliberately simple extension-dependent mast mass approximation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    mass_kg: Annotated[float, Field(gt=0.0)]
    center_fraction: Annotated[float, Field(ge=0.0, le=1.0)] = 0.5


class StabilityParameters(BaseModel):
    """Versioned, explicit feasibility assumptions at the safety boundary."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: Annotated[str, Field(min_length=1)]
    chassis_mass_kg: Annotated[float, Field(gt=0.0)]
    chassis_com_m: Point3D
    tank_capacity_kg: Annotated[float, Field(ge=0.0)]
    tank_com_m: Point3D
    mast_base_m: Point3D
    mast_retracted_length_m: Annotated[float, Field(ge=0.0)]
    mast_cases: dict[MastMassCase, MastMassModel]
    cleaning_head_mass_kg: Annotated[float, Field(ge=0.0)]
    support_points: tuple[SupportPoint, ...]
    minimum_margin_nm: Annotated[float, Field(ge=0.0)]
    minimum_support_load_n: Annotated[float, Field(ge=0.0)]
    maximum_extension_m: Annotated[float, Field(gt=0.0)]
    maximum_yaw_rad: Annotated[float, Field(gt=0.0)]
    maximum_elevation_rad: Annotated[float, Field(gt=0.0)]
    elevation_reference: MastElevationReference = MastElevationReference.GROUND_PLANE
    mobility_max_extension_m: Annotated[float, Field(ge=0.0)] = 0.05
    maximum_slope_rad: Annotated[float, Field(gt=0.0)] = 0.12
    maximum_wind_uncertainty_n: Annotated[float, Field(ge=0.0)] = 10.0
    wind_freshness_s: Annotated[float, Field(gt=0.0)] = 0.5
    support_freshness_s: Annotated[float, Field(gt=0.0)] = 0.5
    gravity_mps2: Annotated[float, Field(gt=0.0)] = 9.81


class SupportLoad(BaseModel):
    """Measured or scenario-provided normal load at a named support, in newtons."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    support_id: Annotated[str, Field(min_length=1)]
    load_n: Annotated[float, Field(ge=0.0)]


class WindProfile(BaseModel):
    """A reproducible mean/gust load profile applied in the ground plane."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    kind: WindProfileKind
    observed_at_s: Annotated[float, Field(ge=0.0)]
    started_at_s: Annotated[float, Field(ge=0.0)]
    mean_force_n: Annotated[float, Field(ge=0.0)]
    gust_force_n: Annotated[float, Field(ge=0.0)] = 0.0
    direction_rad: float = 0.0
    ramp_duration_s: Annotated[float, Field(gt=0.0)] = 1.0
    period_s: Annotated[float, Field(gt=0.0)] = 1.0
    uncertainty_n: Annotated[float, Field(ge=0.0)] = 0.0


class StabilityInput(BaseModel):
    """Fresh runtime/simulation state required for one deterministic decision."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    evaluated_at_s: Annotated[float, Field(ge=0.0)]
    mast_case: MastMassCase
    extension_m: Annotated[float, Field(ge=0.0)]
    yaw_rad: float
    elevation_rad: Annotated[float, Field(ge=0.0)]
    tank_fill_fraction: Annotated[float, Field(ge=0.0, le=1.0)]
    slope_roll_rad: float = 0.0
    slope_pitch_rad: float = 0.0
    support_observed_at_s: Annotated[float, Field(ge=0.0)]
    support_loads: tuple[SupportLoad, ...]
    wind: WindProfile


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
    stability_margin_nm: float
    limiting_support_edge: tuple[str, str] | None
    wind_force_x_n: float
    wind_force_y_n: float
    reasons: tuple[StabilityReason, ...]


class StabilityReviewScenario(BaseModel):
    """A fixed-seed scenario retained as Milestone 4 review evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scenario_id: Annotated[str, Field(min_length=1)]
    seed: Annotated[int, Field(ge=0)]
    inputs: StabilityInput


class StabilityReviewManifest(BaseModel):
    """Versioned collection of deterministic stability evidence scenarios."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: Annotated[str, Field(min_length=1)]
    scenarios: tuple[StabilityReviewScenario, ...]


def sample_wind(profile: WindProfile, at_s: float) -> tuple[float, float]:
    """Sample a versioned ground-plane wind profile in the robot frame."""
    elapsed_s = max(0.0, at_s - profile.started_at_s)
    gust = profile.gust_force_n
    direction = profile.direction_rad
    if profile.kind is WindProfileKind.MEAN:
        magnitude = profile.mean_force_n
    elif profile.kind is WindProfileKind.RAMP:
        magnitude = profile.mean_force_n + gust * min(
            1.0, elapsed_s / profile.ramp_duration_s
        )
    elif profile.kind is WindProfileKind.STEP:
        magnitude = profile.mean_force_n + (
            gust if elapsed_s >= profile.ramp_duration_s else 0.0
        )
    elif profile.kind is WindProfileKind.REPEATED:
        phase = (elapsed_s % profile.period_s) / profile.period_s
        magnitude = profile.mean_force_n + (gust if phase < 0.5 else 0.0)
    else:
        magnitude = profile.mean_force_n + gust
        if elapsed_s >= profile.ramp_duration_s:
            direction += pi
    return magnitude * cos(direction), magnitude * sin(direction)
