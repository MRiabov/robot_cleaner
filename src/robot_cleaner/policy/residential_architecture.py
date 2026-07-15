"""Deterministic architectural shell grammar for active residential properties.

The geometry here is simulator-neutral and deliberately precedes decorative
assets.  Every wall, roof, frame, sill, pane and bay is a semantic object with
metric dimensions.  Genesis receives these objects only through its adapter.
"""

from dataclasses import dataclass, replace
from math import cos, pi, radians, sin, tan
from random import Random

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    GablePrismGeometry,
    HipRoofGeometry,
    InteractionRole,
    PolygonPaneGeometry,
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


def build_house_shell(
    profile_id: str,
    seed: int,
    *,
    house_form: str | None = None,
    rear_extension_rear_y_m: float | None = None,
) -> tuple[SceneObject, ...]:
    """Return the stable, metric customer-house shell selected by a profile.

    Variations affect actual dimensions and component topology.  They do not
    merely change coverage tags or material colours.
    """
    profile = _shell_profile(profile_id, seed, house_form=house_form)
    profile = replace(profile, rear_extension_rear_y_m=rear_extension_rear_y_m)
    return _build(profile)


def house_rear_structural_boundary_y_m(
    profile_id: str, seed: int, *, house_form: str | None = None
) -> float:
    """Return the compiled shell's rear structural boundary for attachments."""
    profile = _shell_profile(profile_id, seed, house_form=house_form)
    return profile.front_y_m + profile.depth_m


def house_front_structural_boundary_y_m(
    profile_id: str, seed: int, *, house_form: str | None = None
) -> float:
    """Return the shell's front foundation boundary before site placement.

    The terrain compiler uses this stable structural anchor to place a graded
    house on the declared Genesis terrain grid *before* it emits any customer
    geometry.  It is deliberately the same profile source as the generated
    shell, rather than a duplicate frontage constant in the terrain adapter.
    """
    return _shell_profile(profile_id, seed, house_form=house_form).front_y_m


def build_neighbour_shell(
    semantic_id: str, centre_x_m: float, centre_y_m: float
) -> tuple[SceneObject, ...]:
    """Create inexpensive roofed visual context for an adjacent house.

    These shells are deliberately kinematic because validation places them
    outside every task envelope.  They retain a recognisable dwelling silhouette
    without creating unnecessary rigid-body or rendering complexity.
    """
    width_m = 7.2
    depth_m = 6.4
    eaves_z_m = 4.4
    roof_pitch_deg = 31.0
    wall = _object(
        semantic_id,
        SceneObjectKind.NEIGHBOUR_HOUSE,
        centre_x_m,
        centre_y_m,
        eaves_z_m / 2.0,
        width_m,
        depth_m,
        eaves_z_m,
        SurfaceMaterial.RENDER,
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        owner="neighbour",
        tags=("neighbourhood", "visual-context", "roofed-shell"),
    )
    roof_rise_m = width_m * 0.55 / 2.0
    roofs = tuple(
        _object(
            f"{semantic_id}.roof.{side}",
            SceneObjectKind.ROOF,
            centre_x_m + direction * width_m / 4.0,
            centre_y_m,
            eaves_z_m + roof_rise_m / 2.0,
            width_m / 2.0 + 0.35,
            depth_m + 0.45,
            0.14,
            SurfaceMaterial.SLATE,
            parent_id=semantic_id,
            interaction_role=InteractionRole.KINEMATIC_VISUAL,
            owner="neighbour",
            pitch_deg=direction * roof_pitch_deg,
            tags=("neighbourhood", "pitched-roof", side),
        )
        for side, direction in (("west", -1.0), ("east", 1.0))
    )
    return (wall, *roofs)


def _shell_profile(
    profile_id: str, seed: int, *, house_form: str | None = None
) -> HouseShellProfile:
    """Choose a constrained profile family with small deterministic variation."""
    random = Random(f"architecture:{profile_id}:{seed}")
    width_offset = random.choice((-0.2, 0.0, 0.2))
    if house_form is not None:
        return _reference_shell_profile(house_form, width_offset)
    if profile_id.startswith("dublin-"):
        return HouseShellProfile(
            width_m=9.8 + width_offset,
            depth_m=5.4,
            floor_z_m=0.65 if "raised-basement" in profile_id else 0.1,
            eaves_z_m=5.75,
            roof_pitch_deg=34.0,
            front_y_m=7.8,
            storeys=2,
            has_bay=("bay" in profile_id or "mixed-lawn" in profile_id),
            bay_count=1 if ("bay" in profile_id or "mixed-lawn" in profile_id) else 0,
            has_porch="zero-setback" in profile_id,
            has_raised_entry="raised-basement" in profile_id,
            has_complex_glazing=profile_id
            in {"dublin-raised-basement-terrace", "dublin-reference-13"},
            # Projected panes need reserved structural apertures.  Do not emit
            # the old overlay-only form into a real house facade.
            has_projected_glazing=False,
            front_elevation_pattern=random.randrange(3),
            front_elevation_mirrored=random.choice((False, True)),
        )
    if profile_id.startswith("tralee-"):
        bungalow = "multi-glazed" in profile_id or "hedge-pedestrian" in profile_id
        return HouseShellProfile(
            width_m=(
                14.2 if "multi-glazed" in profile_id else 10.8 if bungalow else 9.6
            )
            + width_offset,
            depth_m=5.5,
            floor_z_m=0.1,
            eaves_z_m=3.35 if bungalow else 5.45,
            roof_pitch_deg=31.0,
            front_y_m=7.7,
            storeys=1 if bungalow else 2,
            has_bay="car-occluded" in profile_id,
            bay_count=1 if "car-occluded" in profile_id else 0,
            has_porch="wide-gated" in profile_id,
            has_rear_conservatory="multi-glazed" in profile_id,
            front_elevation_pattern=random.randrange(3),
            front_elevation_mirrored=random.choice((False, True)),
        )
    return HouseShellProfile(
        width_m=10.0 + width_offset,
        depth_m=5.4,
        floor_z_m=0.1,
        eaves_z_m=5.5,
        roof_pitch_deg=33.0,
        front_y_m=7.8,
        storeys=2,
        has_bay="split-level" in profile_id,
        bay_count=1 if "split-level" in profile_id else 0,
        has_porch="reverse-only" in profile_id,
        has_rear_conservatory="conservatory" in profile_id,
        front_elevation_pattern=random.randrange(3),
        front_elevation_mirrored=random.choice((False, True)),
    )


def _reference_shell_profile(house_form: str, width_offset: float) -> HouseShellProfile:
    """Translate reference morphology into metric shell, level, and roof choices."""
    if house_form in {"raised-basement-terrace"}:
        return HouseShellProfile(
            width_m=9.5 + width_offset,
            depth_m=5.6,
            floor_z_m=1.05,
            eaves_z_m=6.1,
            roof_pitch_deg=33.0,
            front_y_m=7.8,
            storeys=2,
            has_raised_entry=True,
            settlement_attachment="terrace",
        )
    if house_form in {"glazed-bungalow", "partitioned-bungalow", "topiary-bungalow"}:
        return HouseShellProfile(
            width_m=(11.6 if house_form == "glazed-bungalow" else 10.8) + width_offset,
            depth_m=6.0,
            floor_z_m=0.1,
            eaves_z_m=3.35,
            roof_pitch_deg=29.0,
            front_y_m=7.65,
            storeys=1,
            has_porch=house_form == "glazed-bungalow",
        )
    if house_form in {"villa", "urban-bay-terrace", "glazed-bay-detached"}:
        return HouseShellProfile(
            width_m=(12.0 if house_form == "villa" else 10.8) + width_offset,
            depth_m=6.5,
            floor_z_m=0.1,
            eaves_z_m=5.85,
            roof_pitch_deg=32.0,
            roof_form="hip" if house_form != "urban-bay-terrace" else "gable",
            front_y_m=7.5,
            storeys=2,
            # The wide villa is the conventional six-window inspection
            # branch.  Keep its wall apertures clear; projected O4 glazing is
            # exercised by the urban-bay and glazed-bay forms instead.
            has_bay=house_form != "villa",
            bay_count=2 if house_form != "villa" else 0,
            has_porch=house_form == "glazed-bay-detached",
            has_complex_glazing=house_form != "villa",
            has_projected_glazing=house_form != "villa",
        )
    if house_form in {
        "detached-extension",
        "detached-pair",
        "detached",
        "gabled-detached",
    }:
        return HouseShellProfile(
            width_m=10.8 + width_offset,
            depth_m=6.7,
            floor_z_m=0.1,
            eaves_z_m=5.55,
            roof_pitch_deg=31.0,
            roof_form="flat" if house_form == "detached-extension" else "gable",
            front_y_m=7.7,
            storeys=2,
            has_porch=house_form == "detached-extension",
        )
    if house_form in {"paired-terrace", "semi-detached", "large-semi", "compact-semi"}:
        return HouseShellProfile(
            width_m=(11.8 if house_form == "large-semi" else 10.1) + width_offset,
            depth_m=5.8,
            floor_z_m=0.1,
            eaves_z_m=5.5,
            roof_pitch_deg=32.0,
            front_y_m=7.75,
            storeys=2,
            has_porch=house_form in {"large-semi", "compact-semi"},
            settlement_attachment=(
                "terrace" if house_form == "paired-terrace" else "semi-detached"
            ),
        )
    return HouseShellProfile(
        width_m=(9.4 if house_form == "terrace" else 10.0) + width_offset,
        depth_m=5.4,
        floor_z_m=0.1,
        eaves_z_m=5.45,
        roof_pitch_deg=33.0,
        front_y_m=7.8,
        storeys=2,
        has_porch=house_form in {"linked-porch", "linked-projection"},
        has_bay=house_form in {"linked-projection", "end-terrace"},
        bay_count=1 if house_form in {"linked-projection", "end-terrace"} else 0,
        has_complex_glazing=house_form in {"urban-bay-terrace", "glazed-bay-detached"},
        has_projected_glazing=house_form
        in {"urban-bay-terrace", "glazed-bay-detached"},
        settlement_attachment=(
            "terrace"
            if house_form in {"terrace", "urban-bay-terrace", "end-terrace"}
            else "detached"
        ),
    )


