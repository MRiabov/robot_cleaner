"""Terrain content models: the ground family and its vertical extent."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.scene.infrastructure.geometry import (
    GeometryValidationError,
    GeometryValidationReason,
)


class ElevationBand(BaseModel):
    """Inclusive vertical extent used by terrain and region placement contracts."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    minimum_z_m: float
    maximum_z_m: float

    @model_validator(mode="after")
    def validate_order(self) -> "ElevationBand":
        if self.maximum_z_m < self.minimum_z_m:
            raise GeometryValidationError(
                GeometryValidationReason.REVERSED_ELEVATION_BAND
            )
        return self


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
        """Require a rectangular grid suitable for Genesis height-field input."""
        if len(self.height_samples) < 2 or len(self.height_samples[0]) < 2:
            raise ValueError("terrain height field must contain at least a 2 by 2 grid")
        width = len(self.height_samples[0])
        if any(len(row) != width for row in self.height_samples):
            raise ValueError("terrain height field rows must have equal width")
        return self

    def height_at_m(self, x_m: float, y_m: float) -> float:
        """Return the nearest sample of the repeatable terrain field in metres."""
        x_index = round((x_m - self.origin_x_m) / self.horizontal_scale_m)
        y_index = round((y_m - self.origin_y_m) / self.horizontal_scale_m)
        x_index = min(max(x_index, 0), len(self.height_samples) - 1)
        y_index = min(max(y_index, 0), len(self.height_samples[0]) - 1)
        return self.height_samples[x_index][y_index] * self.vertical_scale_m


class ResidentialTerrainProfile(BaseModel):
    """Neutral selection and support intent for a residential ground family.

    This is deliberately a semantic request, not a Genesis morph configuration.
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
    # Requested signed terrain-severity band. Positive values raise the house
    # above the road and negative values lower it. For steep frontages the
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
