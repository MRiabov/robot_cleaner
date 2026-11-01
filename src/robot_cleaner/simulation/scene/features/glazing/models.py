"""Glazing content models: the exact outline of one non-rectangular pane."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    Transform3D,
    Vec3,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    ExtrudedPolygon,
    world_frame_bounds,
)

if TYPE_CHECKING:
    from robot_cleaner.simulation.scene.features.house_structure.models import (
        BoxGeometry,
        GablePrismGeometry,
        HipRoofGeometry,
    )


class PolygonPaneGeometry(BaseModel):
    """A bounded vertical pane with an exact non-rectangular local outline.

    The neutral scene keeps architectural outline coordinates in the pane's
    horizontal/vertical local frame.  Its OpenUSD representation is a thin
    extruded polygon rotated into the job-site frame; this avoids claiming that a
    circle, arch or trapezoid is a rectangular collision proxy.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["POLYGON_PANE"] = "POLYGON_PANE"
    center_x_m: float
    center_y_m: float
    center_z_m: float
    vertices_xz_m: Annotated[tuple[tuple[float, float], ...], Field(min_length=3)]
    thickness_m: Annotated[float, Field(gt=0.0)]
    yaw_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0

    @model_validator(mode="after")
    def validate_outline(self) -> "PolygonPaneGeometry":
        # Delegate simple-polygon and winding validation to the shared geometry
        # vocabulary at the domain edge, not during USD rendering.
        _ = self.shared_geometry
        return self

    @property
    def euler_deg(self) -> tuple[float, float, float]:
        """Expose the job-site transform in the same form as architectural boxes."""
        return (90.0, 0.0, self.yaw_deg)

    @property
    def size_x_m(self) -> float:
        """Expose the exact outline span for legacy bounded consumers."""
        return max(point[0] for point in self.vertices_xz_m) - min(
            point[0] for point in self.vertices_xz_m
        )

    @property
    def size_y_m(self) -> float:
        """Return the physical pane thickness, not a visual approximation."""
        return self.thickness_m

    @property
    def size_z_m(self) -> float:
        """Expose the exact vertical outline span for bounded consumers."""
        return max(point[1] for point in self.vertices_xz_m) - min(
            point[1] for point in self.vertices_xz_m
        )

    @property
    def pitch_deg(self) -> float:
        """Retain the architectural geometry interface shell reports expect."""
        return 0.0

    @property
    def shared_geometry(self) -> ExtrudedPolygon:
        """Return the exact vertical pane mesh used by OpenUSD and the backend."""
        return ExtrudedPolygon(
            vertices_xy_m=self.vertices_xz_m,
            height_m=self.thickness_m,
            transform=Transform3D(
                translation=Vec3(
                    x_m=self.center_x_m,
                    y_m=self.center_y_m,
                    z_m=self.center_z_m,
                ),
                roll_deg=90.0,
                yaw_deg=self.yaw_deg,
            ),
        )

    @property
    def world_frame_bounds(self) -> Bounds3D:
        """Return exact transformed outline bounds for policy consumers."""
        bounds = world_frame_bounds(self.shared_geometry)
        if bounds is None:
            raise RuntimeError("polygon pane must define world frame bounds")
        return bounds

    def overlaps_xy(
        self,
        other: "BoxGeometry | GablePrismGeometry | HipRoofGeometry | PolygonPaneGeometry",
    ) -> bool:
        """Return conservative overlap using exact transformed footprint bounds."""
        first = self.world_frame_bounds
        second = other.world_frame_bounds
        return (
            first.minimum.x_m < second.maximum.x_m
            and second.minimum.x_m < first.maximum.x_m
            and first.minimum.y_m < second.maximum.y_m
            and second.minimum.y_m < first.maximum.y_m
        )