def _build(profile: HouseShellProfile) -> tuple[SceneObject, ...]:
    """Compose walls with real front apertures, glazing, frames, sills and roof."""
    objects: list[SceneObject] = []
    add = objects.append
    centre_x_m = 6.0
    left_x_m = centre_x_m - profile.width_m / 2.0
    right_x_m = centre_x_m + profile.width_m / 2.0
    rear_y_m = profile.front_y_m + profile.depth_m
    wall_thickness_m = 0.24
    wall_height_m = profile.eaves_z_m
    wall_centre_z_m = profile.floor_z_m + wall_height_m / 2.0

    # The root is a real structural floor.  Each exterior wall is emitted as
    # aperture-aware facade members so an entrance never sits in front of a
    # hidden solid wall.
    add(
        _object(
            "house.main",
            SceneObjectKind.HOUSE,
            centre_x_m,
            profile.front_y_m + profile.depth_m / 2.0,
            profile.floor_z_m - 0.1,
            profile.width_m,
            profile.depth_m,
            0.2,
            SurfaceMaterial.CONCRETE,
            tags=("customer-building", "structural-floor-root"),
        )
    )
    add(
        _object(
            "house.foundation.plinth",
            SceneObjectKind.HOUSE,
            centre_x_m,
            profile.front_y_m + profile.depth_m / 2.0,
            profile.floor_z_m / 2.0,
            profile.width_m,
            profile.depth_m,
            profile.floor_z_m,
            SurfaceMaterial.CONCRETE,
            parent_id="house.main",
            tags=(
                "foundation",
                "terrain-supported",
                "raised-ground-floor"
                if profile.floor_z_m > 0.11
                else "ground-floor-plinth",
            ),
        )
    )
    openings = build_front_openings(profile, centre_x_m)
    rear_openings = _rear_openings(profile, centre_x_m)
    east_openings = _east_openings(profile, right_x_m)
    _add_x_aperture_wall(
        objects,
        profile,
        left_x_m,
        right_x_m,
        openings,
        wall_thickness_m,
        facade="front",
        centre_y_m=profile.front_y_m + wall_thickness_m / 2.0,
    )
    _add_x_aperture_wall(
        objects,
        profile,
        left_x_m,
        right_x_m,
        rear_openings,
        wall_thickness_m,
        facade="rear",
        centre_y_m=rear_y_m - wall_thickness_m / 2.0,
    )
    _add_y_aperture_wall(
        objects,
        profile,
        profile.front_y_m,
        rear_y_m,
        east_openings,
        wall_thickness_m,
        facade="east",
        centre_x_m=right_x_m,
    )
    if profile.settlement_attachment == "detached":
        add(
            _object(
                "house.wall.west",
                SceneObjectKind.FACADE,
                left_x_m,
                profile.front_y_m + profile.depth_m / 2.0,
                wall_centre_z_m,
                wall_thickness_m,
                profile.depth_m,
                wall_height_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=("structural-wall", "west", "detached-edge"),
            )
        )
    else:
        _add_adjoining_settlement_shell(
            objects,
            profile,
            left_x_m,
            wall_thickness_m,
        )
    for opening in (*openings, *rear_openings, *east_openings):
        _add_opening_geometry(objects, profile, opening, wall_thickness_m)

    _add_roof(objects, profile, centre_x_m)
    if profile.has_complex_glazing and profile.roof_form == "gable":
        _add_gable_glazing(objects, profile, centre_x_m)
    if profile.has_projected_glazing and not profile.has_rear_conservatory:
        _add_supported_glazing_forms(objects, profile, centre_x_m)
    _add_eaves_and_chimney(objects, profile, centre_x_m, left_x_m)
    if profile.has_raised_entry:
        _add_entry_steps(objects, profile, centre_x_m)
    if profile.has_porch:
        door = next(item for item in objects if item.semantic_id == "house.door.front")
        _add_porch(objects, profile, door.geometry.center_x_m)
    if profile.has_bay:
        if profile.bay_count < 2:
            _add_box_bay(objects, profile, centre_x_m, "east")
        else:
            _add_bow_bay(objects, profile, centre_x_m)
            _add_corner_oriel(objects, profile, centre_x_m)
    if profile.has_projected_glazing and not profile.has_rear_conservatory:
        _add_dormer_and_clerestory_glazing(objects, profile, centre_x_m)
    if profile.has_rear_conservatory:
        _add_rear_conservatory(objects, profile, centre_x_m)
    _validate_window_assembly_clearance(objects)
    _validate_window_projection_clearance(objects)
    return tuple(objects)


def _validate_window_assembly_clearance(objects: list[SceneObject]) -> None:
    """Reject any generated exterior-window assemblies that occupy one volume.

    A window is its complete exterior envelope, not merely its glass.  This
    catches panes layered over a neighbour's frame, sill, lintel, or reveal
    before the scene reaches OpenUSD or Genesis.
    """
    assemblies: dict[str, list[SceneObject]] = {}
    for item in objects:
        assembly_id = _window_assembly_id(item)
        if assembly_id is not None:
            assemblies.setdefault(assembly_id, []).append(item)
    ordered = sorted(assemblies.items())
    for index, (first_id, first_members) in enumerate(ordered):
        for second_id, second_members in ordered[index + 1 :]:
            if any(
                _bounds_intersect(
                    first.geometry.world_bounds, second.geometry.world_bounds
                )
                for first in first_members
                for second in second_members
            ):
                raise ValueError(
                    f"HOUSE_WINDOW_ASSEMBLY_OVERLAP:{first_id}:{second_id}"
                )


def _window_assembly_id(item: SceneObject) -> str | None:
    """Return the owning exterior-window assembly for overlap validation."""
    identifier = item.semantic_id
    if identifier.startswith("house.window."):
        return ".".join(identifier.split(".")[:4])
    if identifier.startswith("house.dormer."):
        return "house.dormer"
    if identifier.startswith("house.clerestory."):
        return "house.clerestory"
    return None


def _validate_window_projection_clearance(objects: list[SceneObject]) -> None:
    """Keep porch projections out of the facade span occupied by windows."""
    windows = [item for item in objects if _window_assembly_id(item) is not None]
    projections = [item for item in objects if "porch-canopy" in item.tags]
    for projection in projections:
        projection_bounds = projection.geometry.world_bounds
        for window in windows:
            window_bounds = window.geometry.world_bounds
            overlaps_facade_span = (
                projection_bounds.minimum.x_m < window_bounds.maximum.x_m
                and window_bounds.minimum.x_m < projection_bounds.maximum.x_m
                and projection_bounds.minimum.y_m < window_bounds.maximum.y_m
                and window_bounds.minimum.y_m < projection_bounds.maximum.y_m
                and projection_bounds.minimum.z_m < window_bounds.maximum.z_m
                and window_bounds.minimum.z_m < projection_bounds.maximum.z_m
            )
            if overlaps_facade_span:
                raise ValueError(
                    "HOUSE_WINDOW_PROJECTION_OVERLAP:"
                    f"{projection.semantic_id}:{window.semantic_id}"
                )


def _bounds_intersect(first: object, second: object) -> bool:
    """Use strict 3D intersection so neighbouring members may share an edge."""
    first_bounds = first  # typed as Bounds3D at every call site.
    second_bounds = second
    return (
        first_bounds.minimum.x_m < second_bounds.maximum.x_m
        and second_bounds.minimum.x_m < first_bounds.maximum.x_m
        and first_bounds.minimum.y_m < second_bounds.maximum.y_m
        and second_bounds.minimum.y_m < first_bounds.maximum.y_m
        and first_bounds.minimum.z_m < second_bounds.maximum.z_m
        and second_bounds.minimum.z_m < first_bounds.maximum.z_m
    )


def _add_adjoining_settlement_shell(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    subject_left_x_m: float,
    wall_thickness_m: float,
) -> None:
    """Attach a bounded roofed neighbour to a terrace or semi-detached shell.

    A shared party wall must be geometry, not an attribute on an otherwise
    detached cuboid.  The adjoining elevation is intentionally modest: it is
    sufficient to establish the shared wall, continuous roofline and changed
    building footprint without pre-implementing O9's wider neighbourhood.
    """
    adjoining_width_m = 4.7 if profile.settlement_attachment == "terrace" else 5.4
    adjoining_centre_x_m = subject_left_x_m - adjoining_width_m / 2.0
    centre_y_m = profile.front_y_m + profile.depth_m / 2.0
    rise_m = adjoining_width_m * tan(radians(profile.roof_pitch_deg)) / 2.0
    roof_thickness_m = 0.16

    objects.extend(
        (
            _object(
                "house.party-wall.west",
                SceneObjectKind.FACADE,
                subject_left_x_m,
                centre_y_m,
                profile.floor_z_m + profile.eaves_z_m / 2.0,
                wall_thickness_m,
                profile.depth_m,
                profile.eaves_z_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=("structural-wall", "west", "shared-party-wall"),
            ),
            _object(
                "house.adjoining.west.front",
                SceneObjectKind.NEIGHBOUR_HOUSE,
                adjoining_centre_x_m,
                profile.front_y_m + wall_thickness_m / 2.0,
                profile.floor_z_m + profile.eaves_z_m / 2.0,
                adjoining_width_m,
                wall_thickness_m,
                profile.eaves_z_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                owner="neighbour",
                tags=("settlement-attachment", "front-facade", "adjoining-house"),
            ),
            _object(
                "house.adjoining.west.rear",
                SceneObjectKind.NEIGHBOUR_HOUSE,
                adjoining_centre_x_m,
                profile.front_y_m + profile.depth_m - wall_thickness_m / 2.0,
                profile.floor_z_m + profile.eaves_z_m / 2.0,
                adjoining_width_m,
                wall_thickness_m,
                profile.eaves_z_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                owner="neighbour",
                tags=("settlement-attachment", "rear-facade", "adjoining-house"),
            ),
            _object(
                "house.adjoining.west.outer-wall",
                SceneObjectKind.NEIGHBOUR_HOUSE,
                subject_left_x_m - adjoining_width_m,
                centre_y_m,
                profile.floor_z_m + profile.eaves_z_m / 2.0,
                wall_thickness_m,
                profile.depth_m,
                profile.eaves_z_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                owner="neighbour",
                tags=("settlement-attachment", "outer-wall", "adjoining-house"),
            ),
        )
    )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            _object(
                f"house.adjoining.west.roof.{side}",
                SceneObjectKind.ROOF,
                adjoining_centre_x_m + direction * adjoining_width_m / 4.0,
                centre_y_m,
                _eaves_world_z_m(profile) + rise_m / 2.0,
                adjoining_width_m / 2.0 + 0.22,
                profile.depth_m + 0.34,
                roof_thickness_m,
                SurfaceMaterial.SLATE,
                parent_id="house.main",
                owner="neighbour",
                pitch_deg=direction * profile.roof_pitch_deg,
                tags=("settlement-attachment", "pitched-roof", side),
            )
        )


