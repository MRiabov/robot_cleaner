"""Shared types and geometry primitives for residential architecture."""

from dataclasses import dataclass
from math import radians, tan
from typing import Literal

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    InteractionRole,
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
)


@dataclass(frozen=True)
class HouseShellProfile:
    """Parameters defining a real building shell rather than a visual template."""

    width_m: float
    depth_m: float
    floor_z_m: float
    eaves_z_m: float
    roof_pitch_deg: float
    front_y_m: float
    storeys: int
    roof_form: str = "gable"
    has_bay: bool = False
    bay_count: int = 0
    bay_storeys: int = 1
    bay_window_style: Literal["punched", "full"] = "punched"
    has_porch: bool = False
    has_raised_entry: bool = False
    has_rear_conservatory: bool = False
    front_window_count: int = 0
    rear_extension_rear_y_m: float | None = None
    settlement_attachment: str = "detached"
    has_complex_glazing: bool = False
    has_projected_glazing: bool = False
    front_elevation_pattern: int = 0
    front_elevation_mirrored: bool = False


def _eaves_world_z_m(profile: HouseShellProfile) -> float:
    """Return the eaves elevation above the shared terrain datum.

    ``floor_z_m`` is the finished-floor elevation, not a window-only offset.
    Keeping that datum explicit prevents walls and roof assemblies from being
    compiled through the terrain while their apertures float above them.
    """
    return profile.floor_z_m + profile.eaves_z_m


def _chimney_roof_surface_z_m(profile: HouseShellProfile) -> float:
    """Return a conservative roof-contact elevation at the chimney centre.

    The chimney sits west of the roof centreline.  Its gable and hip support
    elevations are calculated from the same roof dimensions used by their
    emitted meshes.  The brick stack therefore starts inside the watertight
    roof instead of relying on a generic pitched-roof rise, which previously
    left flat-roof stacks suspended and could bury a hip-roof stack.
    """
    eaves_z_m = _eaves_world_z_m(profile)
    if profile.roof_form == "flat":
        return eaves_z_m + 0.2
    if profile.roof_form == "gable":
        horizontal_run_m = profile.width_m * (0.5 - 0.17)
        return eaves_z_m + horizontal_run_m * tan(radians(profile.roof_pitch_deg))
    roof_rise_m = (
        min(profile.width_m, profile.depth_m)
        * tan(radians(profile.roof_pitch_deg))
        / 2.0
    )
    roof_half_width_m = (profile.width_m + 0.4) / 2.0
    roof_half_depth_m = (profile.depth_m + 0.4) / 2.0
    ridge_half_length_m = max(0.0, roof_half_width_m - roof_half_depth_m)
    chimney_x_offset_m = profile.width_m * 0.17
    chimney_y_offset_m = profile.depth_m * 0.08
    if chimney_x_offset_m <= ridge_half_length_m:
        return eaves_z_m + roof_rise_m * (1.0 - chimney_y_offset_m / roof_half_depth_m)
    end_run_m = roof_half_width_m - ridge_half_length_m
    return eaves_z_m + roof_rise_m * (
        1.0 - (chimney_x_offset_m - ridge_half_length_m) / end_run_m
    )


@dataclass(frozen=True)
class _Opening:
    """One rectangular aperture in its owning facade's local 2D plane.

    ``centre_u_m`` is horizontal distance along the wall from the facade
    origin and ``bottom_v_m`` is vertical distance above its finished-floor
    datum.  No aperture owns an independent world-space transform.
    """

    semantic_stem: str
    centre_u_m: float
    width_m: float
    bottom_v_m: float
    height_m: float
    is_door: bool = False
    reachable: bool | None = None
    facade: str = "front"


@dataclass(frozen=True)
class _FacadePlane:
    """The sole 3D transform for a wall and all of its 2D apertures."""

    facade: str
    origin_x_m: float
    origin_y_m: float
    floor_z_m: float
    tangent_x: float
    tangent_y: float
    outward_x: float
    outward_y: float
    span_m: float

    def world_center(
        self, u_m: float, v_m: float, outward_offset_m: float
    ) -> tuple[float, float, float]:
        return (
            self.origin_x_m + self.tangent_x * u_m + self.outward_x * outward_offset_m,
            self.origin_y_m + self.tangent_y * u_m + self.outward_y * outward_offset_m,
            self.floor_z_m + v_m,
        )


def _object(
    semantic_id: str,
    kind: SceneObjectKind,
    x_m: float,
    y_m: float,
    z_m: float,
    size_x_m: float,
    size_y_m: float,
    size_z_m: float,
    material: SurfaceMaterial,
    *,
    parent_id: str | None = None,
    protected: bool = False,
    reachable: bool | None = None,
    roll_deg: float = 0.0,
    pitch_deg: float = 0.0,
    yaw_deg: float = 0.0,
    tags: tuple[str, ...] = (),
    interaction_role: InteractionRole = InteractionRole.STATIC_COLLIDABLE,
    owner: str = "customer",
) -> SceneObject:
    """Create one semantic architectural object with an explicit interaction role."""
    return SceneObject(
        semantic_id=semantic_id,
        kind=kind,
        interaction_role=interaction_role,
        geometry=BoxGeometry(
            center_x_m=x_m,
            center_y_m=y_m,
            center_z_m=z_m,
            size_x_m=size_x_m,
            size_y_m=size_y_m,
            size_z_m=size_z_m,
            roll_deg=roll_deg,
            pitch_deg=pitch_deg,
            yaw_deg=yaw_deg,
        ),
        material=material,
        owner=owner,
        parent_id=parent_id,
        protected=protected,
        reachable=reachable,
        tags=tags,
    )
