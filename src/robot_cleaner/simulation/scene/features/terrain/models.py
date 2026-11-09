"""Terrain content models: the ground family and its vertical extent."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.scene.infrastructure.geometry import (
    GeometryValidationError,
    GeometryValidationReason,
)


class VerticalExtentBand(BaseModel):
    """Inclusive vertical extent band used by terrain and region placement."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    minimum_z_m: float
    maximum_z_m: float

    @model_validator(mode="after")
    def validate_order(self) -> "VerticalExtentBand":
        if self.maximum_z_m < self.minimum_z_m:
            raise GeometryValidationError(
                GeometryValidationReason.REVERSED_VERTICAL_EXTENT_BAND
            )
        return self

    def overlaps(self, other: "VerticalExtentBand") -> bool:
        return (
            self.minimum_z_m <= other.maximum_z_m
            and other.minimum_z_m <= self.maximum_z_m
        )


class HeightFieldTerrain(BaseModel):
    """Repeatable local-frame terrain sampled for rendering and collision.

    Samples are signed integral height units.  `vertical_scale_m` converts them
    into metres, keeping the scene manifest compact and avoiding simulator
    specific terrain handles in policy code.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    origin_x_m: float
    origin_y_m: float
    horizontal_scale_m: Annotated[float, Field(gt=0.0)]
    vertical_scale_m: Annotated[float, Field(gt=0.0)]
    height_samples: tuple[tuple[int, ...], ...]

    @model_validator(mode="after")
    def validate_height_samples(self) -> "HeightFieldTerrain":
        """Require a rectangular grid suitable for backend height-field input."""
        if len(self.height_samples) < 2 or len(self.height_samples[0]) < 2:
            raise ValueError("terrain height field must contain at least a 2 by 2 grid")
        width = len(self.height_samples[0])
        if any(len(row) != width for row in self.height_samples):
            raise ValueError("terrain height field rows must have equal width")
        return self

    def height_at_m(self, x_m: float, y_m: float) -> float:
        """Return the ground height at one plan position, in metres.

        The sampled grid is the backends' piecewise-linear ground, so a support
        query interpolates between its four surrounding samples. Reading the
        nearest sample instead turned a continuous frontage grade into a
        half-metre staircase, which a four-wheel support check reads as a step
        and a foundation reads as a height error. Outside the grid the nearest
        edge sample is held rather than extrapolated.
        """
        column = (x_m - self.origin_x_m) / self.horizontal_scale_m
        row = (y_m - self.origin_y_m) / self.horizontal_scale_m
        last_column = len(self.height_samples) - 1
        last_row = len(self.height_samples[0]) - 1
        left_index = min(max(int(column // 1), 0), max(last_column - 1, 0))
        bottom_index = min(max(int(row // 1), 0), max(last_row - 1, 0))
        left_fraction = min(max(column - left_index, 0.0), 1.0)
        bottom_fraction = min(max(row - bottom_index, 0.0), 1.0)
        right_index = min(left_index + 1, last_column)
        top_index = min(bottom_index + 1, last_row)
        bottom_left = self.height_samples[left_index][bottom_index]
        bottom_right = self.height_samples[right_index][bottom_index]
        top_left = self.height_samples[left_index][top_index]
        top_right = self.height_samples[right_index][top_index]
        height_samples = (
            bottom_left * (1.0 - left_fraction) * (1.0 - bottom_fraction)
            + bottom_right * left_fraction * (1.0 - bottom_fraction)
            + top_left * (1.0 - left_fraction) * bottom_fraction
            + top_right * left_fraction * bottom_fraction
        )
        return height_samples * self.vertical_scale_m


class FrontageGroundProfile(BaseModel):
    """The road-to-house-pad ground the height map carries.

    Every sample inside the active lot is the frontage ground: the street keeps
    the job-site datum, the public footpath strip in front of the lot sits at
    the road level, and the property owner's ground climbs from there to the
    house pad. The same profile places the house, the hardscape, and the garden
    components, so none of them can be buried or left floating by a grade.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    lot_minimum_x_m: float
    lot_maximum_x_m: float
    road_upper_edge_y_m: float
    apron_end_y_m: float
    house_pad_y_m: float
    pad_apron_y_m: float
    road_surface_height_m: float
    house_pad_height_m: float
    entrance_corridor_x_min_m: float | None = None
    entrance_corridor_x_max_m: float | None = None

    @model_validator(mode="after")
    def validate_datums(self) -> "FrontageGroundProfile":
        if self.lot_maximum_x_m <= self.lot_minimum_x_m:
            raise ValueError("frontage ground requires a positive lot x span")
        if not self.road_upper_edge_y_m <= self.apron_end_y_m < self.pad_apron_y_m:
            raise ValueError("frontage ground datums must increase from road to pad")
        if not (self.road_upper_edge_y_m <= self.apron_end_y_m < self.house_pad_y_m):
            raise ValueError("frontage ground datums must increase from road to pad")
        if (self.entrance_corridor_x_min_m is None) is not (
            self.entrance_corridor_x_max_m is None
        ):
            raise ValueError("entrance corridor needs both x bounds")
        if (
            self.entrance_corridor_x_min_m is not None
            and self.entrance_corridor_x_max_m is not None
            and self.entrance_corridor_x_max_m <= self.entrance_corridor_x_min_m
        ):
            raise ValueError("entrance corridor needs a positive x span")
        return self

    def height_at_m(self, x_m: float, y_m: float) -> float:
        """Return the ground height under one plan position, in metres.

        The level apron carries the frontage strip the robot can stand on. The
        house sits on a level platform that reaches forward to the window
        approach strip; the entrance corridor keeps its own climb so the stairs
        and terraces remain the only way up.
        """
        if not self.lot_minimum_x_m <= x_m <= self.lot_maximum_x_m:
            return 0.0
        if y_m <= self.road_upper_edge_y_m:
            return 0.0
        if y_m <= self.apron_end_y_m:
            return self.road_surface_height_m
        ramp_end_y_m = (
            self.house_pad_y_m
            if self._inside_entrance_corridor(x_m)
            else self.pad_apron_y_m
        )
        if y_m >= ramp_end_y_m:
            return self.house_pad_height_m
        fraction = (y_m - self.apron_end_y_m) / (ramp_end_y_m - self.apron_end_y_m)
        return self.road_surface_height_m + fraction * (
            self.house_pad_height_m - self.road_surface_height_m
        )

    def _inside_entrance_corridor(self, x_m: float) -> bool:
        """Return whether x falls in the stair corridor cut through the pad."""
        return (
            self.entrance_corridor_x_min_m is not None
            and self.entrance_corridor_x_max_m is not None
            and self.entrance_corridor_x_min_m <= x_m <= self.entrance_corridor_x_max_m
        )