@dataclass(frozen=True)
class _Opening:
    semantic_stem: str
    centre_x_m: float
    width_m: float
    bottom_z_m: float
    height_m: float
    is_door: bool = False
    reachable: bool | None = None
    facade: str = "front"
    centre_y_m: float | None = None


def build_front_openings(
    profile: HouseShellProfile, centre_x_m: float
) -> tuple[_Opening, ...]:
    """Define a capacity-driven front facade around its entrance aperture.

    The front elevation is not a fixed two-window template.  Its available
    wall span is split into independent, non-overlapping opening slots on each
    side of the door, so a wider detached house grows in actual wall apertures
    rather than by stacking panes over a smaller facade.
    """
    sill_z_m = profile.floor_z_m + (0.65 if profile.has_raised_entry else 0.9)
    pane_height_m = 1.65 if profile.eaves_z_m > 4.0 else 1.45
    door_centre_x_m = centre_x_m - 0.25
    door_width_m = 1.05
    window_count = _front_window_count(profile)
    if window_count in {2, 3}:
        return _patterned_front_openings(
            profile,
            centre_x_m,
            window_count=window_count,
            sill_z_m=sill_z_m,
            pane_height_m=pane_height_m,
        )
    left_count = (window_count + 1) // 2
    names = _front_window_names(window_count)
    openings = [
        *_front_window_slots(
            profile,
            centre_x_m,
            door_centre_x_m,
            door_width_m,
            names[:left_count],
            left_side=True,
            sill_z_m=sill_z_m,
            pane_height_m=pane_height_m,
        ),
        _Opening(
            "house.door.front",
            door_centre_x_m,
            door_width_m,
            profile.floor_z_m,
            2.1,
            is_door=True,
        ),
        *_front_window_slots(
            profile,
            centre_x_m,
            door_centre_x_m,
            door_width_m,
            names[left_count:],
            left_side=False,
            sill_z_m=sill_z_m,
            pane_height_m=pane_height_m,
        ),
    ]
    if profile.storeys == 2:
        openings.extend(
            _aligned_upper_elevation_windows(
                tuple(opening for opening in openings if not opening.is_door),
                facade="front",
                names=_upper_window_names(window_count),
                bottom_z_m=profile.floor_z_m + 3.05,
                height_m=1.35,
            )
        )
    return tuple(openings)


def _patterned_front_openings(
    profile: HouseShellProfile,
    centre_x_m: float,
    *,
    window_count: int,
    sill_z_m: float,
    pane_height_m: float,
) -> tuple[_Opening, ...]:
    """Build one deliberate two-storey elevation from named vertical bays.

    Two-window elevations use a central, left, or right entry.  Three-window
    elevations use one of three four-slot compositions, with the entry taking
    a defined slot and every remaining window continuing through both storeys.
    """
    if window_count == 2:
        pattern_offsets = (
            (-0.28, 0.28),  # central entry with flanking bays
            (-0.40, 0.14),  # outer bay and a close entry-side bay
            (-0.20, 0.42),  # offset entry with a wider opposite-side bay
        )
    elif window_count == 3:
        pattern_offsets = (
            (-0.40, -0.18, 0.28),
            (-0.42, -0.16, 0.34),
            (-0.30, 0.10, 0.43),
        )
    else:
        raise ValueError("HOUSE_PATTERN_UNSUPPORTED_WINDOW_COUNT")
    mirrored = profile.front_elevation_mirrored ^ (profile.front_elevation_pattern == 2)
    mirror_sign = -1.0 if mirrored else 1.0
    window_offsets = tuple(
        sorted(
            mirror_sign * offset
            for offset in pattern_offsets[profile.front_elevation_pattern]
        )
    )
    names = _front_window_names(window_count)
    window_width_m = min(1.65, profile.width_m * 0.155)
    if window_width_m < 0.90:
        raise ValueError("HOUSE_PATTERN_WINDOW_CAPACITY_EXCEEDED")
    door_centre_x_m = centre_x_m - 0.25 * mirror_sign
    openings = [
        _Opening(
            f"house.window.front.{name}",
            centre_x_m + offset * profile.width_m,
            window_width_m,
            sill_z_m,
            pane_height_m,
            reachable=index == 0,
        )
        for index, (name, offset) in enumerate(zip(names, window_offsets, strict=True))
    ]
    openings.append(
        _Opening(
            "house.door.front",
            door_centre_x_m,
            1.05,
            profile.floor_z_m,
            2.1,
            is_door=True,
        )
    )
    if profile.storeys == 2:
        openings.extend(
            _aligned_upper_elevation_windows(
                tuple(opening for opening in openings if not opening.is_door),
                facade="front",
                names=_upper_window_names(window_count),
                bottom_z_m=profile.floor_z_m + 3.05,
                height_m=1.35,
            )
        )
    return tuple(openings)


def _front_window_count(profile: HouseShellProfile) -> int:
    """Choose independent front openings from usable facade width.

    A caller may explicitly request one to six openings; otherwise the shell
    capacity supplies the count.  The thresholds leave masonry piers beside
    the entrance and at both corners, rather than trying to pack decorative
    panes into an undersized wall.
    """
    if profile.front_window_count:
        if not 1 <= profile.front_window_count <= 6:
            raise ValueError("HOUSE_FRONT_WINDOW_COUNT_OUT_OF_RANGE")
        return profile.front_window_count
    if profile.width_m >= 18.0:
        return 6
    if profile.width_m >= 16.0:
        return 5
    if profile.width_m >= 13.2:
        return 4
    if profile.width_m >= 11.2:
        return 3
    return 2


def _front_window_names(window_count: int) -> tuple[str, ...]:
    """Return ordered stable stems for one through six front apertures."""
    if window_count == 1:
        return ("centre",)
    if window_count == 2:
        return ("left", "right")
    if window_count == 3:
        return ("left", "centre-west", "right")
    if window_count == 4:
        return ("left", "centre-west", "centre-east", "right")
    if window_count == 5:
        return ("west.outer", "left", "centre-west", "centre-east", "right")
    return (
        "west.outer",
        "left",
        "centre-west",
        "centre-east",
        "right",
        "east.outer",
    )


def _front_window_slots(
    profile: HouseShellProfile,
    centre_x_m: float,
    door_centre_x_m: float,
    door_width_m: float,
    names: tuple[str, ...],
    *,
    left_side: bool,
    sill_z_m: float,
    pane_height_m: float,
    semantic_prefix: str = "house.window.front",
    facade: str = "front",
) -> tuple[_Opening, ...]:
    """Distribute front-window apertures across one physical wall span."""
    if not names:
        return ()
    corner_clearance_m = 0.70
    door_clearance_m = 0.38
    wall_left_m = centre_x_m - profile.width_m / 2.0
    wall_right_m = centre_x_m + profile.width_m / 2.0
    if left_side:
        span_start_m = wall_left_m + corner_clearance_m
        span_end_m = door_centre_x_m - door_width_m / 2.0 - door_clearance_m
    else:
        span_start_m = door_centre_x_m + door_width_m / 2.0 + door_clearance_m
        span_end_m = wall_right_m - corner_clearance_m
    span_m = span_end_m - span_start_m
    gap_m = 0.38
    window_width_m = min(1.85, (span_m - gap_m * (len(names) - 1)) / len(names))
    if window_width_m < 0.90:
        raise ValueError("HOUSE_FRONT_FACADE_CAPACITY_EXCEEDED")
    return tuple(
        _Opening(
            f"{semantic_prefix}.{name}",
            span_start_m + window_width_m / 2.0 + index * (window_width_m + gap_m),
            window_width_m,
            sill_z_m,
            pane_height_m,
            reachable=index == 0 and left_side,
            facade=facade,
        )
        for index, name in enumerate(names)
    )


def _upper_window_names(ground_window_count: int) -> tuple[str, ...]:
    """Keep a conventional upper storey aligned to a two- or three-bay facade."""
    return (
        ("left", "centre", "right") if ground_window_count >= 3 else ("left", "right")
    )


def _upper_elevation_windows(
    profile: HouseShellProfile,
    centre_x_m: float,
    *,
    facade: str,
    names: tuple[str, ...],
    bottom_z_m: float,
    height_m: float,
) -> tuple[_Opening, ...]:
    """Place evenly spaced upper-storey apertures across one elevation."""
    corner_clearance_m = 0.80
    gap_m = 0.48
    usable_width_m = profile.width_m - 2.0 * corner_clearance_m
    width_m = min(1.70, (usable_width_m - gap_m * (len(names) - 1)) / len(names))
    if width_m < 0.90:
        raise ValueError("HOUSE_UPPER_FACADE_CAPACITY_EXCEEDED")
    left_m = centre_x_m - profile.width_m / 2.0 + corner_clearance_m
    return tuple(
        _Opening(
            f"house.window.{facade}.upper.{name}",
            left_m + width_m / 2.0 + index * (width_m + gap_m),
            width_m,
            bottom_z_m,
            height_m,
            reachable=False,
            facade=facade,
        )
        for index, name in enumerate(names)
    )


def _aligned_upper_elevation_windows(
    lower_openings: tuple[_Opening, ...],
    *,
    facade: str,
    names: tuple[str, ...],
    bottom_z_m: float,
    height_m: float,
) -> tuple[_Opening, ...]:
    """Stack ordinary upper windows directly above their lower facade bays."""
    if len(names) > len(lower_openings):
        raise ValueError("HOUSE_UPPER_ALIGNMENT_SOURCE_MISSING")
    if len(names) == len(lower_openings):
        source_openings = lower_openings
    else:
        source_indices = tuple(
            round(index * (len(lower_openings) - 1) / (len(names) - 1))
            for index in range(len(names))
        )
        source_openings = tuple(lower_openings[index] for index in source_indices)
    return tuple(
        _Opening(
            f"house.window.{facade}.upper.{name}",
            source.centre_x_m,
            source.width_m,
            bottom_z_m,
            height_m,
            reachable=False,
            facade=facade,
        )
        for name, source in zip(names, source_openings, strict=True)
    )


