"""House-structure content models: the shell, roofs, and gable prisms."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    OrientedBox,
    Transform3D,
    Vec3,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    TriangleMeshGeometry,
    _bounds_from_array,
    _oriented_box_bounds_array,
    world_frame_bounds,
)

if TYPE_CHECKING:
    from robot_cleaner.simulation.scene.features.glazing.models import (
        PolygonPaneGeometry,
    )


class BoxGeometry(BaseModel):
    """Local-frame box with an explicit orientation for architectural members.

    The box remains the collision proxy primitive.  Its `roll_deg` and `pitch_deg`
    support physically modelled pitched roofs and sloped architectural members;
    they are not a visual-only transform.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["BOX"] = "BOX"
    center_x_m: float
    center_y_m: float
    center_z_m: float
    size_x_m: Annotated[float, Field(gt=0.0)]
    size_y_m: Annotated[float, Field(gt=0.0)]
    size_z_m: Annotated[float, Field(gt=0.0)]
    roll_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0
    pitch_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0
    yaw_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0

    @property
    def euler_deg(self) -> tuple[float, float, float]:
        """Return Genesis-compatible intrinsic XYZ Euler angles in degrees."""
        return (self.roll_deg, self.pitch_deg, self.yaw_deg)

    @property
    def shared_geometry(self) -> OrientedBox:
        """Expose the transitional box through the shared GEO-1 vocabulary."""
        return OrientedBox(
            size_x_m=self.size_x_m,
            size_y_m=self.size_y_m,
            size_z_m=self.size_z_m,
            transform=Transform3D(
                translation=Vec3(
                    x_m=self.center_x_m, y_m=self.center_y_m, z_m=self.center_z_m
                ),
                roll_deg=self.roll_deg,
                pitch_deg=self.pitch_deg,
                yaw_deg=self.yaw_deg,
            ),
        )

    @property
    def world_frame_bounds(self) -> Bounds3D:
        """Return centrally-derived bounds rather than a semantic-specific cache."""
        return _bounds_from_array(
            _oriented_box_bounds_array(
                (self.center_x_m, self.center_y_m, self.center_z_m),
                (self.size_x_m, self.size_y_m, self.size_z_m),
                self.euler_deg,
            )
        )

    def overlaps_xy(
        self,
        other: "BoxGeometry | GablePrismGeometry | HipRoofGeometry | PolygonPaneGeometry",
    ) -> bool:
        """Return whether two horizontal footprints overlap with positive area."""
        return (
            abs(self.center_x_m - other.center_x_m)
            < (self.size_x_m + other.size_x_m) / 2.0
            and abs(self.center_y_m - other.center_y_m)
            < (self.size_y_m + other.size_y_m) / 2.0
        )


class GablePrismGeometry(BaseModel):
    """Watertight triangular-prism attic/gable geometry in the job-site frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["GABLE_PRISM"] = "GABLE_PRISM"
    center_x_m: float
    center_y_m: float
    center_z_m: float
    size_x_m: Annotated[float, Field(gt=0.0)]
    size_y_m: Annotated[float, Field(gt=0.0)]
    size_z_m: Annotated[float, Field(gt=0.0)]
    pitch_deg: float = 0.0

    @property
    def euler_deg(self) -> tuple[float, float, float]:
        """Match the oriented-box geometry interface for semantic consumers."""
        return (0.0, 0.0, 0.0)

    @property
    def shared_geometry(self) -> TriangleMeshGeometry:
        """Return a closed vertical triangular prism, not a horizontal extrusion."""
        half_x = self.size_x_m / 2.0
        half_y = self.size_y_m / 2.0
        half_z = self.size_z_m / 2.0
        return TriangleMeshGeometry(
            vertices=(
                Vec3(x_m=-half_x, y_m=-half_y, z_m=-half_z),
                Vec3(x_m=half_x, y_m=-half_y, z_m=-half_z),
                Vec3(x_m=0.0, y_m=-half_y, z_m=half_z),
                Vec3(x_m=-half_x, y_m=half_y, z_m=-half_z),
                Vec3(x_m=half_x, y_m=half_y, z_m=-half_z),
                Vec3(x_m=0.0, y_m=half_y, z_m=half_z),
            ),
            faces=(
                (0, 1, 2),
                (3, 5, 4),
                (0, 2, 5),
                (0, 5, 3),
                (1, 4, 5),
                (1, 5, 2),
                (0, 3, 4),
                (0, 4, 1),
            ),
            transform=Transform3D(
                translation=Vec3(
                    x_m=self.center_x_m, y_m=self.center_y_m, z_m=self.center_z_m
                )
            ),
        )

    @property
    def world_frame_bounds(self) -> Bounds3D:
        """Return the centrally-derived envelope used by later generic queries."""
        bounds = world_frame_bounds(self.shared_geometry)
        if bounds is None:
            raise RuntimeError("gable triangle mesh must define world frame bounds")
        return bounds

    def overlaps_xy(
        self,
        other: "BoxGeometry | GablePrismGeometry | HipRoofGeometry | PolygonPaneGeometry",
    ) -> bool:
        """Return conservative footprint overlap for validation envelopes."""
        return (
            abs(self.center_x_m - other.center_x_m)
            < (self.size_x_m + other.size_x_m) / 2.0
            and abs(self.center_y_m - other.center_y_m)
            < (self.size_y_m + other.size_y_m) / 2.0
        )


class HipRoofGeometry(BoxGeometry):
    """Watertight hipped roof envelope with a finite longitudinal ridge."""

    geometry_type: Literal["HIP_ROOF"] = "HIP_ROOF"  # pyrefly: ignore[bad-override] — a discriminated-union variant narrows the base tag.

    @property
    def shared_geometry(self) -> TriangleMeshGeometry:  # type: ignore[reportIncompatibleMethodOverride]
        half_x = self.size_x_m / 2.0
        half_y = self.size_y_m / 2.0
        ridge_half_x = max(0.0, half_x - half_y)
        half_z = self.size_z_m / 2.0
        return TriangleMeshGeometry(
            vertices=(
                Vec3(x_m=-half_x, y_m=-half_y, z_m=-half_z),
                Vec3(x_m=half_x, y_m=-half_y, z_m=-half_z),
                Vec3(x_m=half_x, y_m=half_y, z_m=-half_z),
                Vec3(x_m=-half_x, y_m=half_y, z_m=-half_z),
                Vec3(x_m=-ridge_half_x, y_m=0.0, z_m=half_z),
                Vec3(x_m=ridge_half_x, y_m=0.0, z_m=half_z),
            ),
            faces=(
                (0, 1, 5),
                (0, 5, 4),
                (3, 4, 5),
                (3, 5, 2),
                (0, 4, 3),
                (1, 2, 5),
                (0, 3, 2),
                (0, 2, 1),
            ),
            transform=Transform3D(
                translation=Vec3(
                    x_m=self.center_x_m, y_m=self.center_y_m, z_m=self.center_z_m
                )
            ),
        )
