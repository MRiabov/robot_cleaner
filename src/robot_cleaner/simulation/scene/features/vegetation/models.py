"""Vegetation content models: the procedural form and its bounded mesh."""

from __future__ import annotations

from enum import StrEnum
from functools import cached_property
from typing import Annotated, Literal

from pydantic import Field

from robot_cleaner.shared.geometry.primitives.primitives import Transform3D, Vec3
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.geometry import TriangleMeshGeometry


class VegetationForm(StrEnum):
    """Low-resolution procedural forms that remain recognisable after decimation."""

    TRUNK = "TRUNK"
    ROOT = "ROOT"
    BRANCH = "BRANCH"
    CANOPY = "CANOPY"
    HEDGE = "HEDGE"
    SHRUB = "SHRUB"
    TOPIARY = "TOPIARY"
    PLANT = "PLANT"


class VegetationGeometry(BoxGeometry):
    """Conservative bounds plus one deterministic recognisable vegetation mesh."""

    geometry_type: Literal["VEGETATION"] = "VEGETATION"  # pyrefly: ignore[bad-override] — a discriminated-union variant narrows the base tag.
    form: VegetationForm
    variation_seed: Annotated[int, Field(ge=0)]

    @cached_property
    def shared_geometry(self) -> TriangleMeshGeometry:  # type: ignore[reportIncompatibleMethodOverride]
        """Compile the bounded form through the shared triangle-mesh vocabulary."""
        from robot_cleaner.simulation.scene.features.vegetation.vegetation_mesh import (
            build_vegetation_mesh,
        )

        return build_vegetation_mesh(
            form=self.form.value,
            size_m=(self.size_x_m, self.size_y_m, self.size_z_m),
            variation_seed=self.variation_seed,
            transform=Transform3D(
                translation=Vec3(
                    x_m=self.center_x_m,
                    y_m=self.center_y_m,
                    z_m=self.center_z_m,
                ),
                roll_deg=self.roll_deg,
                pitch_deg=self.pitch_deg,
                yaw_deg=self.yaw_deg,
            ),
        )