def _rear_openings(
    profile: HouseShellProfile, centre_x_m: float
) -> tuple[_Opening, ...]:
    """Define a back elevation that mirrors the selected storey capacity."""
    sill_z_m = profile.floor_z_m + 0.90
    ground_window_count = min(3, _front_window_count(profile))
    left_count = (ground_window_count + 1) // 2
    names = ("west", "centre", "east")[:ground_window_count]
    door_centre_x_m = centre_x_m - 0.25
    door_width_m = 1.05
    openings = [
        *_front_window_slots(
            profile,
            centre_x_m,
            door_centre_x_m,
            door_width_m,
            names[:left_count],
            left_side=True,
            sill_z_m=sill_z_m,
            pane_height_m=1.35,
            semantic_prefix="house.window.rear",
            facade="rear",
        ),
        _Opening(
            "house.door.rear",
            door_centre_x_m,
            door_width_m,
            profile.floor_z_m,
            2.1,
            is_door=True,
            facade="rear",
        ),
        *_front_window_slots(
            profile,
            centre_x_m,
            door_centre_x_m,
            door_width_m,
            names[left_count:],
            left_side=False,
            sill_z_m=sill_z_m,
            pane_height_m=1.35,
            semantic_prefix="house.window.rear",
            facade="rear",
        ),
    ]
    if profile.storeys == 2:
        openings.extend(
            _aligned_upper_elevation_windows(
                tuple(opening for opening in openings if not opening.is_door),
                facade="rear",
                names=("west", "centre", "east")[:ground_window_count],
                bottom_z_m=profile.floor_z_m + 3.05,
                height_m=1.35,
            )
        )
    return tuple(openings)


def _east_openings(
    profile: HouseShellProfile, right_x_m: float
) -> tuple[_Opening, ...]:
    """Define separated side windows and the side-access door aperture."""
    sill_z_m = profile.floor_z_m + 0.90
    return (
        _Opening(
            "house.window.side.east.front",
            right_x_m,
            1.25,
            sill_z_m,
            1.25,
            reachable=False,
            facade="east",
            centre_y_m=profile.front_y_m + profile.depth_m * 0.20,
        ),
        _Opening(
            "house.door.side.east",
            right_x_m,
            1.0,
            profile.floor_z_m,
            2.05,
            is_door=True,
            facade="east",
            centre_y_m=profile.front_y_m + profile.depth_m * 0.68,
        ),
        _Opening(
            "house.window.side.east.rear",
            right_x_m,
            1.15,
            sill_z_m,
            1.25,
            reachable=False,
            facade="east",
            centre_y_m=profile.front_y_m + profile.depth_m * 0.43,
        ),
    )


def _add_x_aperture_wall(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    left_x_m: float,
    right_x_m: float,
    openings: tuple[_Opening, ...],
    wall_thickness_m: float,
    *,
    facade: str,
    centre_y_m: float,
) -> None:
    """Fill an x-aligned facade around declared rectangular apertures.

    Horizontal bands let upper-storey and ground-storey windows share an x
    range while preserving genuine holes in the structural facade.
    """
    elevations = sorted(
        {
            profile.floor_z_m,
            _eaves_world_z_m(profile),
            *(opening.bottom_z_m for opening in openings),
            *(opening.bottom_z_m + opening.height_m for opening in openings),
        }
    )
    for band_index, (bottom_z_m, top_z_m) in enumerate(zip(elevations, elevations[1:])):
        occupied = sorted(
            (
                opening.centre_x_m - opening.width_m / 2.0,
                opening.centre_x_m + opening.width_m / 2.0,
            )
            for opening in openings
            if opening.bottom_z_m <= bottom_z_m
            and opening.bottom_z_m + opening.height_m >= top_z_m
        )
        cursor_x_m = left_x_m
        for interval_index, (opening_left_m, opening_right_m) in enumerate(occupied):
            _add_facade_block(
                objects,
                f"house.facade.{facade}.band.{band_index}.pier.{interval_index}",
                (cursor_x_m + opening_left_m) / 2.0,
                centre_y_m,
                bottom_z_m,
                top_z_m,
                opening_left_m - cursor_x_m,
                wall_thickness_m,
                facade,
            )
            cursor_x_m = max(cursor_x_m, opening_right_m)
        _add_facade_block(
            objects,
            f"house.facade.{facade}.band.{band_index}.pier.final",
            (cursor_x_m + right_x_m) / 2.0,
            centre_y_m,
            bottom_z_m,
            top_z_m,
            right_x_m - cursor_x_m,
            wall_thickness_m,
            facade,
        )


def _add_y_aperture_wall(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    front_y_m: float,
    rear_y_m: float,
    openings: tuple[_Opening, ...],
    wall_thickness_m: float,
    *,
    facade: str,
    centre_x_m: float,
) -> None:
    """Fill a y-aligned facade around side-access openings without overlays."""
    elevations = sorted(
        {
            profile.floor_z_m,
            _eaves_world_z_m(profile),
            *(opening.bottom_z_m for opening in openings),
            *(opening.bottom_z_m + opening.height_m for opening in openings),
        }
    )
    for band_index, (bottom_z_m, top_z_m) in enumerate(zip(elevations, elevations[1:])):
        occupied = sorted(
            (
                _opening_lateral_m(opening) - opening.width_m / 2.0,
                _opening_lateral_m(opening) + opening.width_m / 2.0,
            )
            for opening in openings
            if opening.bottom_z_m <= bottom_z_m
            and opening.bottom_z_m + opening.height_m >= top_z_m
        )
        cursor_y_m = front_y_m
        for interval_index, (opening_front_m, opening_rear_m) in enumerate(occupied):
            _add_side_facade_block(
                objects,
                f"house.facade.{facade}.band.{band_index}.pier.{interval_index}",
                centre_x_m,
                (cursor_y_m + opening_front_m) / 2.0,
                bottom_z_m,
                top_z_m,
                opening_front_m - cursor_y_m,
                wall_thickness_m,
                facade,
            )
            cursor_y_m = max(cursor_y_m, opening_rear_m)
        _add_side_facade_block(
            objects,
            f"house.facade.{facade}.band.{band_index}.pier.final",
            centre_x_m,
            (cursor_y_m + rear_y_m) / 2.0,
            bottom_z_m,
            top_z_m,
            rear_y_m - cursor_y_m,
            wall_thickness_m,
            facade,
        )


def _add_facade_block(
    objects: list[SceneObject],
    semantic_id: str,
    centre_x_m: float,
    centre_y_m: float,
    bottom_z_m: float,
    top_z_m: float,
    width_m: float,
    thickness_m: float,
    facade: str,
) -> None:
    """Add one positive-area facade portion, skipping zero-width boundaries."""
    if width_m <= 0.001 or top_z_m <= bottom_z_m:
        return
    objects.append(
        _object(
            semantic_id,
            SceneObjectKind.FACADE,
            centre_x_m,
            centre_y_m,
            (bottom_z_m + top_z_m) / 2.0,
            width_m,
            thickness_m,
            top_z_m - bottom_z_m,
            SurfaceMaterial.BRICK,
            parent_id="house.main",
            tags=(f"{facade}-facade", "structural-wall"),
        )
    )


def _add_side_facade_block(
    objects: list[SceneObject],
    semantic_id: str,
    centre_x_m: float,
    centre_y_m: float,
    bottom_z_m: float,
    top_z_m: float,
    length_m: float,
    thickness_m: float,
    facade: str,
) -> None:
    """Add one positive-length y-aligned facade member."""
    if length_m <= 0.001 or top_z_m <= bottom_z_m:
        return
    objects.append(
        _object(
            semantic_id,
            SceneObjectKind.FACADE,
            centre_x_m,
            centre_y_m,
            (bottom_z_m + top_z_m) / 2.0,
            thickness_m,
            length_m,
            top_z_m - bottom_z_m,
            SurfaceMaterial.BRICK,
            parent_id="house.main",
            tags=(f"{facade}-facade", "structural-wall"),
        )
    )


def _opening_lateral_m(opening: _Opening) -> float:
    """Return an aperture's horizontal coordinate in its facade plane."""
    if opening.facade in {"front", "rear"}:
        return opening.centre_x_m
    if opening.centre_y_m is not None:
        return opening.centre_y_m
    raise ValueError(f"side opening {opening.semantic_stem} lacks a y coordinate")


