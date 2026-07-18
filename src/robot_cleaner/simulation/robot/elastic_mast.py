"""Simulator-neutral R3E elastic telescopic-mast mechanics contracts."""

from dataclasses import dataclass, field, replace
from enum import StrEnum
from math import cos, isfinite, pi, sin

from pydantic import BaseModel, ConfigDict, Field


class ElasticMastRepresentation(StrEnum):
    """Selected P0 mechanics abstraction."""

    REDUCED_RIGID_BEAM = "reduced_rigid_beam"


class ElasticMastFaultCode(StrEnum):
    """Deterministic failure reasons exposed outside Genesis."""

    EXCESSIVE_DEFLECTION = "excessive_deflection"
    INVALID_MECHANICS = "invalid_mechanics"
    NON_RECOVERY = "non_recovery"


@dataclass(frozen=True)
class ElasticMastStageParameters:
    """One pultruded carbon-fibre telescope tube (P0 estimate)."""

    name: str
    outside_diameter_m: float
    wall_thickness_m: float = 0.001
    tube_length_m: float = 1.5
    effective_modulus_pa: float = 125.0e9
    density_kg_m3: float = 1550.0

    def __post_init__(self) -> None:
        values = (
            self.outside_diameter_m,
            self.wall_thickness_m,
            self.tube_length_m,
            self.effective_modulus_pa,
            self.density_kg_m3,
        )
        if (
            not self.name
            or any(not isfinite(value) or value <= 0.0 for value in values)
            or 2.0 * self.wall_thickness_m >= self.outside_diameter_m
        ):
            raise ValueError("invalid elastic-mast tube parameters")

    @property
    def inside_diameter_m(self) -> float:
        return self.outside_diameter_m - 2.0 * self.wall_thickness_m

    @property
    def area_m2(self) -> float:
        return pi / 4.0 * (self.outside_diameter_m**2 - self.inside_diameter_m**2)

    @property
    def second_moment_m4(self) -> float:
        return pi / 64.0 * (self.outside_diameter_m**4 - self.inside_diameter_m**4)

    @property
    def bending_rigidity_nm2(self) -> float:
        return self.effective_modulus_pa * self.second_moment_m4

    @property
    def mass_kg(self) -> float:
        return self.area_m2 * self.tube_length_m * self.density_kg_m3


def _default_stages() -> tuple[ElasticMastStageParameters, ...]:
    return tuple(
        ElasticMastStageParameters(name=f"stage_{index + 1}", outside_diameter_m=od)
        for index, od in enumerate((0.050, 0.044, 0.038, 0.032, 0.026))
    )


@dataclass(frozen=True)
class ElasticMastParameters:
    """Versioned geometry, load envelope, damping, and solver inputs."""

    revision: str = "m3-r3e-reduced-beam-v1"
    representation: ElasticMastRepresentation = (
        ElasticMastRepresentation.REDUCED_RIGID_BEAM
    )
    seed: int = 41
    timestep_s: float = 0.002
    contracted_length_m: float = 1.5
    maximum_extension_m: float = 5.0
    segment_count: int = 26
    pole_assembly_mass_kg: float = 1.5
    head_payload_mass_kg: float = 0.5
    root_elevation_deg: float = 20.0
    damping_ratio: float = 0.70
    reference_lateral_load_n: float = 5.0
    maximum_validated_load_n: float = 10.0
    maximum_head_deflection_m: float = 0.35
    maximum_curvature_rad_m: float = 0.08
    recovery_tolerance_m: float = 0.010
    residual_speed_m_s: float = 0.010
    settle_time_s: float = 5.0
    load_time_s: float = 5.0
    recovery_time_s: float = 5.0
    stages: tuple[ElasticMastStageParameters, ...] = _default_stages()

    def __post_init__(self) -> None:
        positive = (
            self.timestep_s,
            self.contracted_length_m,
            self.maximum_extension_m,
            self.pole_assembly_mass_kg,
            self.head_payload_mass_kg,
            self.damping_ratio,
            self.reference_lateral_load_n,
            self.maximum_validated_load_n,
            self.maximum_head_deflection_m,
            self.maximum_curvature_rad_m,
            self.recovery_tolerance_m,
            self.residual_speed_m_s,
            self.settle_time_s,
            self.load_time_s,
            self.recovery_time_s,
        )
        if (
            not self.revision
            or self.seed < 0
            or self.segment_count < 4
            or len(self.stages) != 5
            or any(not isfinite(value) or value <= 0.0 for value in positive)
            or self.reference_lateral_load_n > self.maximum_validated_load_n
            or any(
                abs(stage.tube_length_m - self.contracted_length_m) > 1.0e-9
                for stage in self.stages
            )
            or self.physical_tube_mass_kg > self.pole_assembly_mass_kg
        ):
            raise ValueError("invalid R3E elastic-mast parameters")

    @property
    def full_length_m(self) -> float:
        return self.contracted_length_m + self.maximum_extension_m

    @property
    def physical_tube_mass_kg(self) -> float:
        return sum(stage.mass_kg for stage in self.stages)

    def validate_extension(self, extension_m: float) -> None:
        if (
            not isfinite(extension_m)
            or extension_m < 0.0
            or extension_m > self.maximum_extension_m
        ):
            raise ValueError("extension is outside the R3E envelope")

    def active_stages_at(
        self, axial_position_m: float, extension_m: float
    ) -> tuple[int, ...]:
        """Return tube indexes present at an axial station, including overlaps."""
        self.validate_extension(extension_m)
        length = self.contracted_length_m + extension_m
        if not isfinite(axial_position_m) or not 0.0 <= axial_position_m <= length:
            raise ValueError("axial position is outside the represented mast")
        stage_travel = extension_m / (len(self.stages) - 1)
        return tuple(
            index
            for index, stage in enumerate(self.stages)
            if index * stage_travel - 1.0e-12
            <= axial_position_m
            <= index * stage_travel + stage.tube_length_m + 1.0e-12
        )

    def bending_rigidity_at(self, axial_position_m: float, extension_m: float) -> float:
        return sum(
            self.stages[index].bending_rigidity_nm2
            for index in self.active_stages_at(axial_position_m, extension_m)
        )


