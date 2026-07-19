"""Simulator-neutral R4 brush capability and parameter contracts."""

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite


class BrushCapabilityMode(StrEnum):
    """Whether an environment carries cleaning-contact physics."""

    VISUAL_ONLY = "visual_only"
    SOFT_CONTACT = "soft_contact"


@dataclass(frozen=True)
class BrushParameters:
    """Versioned R4 geometry, compliance, timing, and acceptance inputs."""

    revision: str = "m3-r4-pbd-brush-v2"
    seed: int = 41
    timestep_s: float = 0.002
    particle_size_m: float = 0.050
    brush_size_m: tuple[float, float, float] = (0.060, 0.350, 0.120)
    brush_center_in_head_m: tuple[float, float, float] = (0.135, 0.0, 0.0)
    backing_layer_thickness_m: float = 0.026
    density_kg_m3: float = 115.0
    static_friction: float = 0.45
    kinetic_friction: float = 0.35
    stretch_compliance_m_n: float = 2.0e-5
    bending_compliance_rad_n: float = 2.0e-5
    volume_compliance_m3_n: float = 2.0e-5
    stretch_relaxation: float = 0.2
    bending_relaxation: float = 0.2
    volume_relaxation: float = 0.2
    stretch_iterations: int = 4
    bending_iterations: int = 1
    volume_iterations: int = 2
    rest_elevation_rad: float = 0.08
    contact_elevation_rad: float = 0.099
    approach_velocity_rad_s: float = 0.01
    pane_gap_at_rest_m: float = 0.006
    pane_thickness_m: float = 0.020
    pane_size_yz_m: tuple[float, float] = (0.60, 0.50)
    settle_time_s: float = 0.5
    hold_time_s: float = 0.5
    recovery_time_s: float = 1.0
    minimum_compression_m: float = 0.002
    maximum_compression_m: float = 0.020
    minimum_carrier_clearance_m: float = 0.002
    maximum_recovery_error_m: float = 0.002
    maximum_attachment_error_m: float = 0.001
    maximum_particles: int = 500
    maximum_base_drift_m: float = 0.02
    maximum_tilt_rad: float = 0.08726646259971647

    def __post_init__(self) -> None:
        positive = (
            self.timestep_s,
            self.particle_size_m,
            *self.brush_size_m,
            self.backing_layer_thickness_m,
            self.density_kg_m3,
            self.static_friction,
            self.kinetic_friction,
            self.stretch_compliance_m_n,
            self.bending_compliance_rad_n,
            self.volume_compliance_m3_n,
            self.stretch_relaxation,
            self.bending_relaxation,
            self.volume_relaxation,
            self.approach_velocity_rad_s,
            self.pane_gap_at_rest_m,
            self.pane_thickness_m,
            *self.pane_size_yz_m,
            self.settle_time_s,
            self.hold_time_s,
            self.recovery_time_s,
            self.minimum_compression_m,
            self.maximum_compression_m,
            self.minimum_carrier_clearance_m,
            self.maximum_recovery_error_m,
            self.maximum_attachment_error_m,
            self.maximum_base_drift_m,
            self.maximum_tilt_rad,
        )
        if (
            self.seed < 0
            or any(not isfinite(value) or value <= 0.0 for value in positive)
            or self.particle_size_m < 0.015
            or self.backing_layer_thickness_m >= self.brush_size_m[0]
            or not 0.0 <= self.rest_elevation_rad < self.contact_elevation_rad <= 0.61
            or self.minimum_compression_m >= self.maximum_compression_m
            or self.maximum_particles <= 0
            or min(
                self.stretch_iterations,
                self.bending_iterations,
                self.volume_iterations,
            )
            <= 0
        ):
            raise ValueError("invalid R4 brush parameters")