def _add_opening_geometry(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    opening: _Opening,
    wall_thickness_m: float,
) -> None:
    """Add orientation-aware assemblies inside real facade openings."""
    lateral_m = _opening_lateral_m(opening)
    plane_m, outward = _opening_plane(profile, opening)

    def member(
        semantic_id: str,
        kind: SceneObjectKind,
        lateral: float,
        plane_offset: float,
        center_z_m: float,
        lateral_size_m: float,
        depth_m: float,
        size_z_m: float,
        material: SurfaceMaterial,
        *,
        protected: bool = False,
        reachable: bool | None = None,
        tags: tuple[str, ...] = (),
    ) -> SceneObject:
        return _facade_member(
            semantic_id,
            kind,
            opening,
            lateral,
            plane_m + outward * plane_offset,
            center_z_m,
            lateral_size_m,
            depth_m,
            size_z_m,
            material,
            protected=protected,
            reachable=reachable,
            tags=tags,
        )

    if opening.is_door:
        objects.append(
            member(
                opening.semantic_stem,
                SceneObjectKind.DOOR,
                lateral_m,
                0.03,
                opening.bottom_z_m + opening.height_m / 2.0,
                opening.width_m - 0.08,
                0.08,
                opening.height_m - 0.08,
                SurfaceMaterial.TIMBER,
                tags=(f"{opening.facade}-door",),
            )
        )
        for side, direction in (("west", -1.0), ("east", 1.0)):
            objects.append(
                member(
                    f"{opening.semantic_stem}.frame.{side}",
                    SceneObjectKind.WINDOW_FRAME,
                    lateral_m + direction * (opening.width_m / 2.0 - 0.07),
                    0.11,
                    opening.bottom_z_m + opening.height_m / 2.0,
                    0.14,
                    0.12,
                    opening.height_m,
                    SurfaceMaterial.UPVC,
                    protected=True,
                    tags=("door-frame", side),
                )
            )
        objects.extend(
            (
                member(
                    f"{opening.semantic_stem}.frame.top",
                    SceneObjectKind.WINDOW_FRAME,
                    lateral_m,
                    0.11,
                    opening.bottom_z_m + opening.height_m - 0.07,
                    opening.width_m,
                    0.12,
                    0.14,
                    SurfaceMaterial.UPVC,
                    protected=True,
                    tags=("door-frame", "top"),
                ),
                member(
                    f"{opening.semantic_stem}.threshold",
                    SceneObjectKind.STEP,
                    lateral_m,
                    0.22,
                    profile.floor_z_m + 0.06,
                    opening.width_m + 0.2,
                    0.34,
                    0.12,
                    SurfaceMaterial.STONE,
                    protected=True,
                    tags=("door-threshold", "facade-connection", opening.facade),
                ),
                member(
                    f"{opening.semantic_stem}.glazing",
                    SceneObjectKind.PANE,
                    lateral_m + opening.width_m * 0.18,
                    0.1,
                    opening.bottom_z_m + opening.height_m * 0.68,
                    opening.width_m * 0.34,
                    0.025,
                    opening.height_m * 0.42,
                    SurfaceMaterial.GLASS,
                    reachable=False,
                    tags=("door-glazing", "non-target", opening.facade),
                ),
            )
        )
        return

    frame_width_m = 0.11
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            member(
                f"{opening.semantic_stem}.frame.{side}",
                SceneObjectKind.WINDOW_FRAME,
                lateral_m + direction * (opening.width_m / 2.0 - frame_width_m / 2.0),
                0.1,
                opening.bottom_z_m + opening.height_m / 2.0,
                frame_width_m,
                0.1,
                opening.height_m,
                SurfaceMaterial.UPVC,
                protected=True,
                tags=("window-frame",),
            )
        )
    for edge, z_m in (
        ("bottom", opening.bottom_z_m + frame_width_m / 2.0),
        ("top", opening.bottom_z_m + opening.height_m - frame_width_m / 2.0),
    ):
        objects.append(
            member(
                f"{opening.semantic_stem}.frame.{edge}",
                SceneObjectKind.WINDOW_FRAME,
                lateral_m,
                0.1,
                z_m,
                opening.width_m,
                0.1,
                frame_width_m,
                SurfaceMaterial.UPVC,
                protected=True,
                tags=("window-frame",),
            )
        )
    mullion_width_m = 0.075
    transom_height_m = 0.075
    clear_width_m = opening.width_m - 2.0 * frame_width_m
    clear_height_m = opening.height_m - 2.0 * frame_width_m
    pane_width_m = (clear_width_m - mullion_width_m) / 2.0
    pane_height_m = (clear_height_m - transom_height_m) / 2.0
    objects.extend(
        (
            member(
                f"{opening.semantic_stem}.mullion.center",
                SceneObjectKind.WINDOW_FRAME,
                lateral_m,
                0.1,
                opening.bottom_z_m + opening.height_m / 2.0,
                mullion_width_m,
                0.1,
                clear_height_m,
                SurfaceMaterial.UPVC,
                protected=True,
                tags=("window-mullion",),
            ),
            member(
                f"{opening.semantic_stem}.transom.center",
                SceneObjectKind.WINDOW_FRAME,
                lateral_m,
                0.1,
                opening.bottom_z_m + opening.height_m / 2.0,
                clear_width_m,
                0.1,
                transom_height_m,
                SurfaceMaterial.UPVC,
                protected=True,
                tags=("window-transom",),
            ),
            member(
                f"{opening.semantic_stem}.lintel",
                SceneObjectKind.FACADE,
                lateral_m,
                -0.02,
                opening.bottom_z_m + opening.height_m + 0.08,
                opening.width_m + 0.16,
                wall_thickness_m + 0.04,
                0.16,
                SurfaceMaterial.STONE,
                protected=True,
                tags=("window-lintel",),
            ),
        )
    )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            member(
                f"{opening.semantic_stem}.reveal.{side}",
                SceneObjectKind.FACADE,
                lateral_m + direction * (opening.width_m / 2.0 - 0.025),
                -0.01,
                opening.bottom_z_m + opening.height_m / 2.0,
                0.05,
                wall_thickness_m,
                opening.height_m,
                SurfaceMaterial.RENDER,
                tags=("window-reveal", side),
            )
        )
    for row, z_m in (
        ("lower", opening.bottom_z_m + frame_width_m + pane_height_m / 2.0),
        (
            "upper",
            opening.bottom_z_m
            + frame_width_m
            + pane_height_m
            + transom_height_m
            + pane_height_m / 2.0,
        ),
    ):
        for column, direction in (("left", -1.0), ("right", 1.0)):
            suffix = (
                "pane"
                if row == "lower" and column == "left"
                else f"pane.{row}.{column}"
            )
            objects.append(
                member(
                    f"{opening.semantic_stem}.{suffix}",
                    SceneObjectKind.PANE,
                    lateral_m
                    + direction * (mullion_width_m / 2.0 + pane_width_m / 2.0),
                    0.04,
                    z_m,
                    pane_width_m,
                    0.035,
                    pane_height_m,
                    SurfaceMaterial.GLASS,
                    reachable=opening.reachable,
                    tags=(
                        "cleanable",
                        f"{opening.facade}-glazing",
                        f"pane-{row}-{column}",
                    ),
                )
            )
    variant = _window_grid_variant(opening.semantic_stem)
    if variant == "four-light":
        for index, offset_m in enumerate((-clear_width_m / 4.0, clear_width_m / 4.0)):
            objects.append(
                member(
                    f"{opening.semantic_stem}.mullion.variant.{index}",
                    SceneObjectKind.WINDOW_FRAME,
                    lateral_m + offset_m,
                    0.12,
                    opening.bottom_z_m + opening.height_m / 2.0,
                    mullion_width_m,
                    0.12,
                    clear_height_m,
                    SurfaceMaterial.UPVC,
                    protected=True,
                    tags=("window-mullion", "four-light", "physical-grid"),
                )
            )
    elif variant == "three-row":
        for index, offset_m in enumerate((-clear_height_m / 6.0, clear_height_m / 6.0)):
            objects.append(
                member(
                    f"{opening.semantic_stem}.transom.variant.{index}",
                    SceneObjectKind.WINDOW_FRAME,
                    lateral_m,
                    0.12,
                    opening.bottom_z_m + opening.height_m / 2.0 + offset_m,
                    clear_width_m,
                    0.12,
                    transom_height_m,
                    SurfaceMaterial.UPVC,
                    protected=True,
                    tags=("window-transom", "three-row", "physical-grid"),
                )
            )
    objects.append(
        member(
            f"{opening.semantic_stem}.sill",
            SceneObjectKind.WINDOW_SILL,
            lateral_m,
            0.22,
            opening.bottom_z_m - 0.055,
            opening.width_m + 0.18,
            0.32,
            0.11,
            SurfaceMaterial.STONE,
            protected=True,
            tags=("projecting-sill",),
        )
    )


def _window_grid_variant(semantic_stem: str) -> str:
    """Choose visible, physical glazing-grid variations by stable aperture ID."""
    if semantic_stem.endswith(("centre-west", "upper.centre", "rear.centre")):
        return "four-light"
    if semantic_stem.endswith(("centre-east", "upper.east", "rear.east")):
        return "three-row"
    return "two-over-two"


def _opening_plane(
    profile: HouseShellProfile, opening: _Opening
) -> tuple[float, float]:
    """Return facade-plane coordinate and outward sign for one opening."""
    if opening.facade == "front":
        return profile.front_y_m, -1.0
    if opening.facade == "rear":
        return profile.front_y_m + profile.depth_m, 1.0
    if opening.facade == "east":
        return opening.centre_x_m, 1.0
    raise ValueError(f"unsupported facade {opening.facade}")


def _facade_member(
    semantic_id: str,
    kind: SceneObjectKind,
    opening: _Opening,
    lateral_m: float,
    plane_m: float,
    center_z_m: float,
    lateral_size_m: float,
    depth_m: float,
    size_z_m: float,
    material: SurfaceMaterial,
    *,
    protected: bool = False,
    reachable: bool | None = None,
    tags: tuple[str, ...] = (),
) -> SceneObject:
    """Map facade-local member dimensions into the scene's x/y frame."""
    if opening.facade in {"front", "rear"}:
        return _object(
            semantic_id,
            kind,
            lateral_m,
            plane_m,
            center_z_m,
            lateral_size_m,
            depth_m,
            size_z_m,
            material,
            parent_id="house.main",
            protected=protected,
            reachable=reachable,
            tags=tags,
        )
    return _object(
        semantic_id,
        kind,
        plane_m,
        lateral_m,
        center_z_m,
        depth_m,
        lateral_size_m,
        size_z_m,
        material,
        parent_id="house.main",
        protected=protected,
        reachable=reachable,
        tags=tags,
    )