@dataclass(frozen=True)
class ElasticMastLoadCase:
    """Named tip/contact and distributed hose loads in two transverse axes."""

    name: str
    brush_contact_force_n: tuple[float, float] = (2.0, 0.0)
    lateral_tip_force_n: tuple[float, float] = (0.0, 3.0)
    hose_drag_force_n_m: tuple[float, float] = (0.0, 0.15)

    def __post_init__(self) -> None:
        if not self.name or any(
            not isfinite(value)
            for vector in (
                self.brush_contact_force_n,
                self.lateral_tip_force_n,
                self.hose_drag_force_n_m,
            )
            for value in vector
        ):
            raise ValueError("invalid elastic-mast load case")

    @property
    def tip_force_n(self) -> tuple[float, float]:
        return tuple(
            contact + lateral
            for contact, lateral in zip(
                self.brush_contact_force_n, self.lateral_tip_force_n, strict=True
            )
        )


class ElasticMastObservation(BaseModel):
    """Simulator-neutral measured mast state at one evidence boundary."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    phase: str
    simulation_time_s: float = Field(ge=0.0)
    extension_m: float = Field(ge=0.0)
    head_position_m: tuple[float, float, float]
    deflection_from_gravity_m: tuple[float, float, float]
    deflection_magnitude_m: float = Field(ge=0.0)
    maximum_curvature_rad_m: float = Field(ge=0.0)
    head_speed_m_s: float = Field(ge=0.0)
    finite: bool


class ElasticMastFault(BaseModel):
    """Structured fail-closed R3E mechanics fault."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: ElasticMastFaultCode
    detail: str


def _default_runtime_beam() -> ElasticMastParameters:
    reference = ElasticMastParameters()
    return replace(
        reference,
        revision="m3-r5e-powered-mast-beam-v1",
        pole_assembly_mass_kg=5.0,
        stages=tuple(
            replace(stage, wall_thickness_m=0.002) for stage in reference.stages
        ),
    )


@dataclass(frozen=True)
class RuntimeElasticMastParameters:
    """R5E static condensation and integrated-runtime parameters."""

    revision: str = "m3-r5e-stage-condensation-v1"
    beam: ElasticMastParameters = field(default_factory=_default_runtime_beam)
    timestep_s: float = 0.002
    bend_station_count: int = 5
    stage_masses_kg: tuple[float, ...] = (2.5, 0.8, 0.7, 0.6, 0.4)
    stiffness_table_intervals: int = 100
    stiffness_update_tolerance_m: float = 0.005
    excessive_deflection_confirmation_s: float = 0.25

    def __post_init__(self) -> None:
        if (
            not self.revision
            or not isfinite(self.timestep_s)
            or self.timestep_s <= 0.0
            or self.bend_station_count != len(self.beam.stages)
            or len(self.stage_masses_kg) != self.bend_station_count
            or any(
                not isfinite(value) or value <= 0.0 for value in self.stage_masses_kg
            )
            or self.stiffness_table_intervals < 10
            or not isfinite(self.stiffness_update_tolerance_m)
            or self.stiffness_update_tolerance_m <= 0.0
            or not isfinite(self.excessive_deflection_confirmation_s)
            or self.excessive_deflection_confirmation_s <= 0.0
        ):
            raise ValueError("invalid R5E runtime elastic-mast parameters")


