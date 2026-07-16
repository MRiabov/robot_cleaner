"""Residential shell selection and assembly orchestration."""

from dataclasses import replace
from math import radians, tan
from random import Random

from robot_cleaner.domain.procedural_environment import (
    InteractionRole,
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
)
from robot_cleaner.simulation.environment.architecture.residential.common import (
    HouseShellProfile,
    _eaves_world_z_m,
    _object,
)
from robot_cleaner.simulation.environment.architecture.residential.features import (
    _add_bow_bay,
    _add_box_bay,
    _add_corner_oriel,
    _add_dormer_and_clerestory_glazing,
    _add_entry_steps,
    _add_porch,
    _add_rear_conservatory,
)
from robot_cleaner.simulation.environment.architecture.residential.openings import (
    _add_opening_geometry,
    _add_x_aperture_wall,
    _add_y_aperture_wall,
    _east_openings,
    _rear_openings,
    build_front_openings,
)
from robot_cleaner.simulation.environment.architecture.residential.roofs import (
    _add_eaves_and_chimney,
    _add_gable_glazing,
    _add_roof,
    _add_supported_glazing_forms,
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
    ordered = []
    for assembly_id, members in sorted(assemblies.items()):
        bounds = tuple(member.geometry.world_bounds for member in members)
        ordered.append((assembly_id, bounds, _bounds_envelope(bounds)))
    active: list[tuple[str, tuple[object, ...], tuple[float, ...]]] = []
    overlaps: list[tuple[str, str]] = []
    for assembly_id, bounds, envelope in sorted(ordered, key=lambda item: item[2][0]):
        active = [item for item in active if item[2][3] > envelope[0]]
        for other_id, other_bounds, other_envelope in active:
            if not _numeric_bounds_intersect(other_envelope, envelope):
                continue
            if any(
                _bounds_intersect(first, second)
                for first in other_bounds
                for second in bounds
            ):
                overlaps.append(tuple(sorted((other_id, assembly_id))))
        active.append((assembly_id, bounds, envelope))
    if overlaps:
        first_id, second_id = min(overlaps)
        raise ValueError(f"HOUSE_WINDOW_ASSEMBLY_OVERLAP:{first_id}:{second_id}")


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


def _bounds_envelope(bounds: tuple[object, ...]) -> tuple[float, ...]:
    """Collapse immutable member bounds into one numeric broad-phase envelope."""
    return (
        min(item.minimum.x_m for item in bounds),
        min(item.minimum.y_m for item in bounds),
        min(item.minimum.z_m for item in bounds),
        max(item.maximum.x_m for item in bounds),
        max(item.maximum.y_m for item in bounds),
        max(item.maximum.z_m for item in bounds),
    )


def _numeric_bounds_intersect(
    first: tuple[float, ...], second: tuple[float, ...]
) -> bool:
    return (
        first[0] < second[3]
        and second[0] < first[3]
        and first[1] < second[4]
        and second[1] < first[4]
        and first[2] < second[5]
        and second[2] < first[5]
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