class ResidentialTerrainProfile(BaseModel):
    """Neutral selection and support intent for a residential ground family.

    This is deliberately a semantic request, not a backend morph configuration.
    A simulator adapter maps the named case and difficulty to a pinned terrain
    family, then records the resulting :class:`HeightFieldTerrain` samples.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    profile_id: Annotated[str, Field(min_length=1)]
    terrain_case: Annotated[str, Field(min_length=1)]
    difficulty: Annotated[int, Field(ge=0, le=3)]
    generation_seed: Annotated[int, Field(ge=0)]
    support_intent: Annotated[str, Field(min_length=1)]
    frontage_grade_case: Annotated[str, Field(min_length=1)]
    # Requested signed frontage grade in degrees. Positive values raise the
    # house above the road and negative values lower it. For steep frontages the
    # realized house-to-road elevation is capped in magnitude; the manifest keeps
    # the resulting signed macro grade separately from this request.
    frontage_grade_deg: Annotated[float, Field(ge=-30.0, le=30.0)]
    frontage_transition: Annotated[str, Field(min_length=1)]
    frontage_target_rise_m: float | None = None
    frontage_elevation_cap_m: Annotated[float | None, Field(gt=0.0)] = None
    frontage_road_datum_y_m: float | None = None
    frontage_house_pad_datum_y_m: float | None = None
    frontage_road_surface_height_m: float | None = None
    frontage_road_base_height_m: float | None = None
    frontage_road_lower_edge_y_m: float | None = None
    frontage_road_upper_edge_y_m: float | None = None
    frontage_access_start_y_m: float | None = None
    frontage_grid_resolution_m: float | None = None
    frontage_grid_adjustment_m: float = 0.0