class RuntimeElasticMastObservation(BaseModel):
    """Aggregate R5E state with no simulator-local indexes."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: str
    simulation_time_s: float = Field(ge=0.0)
    extension_m: float = Field(ge=0.0)
    deflection_from_rigid_axis_m: tuple[float, float, float]
    deflection_magnitude_m: float = Field(ge=0.0)
    maximum_reduced_curvature_rad_m: float = Field(ge=0.0)
    estimated_head_speed_m_s: float = Field(ge=0.0)
    applied_wind_force_robot_n: tuple[float, float] = (0.0, 0.0)
    applied_wind_force_mast_n: tuple[float, float] = (0.0, 0.0)
    state_valid: bool
    faults: tuple[ElasticMastFaultCode, ...] = ()


def wind_force_in_mast_frame(
    wind_force_robot_n: tuple[float, float],
    *,
    mast_yaw_rad: float,
    elevation_tilt_rad: float,
) -> tuple[float, float]:
    """Rotate robot-ground-plane force into the mast's transverse X/Y axes."""
    force_x, force_y = wind_force_robot_n
    values = (force_x, force_y, mast_yaw_rad, elevation_tilt_rad)
    if any(not isfinite(value) for value in values):
        raise ValueError("wind transform inputs must be finite")
    yaw_x = cos(mast_yaw_rad) * force_x + sin(mast_yaw_rad) * force_y
    yaw_y = -sin(mast_yaw_rad) * force_x + cos(mast_yaw_rad) * force_y
    return cos(elevation_tilt_rad) * yaw_x, yaw_y


def runtime_condensed_stiffnesses_nm_rad(
    parameters: RuntimeElasticMastParameters,
    *,
    extension_m: float,
    integration_slices: int = 1024,
) -> tuple[float, ...]:
    """Condense beam tip compliance equally across fixed runtime stations.

    Equal tip-compliance allocation keeps every fixed-topology station finite at
    contracted reach while exactly preserving the overlap-aware static tip
    compliance for a transverse tip load.
    """
    parameters.beam.validate_extension(extension_m)
    if integration_slices <= 0:
        raise ValueError("invalid R5E compliance integration")
    unit_deflection = analytical_tip_deflection_m(
        parameters.beam,
        extension_m=extension_m,
        tip_load_n=1.0,
        integration_slices=integration_slices,
    )
    length = parameters.beam.contracted_length_m + extension_m
    travel = extension_m / (parameters.bend_station_count - 1)
    compliance_per_station = unit_deflection / parameters.bend_station_count
    return tuple(
        (length - index * travel) ** 2 / compliance_per_station
        for index in range(parameters.bend_station_count)
    )


def runtime_condensed_damping_nms_rad(
    parameters: RuntimeElasticMastParameters,
    *,
    extension_m: float,
    stiffnesses_nm_rad: tuple[float, ...],
) -> tuple[float, ...]:
    """Return modal damping estimates from represented downstream inertia."""
    parameters.beam.validate_extension(extension_m)
    if len(stiffnesses_nm_rad) != parameters.bend_station_count:
        raise ValueError("R5E stiffness count does not match bend stations")
    length = parameters.beam.contracted_length_m + extension_m
    travel = extension_m / (parameters.bend_station_count - 1)
    damping: list[float] = []
    for index, stiffness in enumerate(stiffnesses_nm_rad):
        root = index * travel
        inertia = parameters.beam.head_payload_mass_kg * (length - root) ** 2
        for downstream in range(index, parameters.bend_station_count):
            center = downstream * travel + parameters.beam.contracted_length_m / 2.0
            inertia += parameters.stage_masses_kg[downstream] * (center - root) ** 2
        damping.append(
            2.0 * parameters.beam.damping_ratio * (stiffness * inertia) ** 0.5
        )
    return tuple(damping)


def analytical_tip_deflection_m(
    parameters: ElasticMastParameters,
    *,
    extension_m: float,
    tip_load_n: float,
    integration_slices: int = 4096,
) -> float:
    """Euler-Bernoulli stepped-beam reference for a transverse tip load."""
    parameters.validate_extension(extension_m)
    if not isfinite(tip_load_n) or tip_load_n < 0.0 or integration_slices <= 0:
        raise ValueError("invalid analytical elastic-mast load")
    length = parameters.contracted_length_m + extension_m
    dx = length / integration_slices
    compliance = 0.0
    for index in range(integration_slices):
        x = (index + 0.5) * dx
        compliance += (length - x) ** 2 / parameters.bending_rigidity_at(x, extension_m)
    return tip_load_n * compliance * dx


def analytical_load_case_deflection_m(
    parameters: ElasticMastParameters,
    *,
    extension_m: float,
    load_case: ElasticMastLoadCase,
    integration_slices: int = 4096,
) -> float:
    """Stepped-beam reference for combined tip and uniform distributed loads."""
    parameters.validate_extension(extension_m)
    if integration_slices <= 0:
        raise ValueError("invalid analytical elastic-mast integration")
    length = parameters.contracted_length_m + extension_m
    dx = length / integration_slices
    component_deflections = [0.0, 0.0]
    for index in range(integration_slices):
        x = (index + 0.5) * dx
        arm = length - x
        rigidity = parameters.bending_rigidity_at(x, extension_m)
        for axis in range(2):
            moment = (
                load_case.tip_force_n[axis] * arm
                + load_case.hose_drag_force_n_m[axis] * arm**2 / 2.0
            )
            component_deflections[axis] += moment * arm / rigidity * dx
    return (component_deflections[0] ** 2 + component_deflections[1] ** 2) ** 0.5
