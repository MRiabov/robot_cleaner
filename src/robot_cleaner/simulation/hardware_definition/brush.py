"""Simulator-neutral R4 brush capability and parameter contracts."""

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite, radians, sin, sqrt

# Where the tufts stand on the bed: rows across the curved face, columns along the
# carrier axis, and one row on each end face, perpendicular to that axis.
CURVED_FACE_TUFT_ROWS = 5
CURVED_FACE_TUFT_COLUMNS = 6
END_FACE_TUFT_COLUMNS = 5
# Half the carrier's length along its axis, to the outermost tuft column.
BED_HALF_LENGTH_M = 0.18


class BrushCapabilityMode(StrEnum):
    """Whether a scene carries cleaning-contact physics."""

    VISUAL_ONLY = "visual_only"
    SOFT_CONTACT = "soft_contact"


@dataclass(frozen=True)
class BrushParameters:
    """Versioned R4 geometry, compliance, timing, and acceptance inputs."""

    revision: str = "m3-r4-pbd-brush-v1"
    seed: int = 41
    timestep_s: float = 0.002
    particle_size_m: float = 0.050
    brush_size_m: tuple[float, float, float] = (0.060, 0.380, 0.120)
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
    # The design point the plan's swath is drawn at; the run credits the
    # compression it actually holds.
    design_compression_m: float = 0.005
    minimum_carrier_clearance_m: float = 0.002
    maximum_recovery_error_m: float = 0.002
    maximum_attachment_error_m: float = 0.001
    # ROB-006's tuft budget: the bed's tuft count is fixed by the row and
    # column arrangement above, and this is the ceiling it may use.
    maximum_tufts: int = 40
    maximum_base_drift_m: float = 0.02
    maximum_tilt_rad: float = 0.08726646259971647
    # The convex bed. The tips lie on a quarter cylinder of `tip_radius_m`
    # centred behind the head face, standing `bristle_length_m` radially off a
    # `root_radius_m` carrier, with tufts on the curved face and on both end
    # faces (hardware ADR 12). `brush_face_standoff_m` keeps a tip at the head
    # face where earlier mechanism measurements found it.
    tip_radius_m: float = 0.127
    root_radius_m: float = 0.0508
    bristle_length_m: float = 0.0762
    carrier_arc_deg: float = 90.0
    brush_face_standoff_m: float = 0.10
    tuft_slide_travel_m: float = 0.030
    tuft_sphere_radius_m: float = 0.006
    end_face_tufts: bool = True
    # The end rows stand on the end faces but lean toward the pane: a bristle
    # points at the glass, not along the carrier axis. The fan is the angle off
    # the front normal, outward at each end.
    end_face_tuft_fan_deg: float = 20.0
    tuft_stiffness_n_m: float = 100.0
    tuft_damping_ratio: float = 0.5

    @property
    def bed_arc_length_m(self) -> float:
        """Return the tip envelope's arc length over the carrier sector."""
        return self.tip_radius_m * radians(self.carrier_arc_deg)

    @property
    def bed_chord_m(self) -> float:
        """Return the tip envelope's chord over the carrier sector."""
        return 2.0 * self.tip_radius_m * sin(radians(self.carrier_arc_deg) / 2.0)

    @property
    def tuft_count(self) -> int:
        """Return how many tufts the bed carries."""
        curved = CURVED_FACE_TUFT_ROWS * CURVED_FACE_TUFT_COLUMNS
        return curved + (2 * END_FACE_TUFT_COLUMNS if self.end_face_tufts else 0)

    @property
    def design_swath_width_m(self) -> float:
        """Return the plan's horizontal swath: the bed's length along its axis."""
        return 2.0 * BED_HALF_LENGTH_M

    @property
    def design_swath_height_m(self) -> float:
        """Return the plan's vertical swath at the design compression."""
        return self.engaged_width_m(self.design_compression_m)

    def engaged_width_m(self, compression_m: float) -> float:
        """Return the engaged width the bed puts on a pane at a compression.

        The tips lie on an arc of radius `tip_radius_m`, so a flat pane meets
        them over `2*sqrt(2*R*delta)` — the chord of the arc within `delta` of
        the tangent plane. It is the swath a pane-coverage plan may credit, and
        it is not the carrier's nominal size.
        """
        if compression_m <= 0.0:
            return 0.0
        return 2.0 * sqrt(2.0 * self.tip_radius_m * compression_m)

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
            self.design_compression_m,
            self.minimum_carrier_clearance_m,
            self.maximum_recovery_error_m,
            self.maximum_attachment_error_m,
            self.maximum_base_drift_m,
            self.maximum_tilt_rad,
            self.tip_radius_m,
            self.root_radius_m,
            self.bristle_length_m,
            self.carrier_arc_deg,
            self.brush_face_standoff_m,
            self.tuft_slide_travel_m,
            self.tuft_sphere_radius_m,
            self.tuft_stiffness_n_m,
            self.tuft_damping_ratio,
            self.end_face_tuft_fan_deg,
        )
        if (
            self.seed < 0
            or any(not isfinite(value) or value <= 0.0 for value in positive)
            or self.particle_size_m < 0.015
            or self.backing_layer_thickness_m >= self.brush_size_m[0]
            or not 0.0 <= self.rest_elevation_rad < self.contact_elevation_rad <= 1.047
            or not self.minimum_compression_m
            <= self.design_compression_m
            <= self.maximum_compression_m
            or self.maximum_tufts <= 0
            or abs(self.root_radius_m + self.bristle_length_m - self.tip_radius_m)
            > 1.0e-9
            or not 0.0 < self.carrier_arc_deg <= 180.0
            or self.tuft_slide_travel_m >= self.bristle_length_m
            or not 0.0 < self.end_face_tuft_fan_deg < 90.0
            or min(
                self.stretch_iterations,
                self.bending_iterations,
                self.volume_iterations,
            )
            <= 0
        ):
            raise ValueError("invalid R4 brush parameters")
        if self.tuft_count > self.maximum_tufts:
            raise ValueError("brush tuft count exceeds the declared budget")