def _add_roof(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Select an explicit structural roof form from the sampled house grammar."""
    if profile.roof_form == "gable":
        _add_gable_roof(objects, profile, centre_x_m)
        return
    if profile.roof_form == "flat":
        roof_overhang_m = 0.225
        roof_thickness_m = 0.2
        roof_z_m = _eaves_world_z_m(profile) + roof_thickness_m / 2.0
        objects.append(
            _object(
                "house.roof.west",
                SceneObjectKind.ROOF,
                centre_x_m,
                profile.front_y_m + profile.depth_m / 2.0,
                roof_z_m,
                profile.width_m + 2.0 * roof_overhang_m,
                profile.depth_m + 2.0 * roof_overhang_m,
                roof_thickness_m,
                SurfaceMaterial.SLATE,
                parent_id="house.main",
                tags=("flat-roof", "bounded-roof"),
            )
        )
        _add_flat_roof_fascia(objects, profile, centre_x_m, roof_z_m, roof_overhang_m)
        return
    _add_hip_roof(objects, profile, centre_x_m)


def _add_flat_roof_fascia(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    centre_x_m: float,
    roof_z_m: float,
    roof_overhang_m: float,
) -> None:
    """Close a bounded flat roof with physical, weather-facing perimeter edges."""
    fascia_depth_m = 0.1
    fascia_height_m = 0.26
    half_width_m = profile.width_m / 2.0 + roof_overhang_m
    half_depth_m = profile.depth_m / 2.0 + roof_overhang_m
    for side, x_m, y_m, size_x_m, size_y_m in (
        (
            "front",
            centre_x_m,
            profile.front_y_m - roof_overhang_m + fascia_depth_m / 2.0,
            profile.width_m + 2.0 * roof_overhang_m,
            fascia_depth_m,
        ),
        (
            "rear",
            centre_x_m,
            profile.front_y_m
            + profile.depth_m
            + roof_overhang_m
            - fascia_depth_m / 2.0,
            profile.width_m + 2.0 * roof_overhang_m,
            fascia_depth_m,
        ),
        (
            "west",
            centre_x_m - half_width_m + fascia_depth_m / 2.0,
            profile.front_y_m + profile.depth_m / 2.0,
            fascia_depth_m,
            2.0 * half_depth_m,
        ),
        (
            "east",
            centre_x_m + half_width_m - fascia_depth_m / 2.0,
            profile.front_y_m + profile.depth_m / 2.0,
            fascia_depth_m,
            2.0 * half_depth_m,
        ),
    ):
        objects.append(
            _object(
                f"house.roof.fascia.{side}",
                SceneObjectKind.ROOF_FASCIA,
                x_m,
                y_m,
                roof_z_m,
                size_x_m,
                size_y_m,
                fascia_height_m,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("roof-fascia", "flat-roof-edge", side),
            )
        )


def _add_gable_glazing(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add a real triangular gable pane rather than approximating it as a box."""
    rise_m = profile.width_m * tan(radians(profile.roof_pitch_deg)) / 2.0
    objects.append(
        SceneObject(
            semantic_id="house.window.gable.front.pane.triangle",
            kind=SceneObjectKind.PANE,
            interaction_role=InteractionRole.STATIC_COLLIDABLE,
            geometry=GablePrismGeometry(
                center_x_m=centre_x_m,
                center_y_m=profile.front_y_m - 0.03,
                center_z_m=_eaves_world_z_m(profile) + rise_m * 0.28,
                size_x_m=min(1.6, profile.width_m * 0.24),
                size_y_m=0.04,
                size_z_m=rise_m * 0.55,
                pitch_deg=profile.roof_pitch_deg,
            ),
            material=SurfaceMaterial.GLASS,
            owner="customer",
            parent_id="house.main",
            reachable=False,
            tags=("gable-glazing", "triangular-pane", "complex-glazing", "non-target"),
        )
    )


def _add_supported_glazing_forms(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add bounded exact-outline panes and their physical picture surrounds.

    These are mounted just proud of the front facade so their silhouette is
    visible to both USD and Genesis.  Every outline stays non-target until the
    cleaning policy has an exact supported local boundary implementation.
    """
    plane_y_m = profile.front_y_m - 0.05
    base_z_m = profile.floor_z_m + 1.45
    forms = (
        (
            "arch",
            centre_x_m - profile.width_m * 0.43,
            base_z_m,
            _arch_outline(0.52, 0.62),
        ),
        (
            "circle",
            centre_x_m + profile.width_m * 0.09,
            base_z_m,
            _ellipse_outline(0.43, 0.43),
        ),
        (
            "ellipse",
            centre_x_m - profile.width_m * 0.43,
            min(base_z_m + 2.05, _eaves_world_z_m(profile) - 0.5),
            _ellipse_outline(0.48, 0.30),
        ),
        (
            "trapezoid",
            centre_x_m + profile.width_m * 0.09,
            min(base_z_m + 2.05, _eaves_world_z_m(profile) - 0.5),
            ((-0.52, -0.34), (0.52, -0.34), (0.34, 0.34), (-0.34, 0.34)),
        ),
    )
    for form, x_m, z_m, outline in forms:
        prefix = f"house.window.complex.{form}"
        objects.append(
            SceneObject(
                semantic_id=f"{prefix}.pane",
                kind=SceneObjectKind.PANE,
                interaction_role=InteractionRole.STATIC_COLLIDABLE,
                geometry=PolygonPaneGeometry(
                    center_x_m=x_m,
                    center_y_m=plane_y_m,
                    center_z_m=z_m,
                    vertices_xz_m=outline,
                    thickness_m=0.035,
                ),
                material=SurfaceMaterial.GLASS,
                owner="customer",
                parent_id="house.main",
                reachable=False,
                tags=(
                    "complex-glazing",
                    f"{form}-pane",
                    "exact-boundary",
                    "non-target",
                ),
            )
        )
        _add_picture_surround(objects, prefix, x_m, plane_y_m, z_m, outline)


def _arch_outline(
    radius_x_m: float, height_m: float
) -> tuple[tuple[float, float], ...]:
    """Return a counter-clockwise segmental-arch outline in local pane space."""
    return (
        (-radius_x_m, -height_m),
        (radius_x_m, -height_m),
        (radius_x_m, 0.0),
        *(
            (radius_x_m * cos(angle), height_m * sin(angle))
            for angle in (pi / 6, pi / 3, pi / 2, 2 * pi / 3, 5 * pi / 6)
        ),
        (-radius_x_m, 0.0),
    )


def _ellipse_outline(
    radius_x_m: float, radius_z_m: float
) -> tuple[tuple[float, float], ...]:
    """Return a deterministic 12-sided counter-clockwise ellipse approximation."""
    return tuple(
        (
            radius_x_m * cos(2.0 * pi * index / 12.0),
            radius_z_m * sin(2.0 * pi * index / 12.0),
        )
        for index in range(12)
    )


def _add_picture_surround(
    objects: list[SceneObject],
    prefix: str,
    x_m: float,
    y_m: float,
    z_m: float,
    outline: tuple[tuple[float, float], ...],
) -> None:
    """Add four physical exterior surround members around an exact pane outline."""
    left_x_m = min(point[0] for point in outline)
    right_x_m = max(point[0] for point in outline)
    bottom_z_m = min(point[1] for point in outline)
    top_z_m = max(point[1] for point in outline)
    width_m = right_x_m - left_x_m + 0.16
    height_m = top_z_m - bottom_z_m + 0.16
    for side, member_x_m, member_z_m, size_x_m, size_z_m in (
        ("west", x_m + left_x_m - 0.04, z_m, 0.08, height_m),
        ("east", x_m + right_x_m + 0.04, z_m, 0.08, height_m),
        ("bottom", x_m, z_m + bottom_z_m - 0.04, width_m, 0.08),
        ("top", x_m, z_m + top_z_m + 0.04, width_m, 0.08),
    ):
        objects.append(
            _object(
                f"{prefix}.frame.surround.{side}",
                SceneObjectKind.WINDOW_FRAME,
                member_x_m,
                y_m - 0.035,
                member_z_m,
                size_x_m,
                0.10,
                size_z_m,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("picture-surround", "exterior-member", "complex-glazing"),
            )
        )


def _add_hip_roof(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Create one watertight mesh with four true triangular/trapezoidal hip faces."""
    rise_m = (
        min(profile.width_m, profile.depth_m)
        * tan(radians(profile.roof_pitch_deg))
        / 2.0
    )
    ridge_z_m = _eaves_world_z_m(profile) + rise_m
    objects.append(
        SceneObject(
            semantic_id="house.roof.west",
            kind=SceneObjectKind.ROOF,
            interaction_role=InteractionRole.STATIC_COLLIDABLE,
            geometry=HipRoofGeometry(
                center_x_m=centre_x_m,
                center_y_m=profile.front_y_m + profile.depth_m / 2.0,
                center_z_m=(_eaves_world_z_m(profile) + ridge_z_m) / 2.0,
                size_x_m=profile.width_m + 0.4,
                size_y_m=profile.depth_m + 0.4,
                size_z_m=rise_m,
            ),
            material=SurfaceMaterial.SLATE,
            owner="customer",
            parent_id="house.main",
            protected=True,
            tags=("hipped-roof", "watertight-hip-mesh"),
        )
    )
    objects.append(
        _object(
            "house.roof.ridge",
            SceneObjectKind.ROOF_RIDGE,
            centre_x_m,
            profile.front_y_m + profile.depth_m / 2.0,
            ridge_z_m,
            0.22,
            min(profile.width_m, profile.depth_m) * 0.28,
            0.18,
            SurfaceMaterial.METAL,
            parent_id="house.main",
            protected=True,
            tags=("hip-ridge",),
        )
    )


def _add_gable_roof(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Create a closed gable roof with planes, ridge, fascia and soffit.

    The roof planes provide the weather surface and collision envelope. Ridge,
    fascia and soffit members close the exposed visual silhouette so the roof is
    an architectural assembly rather than two isolated rotated slabs.
    """
    roof_thickness_m = 0.16
    half_width_m = profile.width_m / 2.0
    overhang_x_m = 0.32
    overhang_y_m = 0.25
    pitch_rad = radians(profile.roof_pitch_deg)
    wall_rise_m = half_width_m * tan(pitch_rad)
    outer_run_m = half_width_m + overhang_x_m
    eaves_z_m = _eaves_world_z_m(profile)
    outer_eave_z_m = eaves_z_m - overhang_x_m * tan(pitch_rad)
    slope_length_m = outer_run_m / cos(pitch_rad)
    roof_z_m = (
        outer_eave_z_m + eaves_z_m + wall_rise_m
    ) / 2.0 + roof_thickness_m * cos(pitch_rad) / 2.0
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            _object(
                f"house.roof.{side}",
                SceneObjectKind.ROOF,
                centre_x_m + direction * outer_run_m / 2.0,
                profile.front_y_m + profile.depth_m / 2.0,
                roof_z_m,
                slope_length_m,
                profile.depth_m + 2.0 * overhang_y_m,
                roof_thickness_m,
                SurfaceMaterial.SLATE,
                parent_id="house.main",
                pitch_deg=direction * profile.roof_pitch_deg,
                tags=("pitched-roof", side),
            )
        )
    for end, y_m in (
        ("front", profile.front_y_m + 0.12),
        ("rear", profile.front_y_m + profile.depth_m - 0.12),
    ):
        objects.append(
            SceneObject(
                semantic_id=f"house.gable.{end}",
                kind=SceneObjectKind.GABLE,
                interaction_role=InteractionRole.STATIC_COLLIDABLE,
                geometry=GablePrismGeometry(
                    center_x_m=centre_x_m,
                    center_y_m=y_m,
                    center_z_m=eaves_z_m + wall_rise_m / 2.0,
                    size_x_m=profile.width_m,
                    size_y_m=0.24,
                    size_z_m=wall_rise_m,
                    pitch_deg=profile.roof_pitch_deg,
                ),
                material=SurfaceMaterial.BRICK,
                owner="customer",
                parent_id="house.main",
                protected=True,
                tags=("gable", "watertight-gable-prism", end),
            )
        )
    objects.append(
        _object(
            "house.roof.ridge",
            SceneObjectKind.ROOF_RIDGE,
            centre_x_m,
            profile.front_y_m + profile.depth_m / 2.0,
            eaves_z_m + wall_rise_m + roof_thickness_m * cos(pitch_rad),
            0.18,
            profile.depth_m + 2.0 * overhang_y_m + 0.08,
            0.18,
            SurfaceMaterial.METAL,
            parent_id="house.main",
            protected=True,
            tags=("roof-ridge", "weatherproofing"),
        )
    )
    for end, y_m in (
        ("front", profile.front_y_m - overhang_y_m),
        ("rear", profile.front_y_m + profile.depth_m + overhang_y_m),
    ):
        for side, direction in (("west", -1.0), ("east", 1.0)):
            objects.append(
                _object(
                    f"house.roof.fascia.{end}.{side}",
                    SceneObjectKind.ROOF_FASCIA,
                    centre_x_m + direction * outer_run_m / 2.0,
                    y_m,
                    roof_z_m,
                    slope_length_m + 0.04,
                    0.12,
                    0.22,
                    SurfaceMaterial.TIMBER,
                    parent_id="house.main",
                    protected=True,
                    pitch_deg=direction * profile.roof_pitch_deg,
                    tags=("roof-fascia", end, side),
                )
            )
        objects.append(
            _object(
                f"house.roof.soffit.{end}",
                SceneObjectKind.ROOF_SOFFIT,
                centre_x_m,
                y_m,
                eaves_z_m - 0.06,
                profile.width_m + 2.0 * overhang_x_m,
                0.28,
                0.12,
                SurfaceMaterial.RENDER,
                parent_id="house.main",
                protected=True,
                tags=("roof-soffit", end),
            )
        )


def _add_eaves_and_chimney(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    centre_x_m: float,
    left_x_m: float,
) -> None:
    """Add stable drainage and chimney members that define a residential shell."""
    rear_y_m = profile.front_y_m + profile.depth_m
    objects.extend(
        (
            _object(
                "house.gutter.front",
                SceneObjectKind.GUTTER,
                centre_x_m,
                profile.front_y_m - 0.15,
                _eaves_world_z_m(profile) - 0.08,
                profile.width_m + 0.45,
                0.12,
                0.12,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "front-eaves"),
            ),
            _object(
                "house.gutter.rear",
                SceneObjectKind.GUTTER,
                centre_x_m,
                rear_y_m + 0.15,
                _eaves_world_z_m(profile) - 0.08,
                profile.width_m + 0.45,
                0.12,
                0.12,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "rear-eaves"),
            ),
            _object(
                "house.downpipe.front.west",
                SceneObjectKind.DOWNPIPE,
                left_x_m + 0.18,
                profile.front_y_m - 0.17,
                profile.floor_z_m + profile.eaves_z_m / 2.0,
                0.12,
                0.12,
                profile.eaves_z_m,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "projecting-facade-fixture"),
            ),
            _object(
                "house.downpipe.front.east",
                SceneObjectKind.DOWNPIPE,
                centre_x_m + (centre_x_m - left_x_m) - 0.18,
                profile.front_y_m - 0.17,
                profile.floor_z_m + profile.eaves_z_m / 2.0,
                0.12,
                0.12,
                profile.eaves_z_m,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "projecting-facade-fixture"),
            ),
            _object(
                "house.downpipe.rear.west",
                SceneObjectKind.DOWNPIPE,
                left_x_m + 0.18,
                rear_y_m + 0.17,
                profile.floor_z_m + profile.eaves_z_m / 2.0,
                0.12,
                0.12,
                profile.eaves_z_m,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "rear-facade-fixture"),
            ),
            _object(
                "house.downpipe.rear.east",
                SceneObjectKind.DOWNPIPE,
                centre_x_m + (centre_x_m - left_x_m) - 0.18,
                rear_y_m + 0.17,
                profile.floor_z_m + profile.eaves_z_m / 2.0,
                0.12,
                0.12,
                profile.eaves_z_m,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "rear-facade-fixture"),
            ),
        )
    )
    chimney_base_z_m = _chimney_roof_surface_z_m(profile) - 0.18
    objects.append(
        _object(
            "house.chimney.main",
            SceneObjectKind.CHIMNEY,
            centre_x_m - profile.width_m * 0.17,
            profile.front_y_m + profile.depth_m * 0.58,
            chimney_base_z_m + 1.55 / 2.0,
            0.72,
            0.72,
            1.55,
            SurfaceMaterial.BRICK,
            parent_id="house.main",
            protected=True,
            tags=("chimney", "roof-penetration"),
        )
    )
    objects.append(
        _object(
            "house.chimney.main.pot",
            SceneObjectKind.CHIMNEY,
            centre_x_m - profile.width_m * 0.17,
            profile.front_y_m + profile.depth_m * 0.58,
            chimney_base_z_m + 1.55 + 0.5 / 2.0,
            0.46,
            0.46,
            0.5,
            SurfaceMaterial.METAL,
            parent_id="house.chimney.main",
            protected=True,
            tags=("chimney", "chimney-pot"),
        )
    )


def _add_entry_steps(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Model raised-basement stairs as physical risers, not a painted slope."""
    for index in range(3):
        # Index zero is nearest the facade.  It must be the highest riser so a
        # pedestrian travelling out toward the street descends rather than
        # climbing away from the front door.
        height_m = (3 - index) * profile.floor_z_m / 3.0
        objects.append(
            _object(
                f"house.entry.step.{index + 1}",
                SceneObjectKind.STEP,
                centre_x_m - 0.25,
                profile.front_y_m - 0.25 - index * 0.22,
                height_m / 2.0,
                1.5,
                0.44,
                height_m,
                SurfaceMaterial.STONE,
                parent_id="house.main",
                tags=("entrance-stair",),
            )
        )


def _add_porch(
    objects: list[SceneObject], profile: HouseShellProfile, door_centre_x_m: float
) -> None:
    """Add a shallow porch canopy and columns that can occlude an approach."""
    objects.extend(
        (
            _object(
                "house.porch.canopy",
                SceneObjectKind.PORCH,
                door_centre_x_m,
                profile.front_y_m - 0.55,
                profile.floor_z_m + 2.35,
                1.25,
                1.1,
                0.14,
                SurfaceMaterial.SLATE,
                parent_id="house.main",
                tags=("porch-canopy",),
            ),
            _object(
                "house.porch.column.west",
                SceneObjectKind.PORCH,
                door_centre_x_m - 0.47,
                profile.front_y_m - 0.92,
                profile.floor_z_m + 1.1,
                0.16,
                0.16,
                2.2,
                SurfaceMaterial.RENDER,
                parent_id="house.main",
                tags=("porch-column",),
            ),
            _object(
                "house.porch.column.east",
                SceneObjectKind.PORCH,
                door_centre_x_m + 0.47,
                profile.front_y_m - 0.92,
                profile.floor_z_m + 1.1,
                0.16,
                0.16,
                2.2,
                SurfaceMaterial.RENDER,
                parent_id="house.main",
                tags=("porch-column",),
            ),
        )
    )


def _add_box_bay(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    centre_x_m: float,
    side: str,
) -> None:
    """Model a projecting box bay with separate front and angled side glazing."""
    direction = -1.0 if side == "west" else 1.0
    bay_x_m = centre_x_m + direction * profile.width_m * 0.29
    bay_y_m = profile.front_y_m - 0.62
    bottom_z_m = profile.floor_z_m + 0.85
    prefix = "house.bay" if profile.bay_count < 2 else f"house.bay.{side}"
    objects.extend(
        (
            _object(
                f"{prefix}.foundation",
                SceneObjectKind.BAY,
                bay_x_m,
                bay_y_m + 0.35,
                bottom_z_m / 2.0,
                2.7,
                1.35,
                bottom_z_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=("box-bay", "foundation"),
            ),
            _object(
                f"{prefix}.front.pane",
                SceneObjectKind.PANE,
                bay_x_m,
                bay_y_m,
                bottom_z_m + 0.82,
                1.65,
                0.035,
                1.45,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("cleanable", "bay-front", "complex-glazing"),
            ),
            _object(
                f"{prefix}.front.mullion",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m,
                bay_y_m - 0.03,
                bottom_z_m + 0.82,
                0.075,
                0.10,
                1.45,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("box-bay", "exterior-member"),
            ),
            _object(
                f"{prefix}.front.applied-strip.horizontal",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m,
                bay_y_m - 0.055,
                bottom_z_m + 0.82,
                1.65,
                0.055,
                0.055,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("box-bay", "applied-strip", "exterior-member"),
            ),
            _object(
                f"{prefix}.front.printed-grid.horizontal",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m,
                bay_y_m - 0.025,
                bottom_z_m + 1.12,
                1.55,
                0.02,
                0.025,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                interaction_role=InteractionRole.KINEMATIC_VISUAL,
                tags=("box-bay", "printed-grid", "non-colliding-grid"),
            ),
            _object(
                f"{prefix}.front.bonded-strip.vertical",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m - 0.52,
                bay_y_m - 0.055,
                bottom_z_m + 0.82,
                0.055,
                0.055,
                1.36,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("box-bay", "bonded-strip", "exterior-member"),
            ),
            _object(
                f"{prefix}.front.removable-strip.vertical",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m + 0.52,
                bay_y_m - 0.055,
                bottom_z_m + 0.82,
                0.055,
                0.055,
                1.36,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("box-bay", "removable-strip", "exterior-member"),
            ),
            _object(
                f"{prefix}.front.between-glass-strip.vertical",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m,
                bay_y_m + 0.005,
                bottom_z_m + 0.82,
                0.035,
                0.018,
                1.32,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                interaction_role=InteractionRole.KINEMATIC_VISUAL,
                tags=("box-bay", "between-glass-strip", "non-colliding-grid"),
            ),
        )
    )
    for side_name, side_direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            _object(
                f"{prefix}.side.{side_name}",
                SceneObjectKind.PANE,
                bay_x_m + side_direction * 1.05,
                bay_y_m + 0.38,
                bottom_z_m + 0.82,
                0.18,
                1.05,
                1.65,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                yaw_deg=side_direction * 32.0,
                reachable=False,
                tags=("box-bay", "angled-side", "complex-glazing", "non-target"),
            )
        )


def _add_rear_conservatory(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add a genuinely multi-plane rear glazed extension, not a rear flat."""
    if profile.rear_extension_rear_y_m is None:
        raise ValueError("CONSERVATORY_REQUIRES_EXTENSION_REAR_BOUNDARY")
    # This is the named outer boundary of the actual rear-extension component,
    # supplied by the site compiler; no house-relative placement offset leaks
    # across aggregate compilers.
    attachment_y_m = profile.rear_extension_rear_y_m
    outer_y_m = attachment_y_m + 1.35
    base_z_m = 0.20
    pane_height_m = 2.30
    pane_center_z_m = base_z_m + pane_height_m / 2.0
    objects.extend(
        (
            _object(
                "house.conservatory.foundation",
                SceneObjectKind.EXTENSION,
                centre_x_m,
                (attachment_y_m + outer_y_m) / 2.0,
                base_z_m / 2.0,
                3.10,
                outer_y_m - attachment_y_m,
                base_z_m,
                SurfaceMaterial.CONCRETE,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "foundation", "ground-supported"),
            ),
            _object(
                "house.conservatory.base-rail.outer",
                SceneObjectKind.WINDOW_SILL,
                centre_x_m,
                outer_y_m + 0.04,
                base_z_m,
                3.10,
                0.10,
                0.12,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "base-rail", "exterior-member"),
            ),
        )
    )
    for index, offset_x_m in enumerate((-1.0, 0.0, 1.0), start=1):
        objects.append(
            _object(
                f"house.conservatory.rear.pane.{index}",
                SceneObjectKind.PANE,
                centre_x_m + offset_x_m,
                outer_y_m,
                pane_center_z_m,
                0.85,
                0.035,
                2.3,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("conservatory", "non-target", "rear-glazing", "multi-plane"),
            )
        )
    for index, offset_x_m in enumerate((-1.45, -0.5, 0.5, 1.45), start=1):
        objects.append(
            _object(
                f"house.conservatory.rear.mullion.{index}",
                SceneObjectKind.WINDOW_FRAME,
                centre_x_m + offset_x_m,
                outer_y_m + 0.04,
                pane_center_z_m,
                0.07,
                0.10,
                2.35,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("conservatory", "exterior-member", "multi-plane"),
            )
        )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.extend(
            (
                _object(
                    f"house.conservatory.side.{side}.pane",
                    SceneObjectKind.PANE,
                    centre_x_m + direction * 1.48,
                    (attachment_y_m + outer_y_m) / 2.0,
                    pane_center_z_m,
                    0.035,
                    1.34,
                    2.3,
                    SurfaceMaterial.GLASS,
                    parent_id="house.main",
                    reachable=False,
                    tags=(
                        "conservatory",
                        "side-glazing",
                        "multi-plane",
                        "non-target",
                    ),
                ),
                _object(
                    f"house.conservatory.corner-post.{side}",
                    SceneObjectKind.WINDOW_FRAME,
                    centre_x_m + direction * 1.48,
                    outer_y_m,
                    pane_center_z_m,
                    0.10,
                    0.10,
                    2.35,
                    SurfaceMaterial.UPVC,
                    parent_id="house.main",
                    protected=True,
                    tags=("conservatory", "exterior-member", "multi-plane"),
                ),
            )
        )
    for index, offset_x_m in enumerate((-0.73, 0.73), start=1):
        objects.append(
            _object(
                f"house.conservatory.roof.pane.{index}",
                SceneObjectKind.PANE,
                centre_x_m + offset_x_m,
                (attachment_y_m + outer_y_m) / 2.0,
                2.62,
                1.38,
                1.36,
                0.035,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                roll_deg=-24.0,
                reachable=False,
                tags=(
                    "conservatory",
                    "roof-glazing",
                    "above-extension-glazing",
                    "multi-plane",
                    "non-target",
                ),
            )
        )


def _add_bow_bay(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add a three-facet bow bay with separate divided-light panes and members."""
    bay_x_m = centre_x_m - profile.width_m * 0.29
    bay_y_m = profile.front_y_m - 0.78
    bottom_z_m = profile.floor_z_m + 0.88
    objects.append(
        _object(
            "house.bow-bay.foundation",
            SceneObjectKind.BAY,
            bay_x_m,
            bay_y_m + 0.40,
            bottom_z_m / 2.0,
            2.55,
            1.40,
            bottom_z_m,
            SurfaceMaterial.BRICK,
            parent_id="house.main",
            tags=("bow-bay", "foundation"),
        )
    )
    facets = (
        ("west", -0.71, 0.29, -32.0),
        ("front", 0.0, 0.0, 0.0),
        ("east", 0.71, 0.29, 32.0),
    )
    for name, offset_x_m, offset_y_m, yaw_deg in facets:
        objects.append(
            _object(
                f"house.bow-bay.pane.{name}",
                SceneObjectKind.PANE,
                bay_x_m + offset_x_m,
                bay_y_m + offset_y_m,
                bottom_z_m + 0.78,
                0.72,
                0.035,
                1.38,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                yaw_deg=yaw_deg,
                reachable=False,
                tags=(
                    "bow-bay",
                    "true-divided-light",
                    "complex-glazing",
                    "non-target",
                ),
            )
        )
    for name, offset_x_m, offset_y_m in (
        ("west", -1.02, 0.37),
        ("centre", 0.0, -0.04),
        ("east", 1.02, 0.37),
    ):
        objects.append(
            _object(
                f"house.bow-bay.mullion.{name}",
                SceneObjectKind.WINDOW_FRAME,
                bay_x_m + offset_x_m,
                bay_y_m + offset_y_m,
                bottom_z_m + 0.78,
                0.08,
                0.10,
                1.46,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("bow-bay", "true-divided-light", "exterior-member"),
            )
        )


def _add_corner_oriel(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add an upper-storey rear-corner oriel away from the front box bay."""
    right_x_m = centre_x_m + profile.width_m / 2.0
    side_y_m = profile.front_y_m + profile.depth_m * 0.62
    centre_z_m = profile.floor_z_m + 3.05
    objects.extend(
        (
            _object(
                "house.corner-oriel.front.pane",
                SceneObjectKind.PANE,
                right_x_m + 0.38,
                side_y_m - 0.54,
                centre_z_m,
                0.90,
                0.035,
                1.10,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("corner-oriel", "front-glazing", "complex-glazing", "non-target"),
            ),
            _object(
                "house.corner-oriel.side.pane",
                SceneObjectKind.PANE,
                right_x_m + 0.84,
                side_y_m,
                centre_z_m,
                0.035,
                0.90,
                1.10,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("corner-oriel", "side-glazing", "complex-glazing", "non-target"),
            ),
            _object(
                "house.corner-oriel.corner.pane",
                SceneObjectKind.PANE,
                right_x_m + 0.62,
                side_y_m - 0.40,
                centre_z_m,
                0.66,
                0.035,
                1.10,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                yaw_deg=45.0,
                reachable=False,
                tags=(
                    "corner-oriel",
                    "angled-glazing",
                    "complex-glazing",
                    "non-target",
                ),
            ),
        )
    )


def _add_dormer_and_clerestory_glazing(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add roof and high-wall panes with distinct physical frames."""
    rise_m = profile.width_m * tan(radians(profile.roof_pitch_deg)) / 2.0
    dormer_z_m = _eaves_world_z_m(profile) + min(0.95, rise_m * 0.54)
    objects.extend(
        (
            _object(
                "house.dormer.pane",
                SceneObjectKind.PANE,
                centre_x_m - profile.width_m * 0.23,
                profile.front_y_m - 0.17,
                dormer_z_m,
                0.84,
                0.035,
                0.92,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("dormer", "complex-glazing", "non-target"),
            ),
            _object(
                "house.dormer.canopy",
                SceneObjectKind.ROOF,
                centre_x_m - profile.width_m * 0.23,
                profile.front_y_m - 0.33,
                dormer_z_m + 0.55,
                1.16,
                0.52,
                0.12,
                SurfaceMaterial.SLATE,
                parent_id="house.main",
                pitch_deg=-18.0,
                tags=("dormer", "weather-cover"),
            ),
        )
    )
    _add_picture_surround(
        objects,
        "house.dormer",
        centre_x_m - profile.width_m * 0.23,
        profile.front_y_m - 0.17,
        dormer_z_m,
        ((-0.42, -0.46), (0.42, -0.46), (0.42, 0.46), (-0.42, 0.46)),
    )
    # The east facade is centred on its exterior line and is 0.24 m thick;
    # place the pane wholly beyond it instead of embedding its glass volume.
    clerestory_x_m = centre_x_m + profile.width_m / 2.0 + 0.16
    clerestory_y_m = profile.front_y_m + profile.depth_m * 0.30
    clerestory_z_m = _eaves_world_z_m(profile) - 0.58
    objects.append(
        _object(
            "house.clerestory.pane",
            SceneObjectKind.PANE,
            clerestory_x_m,
            clerestory_y_m,
            clerestory_z_m,
            0.035,
            1.18,
            0.46,
            SurfaceMaterial.GLASS,
            parent_id="house.main",
            reachable=False,
            tags=("clerestory", "above-extension-glazing", "non-target"),
        )
    )
    for side, frame_y_m, frame_z_m, size_y_m, size_z_m in (
        ("front", clerestory_y_m - 0.63, clerestory_z_m, 0.08, 0.62),
        ("rear", clerestory_y_m + 0.63, clerestory_z_m, 0.08, 0.62),
        ("bottom", clerestory_y_m, clerestory_z_m - 0.27, 1.34, 0.08),
        ("top", clerestory_y_m, clerestory_z_m + 0.27, 1.34, 0.08),
    ):
        objects.append(
            _object(
                f"house.clerestory.frame.surround.{side}",
                SceneObjectKind.WINDOW_FRAME,
                clerestory_x_m + 0.035,
                frame_y_m,
                frame_z_m,
                0.10,
                size_y_m,
                size_z_m,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("clerestory", "picture-surround", "exterior-member"),
            )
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
