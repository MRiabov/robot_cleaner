"""Residential shell selection and assembly order."""

from dataclasses import replace
from math import radians, tan
from random import Random

import numpy as np

from robot_cleaner.simulation.scene.features.glazing.projected_glazing import (
    _add_bow_bay,
    _add_canted_bay,
    _add_corner_oriel,
    _add_dormer_and_clerestory_glazing,
    _add_rear_conservatory,
    _contained_canted_bay_centre_x_m,
)
from robot_cleaner.simulation.scene.features.house_structure.models import (
    GablePrismGeometry,
)
from robot_cleaner.simulation.scene.features.house_structure.projected_entries import (
    _add_porch,
    _add_raised_entry_extension,
)
from robot_cleaner.simulation.scene.features.house_structure.roofs import (
    _add_eaves_and_chimney,
    _add_gable_glazing,
    _add_roof,
    _add_supported_glazing_forms,
)
from robot_cleaner.simulation.scene.features.interior_dressing.interior_background import (
    build_interior_background,
    validate_interior_background,
)
from robot_cleaner.simulation.scene.features.openings.openings import (
    _add_opening_geometry,
    _add_x_aperture_wall,
    _add_y_aperture_wall,
    _east_openings,
    _rear_openings,
    assign_opening_privacy_roles,
    build_front_openings,
)
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    HouseLevel,
    HouseShellProfile,
    RearExtensionFootprint,
    _eaves_world_frame_z_m,
    _ElevationPlane,
    _Opening,
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    world_frame_bounds_array,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)


def _standard_levels(storeys: int) -> tuple[HouseLevel, ...]:
    """Return the ordinary grounded level stack used by house profiles."""
    if storeys == 1:
        return (HouseLevel("ground", 0.1),)
    if storeys == 2:
        return (HouseLevel("ground", 0.1), HouseLevel("upper", 2.9))
    raise ValueError("HOUSE_STANDARD_STOREY_COUNT_UNSUPPORTED")


def build_house_shell(
    profile_id: str,
    seed: int,
    *,
    house_form: str | None = None,
    rear_extension_rear_y_m: float | None = None,
    rear_extension_footprint: RearExtensionFootprint | None = None,
) -> tuple[SceneObject, ...]:
    """Return the stable, metric property-owner house shell selected by a profile.

    Variations affect actual dimensions and component topology.  They do not
    merely change pane coverage tags or material colours.
    """
    profile = _shell_profile(profile_id, seed, house_form=house_form)
    profile = replace(
        profile,
        rear_extension_rear_y_m=rear_extension_rear_y_m,
        rear_extension_footprint=rear_extension_footprint,
        elevation_material=_sample_elevation_material(
            profile_id, seed, "property_owner"
        ),
        adjoining_elevation_material=_sample_elevation_material(
            profile_id, seed, "adjoining-west"
        ),
    )
    return _build(profile, seed)


def _sample_elevation_material(
    profile_id: str, seed: int, house_key: str
) -> MountingSurfaceMaterial:
    """Sample one reproducible Irish residential finish per generated house."""
    random = Random(f"elevation-finish:{profile_id}:{seed}:{house_key}")
    return random.choices(
        (
            MountingSurfaceMaterial.BRICK,
            MountingSurfaceMaterial.ROUGHCAST,
            MountingSurfaceMaterial.RENDER,
            MountingSurfaceMaterial.PAINTED_MASONRY,
            MountingSurfaceMaterial.WEATHERED_PAINTED_MASONRY,
        ),
        weights=(25, 30, 25, 15, 5),
        k=1,
    )[0]


def house_rear_structural_wall_y_m(
    profile_id: str, seed: int, *, house_form: str | None = None
) -> float:
    """Return the compiled shell's rear structural edge for attachments."""
    profile = _shell_profile(profile_id, seed, house_form=house_form)
    return profile.front_y_m + profile.depth_m


def house_front_structural_edge_y_m(
    profile_id: str, seed: int, *, house_form: str | None = None
) -> float:
    """Return the shell's front foundation edge before job-site placement.

    The terrain compiler uses this stable structural anchor to place a graded
    house on the declared terrain grid *before* it emits any property-owner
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
    wall = _scene_object(
        semantic_id,
        SceneObjectType.NEIGHBOUR_HOUSE,
        centre_x_m,
        centre_y_m,
        eaves_z_m / 2.0,
        width_m,
        depth_m,
        eaves_z_m,
        MountingSurfaceMaterial.RENDER,
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        owner="neighbour",
        tags=("neighbourhood", "visual-context", "roofed-shell"),
    )
    roof_rise_m = width_m * 0.55 / 2.0
    roofs = tuple(
        _scene_object(
            f"{semantic_id}.roof.{side}",
            SceneObjectType.ROOF,
            centre_x_m + direction * width_m / 4.0,
            centre_y_m,
            eaves_z_m + roof_rise_m / 2.0,
            width_m / 2.0 + 0.35,
            depth_m + 0.45,
            0.14,
            MountingSurfaceMaterial.SLATE,
            parent_id=semantic_id,
            interaction_role=InteractionRole.KINEMATIC_VISUAL,
            owner="neighbour",
            pitch_deg=direction * roof_pitch_deg,
            tags=("neighbourhood", "pitched-roof", side),
        )
        for side, direction in (("west", -1.0), ("east", 1.0))
    )
    gables = tuple(
        SceneObject(
            semantic_id=f"{semantic_id}.gable.{end}",
            scene_object_type=SceneObjectType.GABLE,
            interaction_role=InteractionRole.KINEMATIC_VISUAL,
            geometry=GablePrismGeometry(
                center_x_m=centre_x_m,
                center_y_m=y_m,
                center_z_m=eaves_z_m + roof_rise_m / 2.0,
                size_x_m=width_m,
                size_y_m=0.20,
                size_z_m=roof_rise_m,
                pitch_deg=roof_pitch_deg,
            ),
            material=MountingSurfaceMaterial.RENDER,
            owner="neighbour",
            parent_id=semantic_id,
            tags=("neighbourhood", "closed-gable", end),
        )
        for end, y_m in (
            ("front", centre_y_m - depth_m / 2.0 + 0.10),
            ("rear", centre_y_m + depth_m / 2.0 - 0.10),
        )
    )
    return (wall, *roofs, *gables)


def house_shell_width_m(
    profile_id: str, seed: int, *, house_form: str | None = None
) -> float:
    """Return the sampled shell width without building the shell.

    The lot has to be wide enough for this width before the house is placed;
    otherwise a wide bungalow can overhang its own lot edge.
    """
    return _shell_profile(profile_id, seed, house_form=house_form).width_m


def shares_west_party_wall(
    profile_id: str, seed: int, *, house_form: str | None = None
) -> bool:
    """Return whether the shell shares its west wall instead of standing free.

    The lot has to know this before the shell is built: on a party-wall side the
    shared wall is the property line, not a sampled verge.
    """
    return (
        _shell_profile(profile_id, seed, house_form=house_form).settlement_attachment
        != "detached"
    )


def _shell_profile(
    profile_id: str, seed: int, *, house_form: str | None = None
) -> HouseShellProfile:
    """Choose a constrained profile family with small repeatable variation."""
    random = Random(f"architecture:{profile_id}:{seed}")
    width_offset = random.choice((-0.2, 0.0, 0.2))
    if house_form is not None:
        return _reference_shell_profile(house_form, width_offset)
    if profile_id.startswith("dublin-"):
        raised_basement = "raised-basement" in profile_id
        return HouseShellProfile(
            width_m=9.8 + width_offset,
            depth_m=5.4,
            eaves_z_m=8.55 if raised_basement else 5.85,
            roof_pitch_deg=34.0,
            front_y_m=7.8,
            levels=(
                (
                    HouseLevel("lower-ground", 0.1),
                    HouseLevel("principal", 2.8),
                    HouseLevel("upper", 5.6),
                )
                if raised_basement
                else _standard_levels(2)
            ),
            entrance_level="principal" if raised_basement else "ground",
            has_bay=("bay" in profile_id or "mixed-lawn" in profile_id),
            bay_count=1 if ("bay" in profile_id or "mixed-lawn" in profile_id) else 0,
            bay_window_style="full" if "mixed-lawn" in profile_id else "punched",
            has_porch="zero-setback" in profile_id,
            entry_extension_form="enclosed-stair" if raised_basement else None,
            side_door_level=None if raised_basement else "entrance",
            rear_door_level="lower-ground" if raised_basement else "entrance",
            has_complex_glazing=profile_id
            in {"dublin-raised-basement-terrace", "dublin-reference-13"},
            # Projected panes need reserved structural apertures.  Do not emit
            # the old visual-layer-only form into a real house elevation.
            has_projected_glazing=False,
            front_window_count=4 if profile_id == "dublin-operable-windows" else 0,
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
            eaves_z_m=3.45 if bungalow else 5.55,
            roof_pitch_deg=31.0,
            front_y_m=7.7,
            levels=_standard_levels(1 if bungalow else 2),
            entrance_level="ground",
            has_bay="car-occluded" in profile_id,
            bay_count=1 if "car-occluded" in profile_id else 0,
            bay_storeys=2 if "car-occluded" in profile_id else 1,
            has_porch="wide-gated" in profile_id,
            has_rear_conservatory="multi-glazed" in profile_id,
            front_elevation_pattern=random.randrange(3),
            front_elevation_mirrored=random.choice((False, True)),
        )
    return HouseShellProfile(
        width_m=10.0 + width_offset,
        depth_m=5.4,
        eaves_z_m=5.6,
        roof_pitch_deg=33.0,
        front_y_m=7.8,
        levels=_standard_levels(2),
        entrance_level="ground",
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
            eaves_z_m=8.9,
            roof_pitch_deg=33.0,
            front_y_m=7.8,
            levels=(
                HouseLevel("lower-ground", 0.1),
                HouseLevel("principal", 2.8),
                HouseLevel("upper", 5.6),
            ),
            entrance_level="principal",
            entry_extension_form="enclosed-stair",
            side_door_level=None,
            rear_door_level="lower-ground",
            settlement_attachment="terrace",
        )
    if house_form in {"glazed-bungalow", "partitioned-bungalow", "topiary-bungalow"}:
        return HouseShellProfile(
            width_m=(11.6 if house_form == "glazed-bungalow" else 10.8) + width_offset,
            depth_m=6.0,
            eaves_z_m=3.45,
            roof_pitch_deg=29.0,
            front_y_m=7.65,
            levels=_standard_levels(1),
            entrance_level="ground",
            has_porch=house_form == "glazed-bungalow",
        )
    if house_form in {"villa", "urban-bay-terrace", "glazed-bay-detached"}:
        return HouseShellProfile(
            width_m=(12.0 if house_form == "villa" else 10.8) + width_offset,
            depth_m=6.5,
            eaves_z_m=5.95,
            roof_pitch_deg=32.0,
            roof_form="hip" if house_form != "urban-bay-terrace" else "gable",
            front_y_m=7.5,
            levels=_standard_levels(2),
            entrance_level="ground",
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
            eaves_z_m=5.65,
            roof_pitch_deg=31.0,
            roof_form="flat" if house_form == "detached-extension" else "gable",
            front_y_m=7.7,
            levels=_standard_levels(2),
            entrance_level="ground",
            has_porch=house_form == "detached-extension",
        )
    if house_form in {"paired-terrace", "semi-detached", "large-semi", "compact-semi"}:
        return HouseShellProfile(
            width_m=(11.8 if house_form == "large-semi" else 10.1) + width_offset,
            depth_m=5.8,
            eaves_z_m=5.6,
            roof_pitch_deg=32.0,
            front_y_m=7.75,
            levels=_standard_levels(2),
            entrance_level="ground",
            has_porch=house_form in {"large-semi", "compact-semi"},
            settlement_attachment=(
                "terrace" if house_form == "paired-terrace" else "semi-detached"
            ),
        )
    return HouseShellProfile(
        width_m=(9.4 if house_form == "terrace" else 10.0) + width_offset,
        depth_m=5.4,
        eaves_z_m=5.55,
        roof_pitch_deg=33.0,
        front_y_m=7.8,
        levels=_standard_levels(2),
        entrance_level="ground",
        has_porch=house_form in {"linked-porch", "linked-projection"},
        has_bay=house_form in {"linked-projection", "end-terrace"},
        bay_count=1 if house_form in {"linked-projection", "end-terrace"} else 0,
        bay_storeys=2 if house_form == "end-terrace" else 1,
        has_complex_glazing=house_form in {"urban-bay-terrace", "glazed-bay-detached"},
        has_projected_glazing=house_form
        in {"urban-bay-terrace", "glazed-bay-detached"},
        settlement_attachment=(
            "terrace"
            if house_form in {"terrace", "urban-bay-terrace", "end-terrace"}
            else "detached"
        ),
    )


def _build(profile: HouseShellProfile, seed: int) -> tuple[SceneObject, ...]:
    """Compose walls with real front apertures, glazing, frames, sills and roof."""
    objects: list[SceneObject] = []
    add = objects.append
    centre_x_m = 6.0
    left_x_m = centre_x_m - profile.width_m / 2.0
    right_x_m = centre_x_m + profile.width_m / 2.0
    rear_y_m = profile.front_y_m + profile.depth_m
    wall_thickness_m = 0.30
    wall_height_m = profile.wall_height_m
    wall_centre_z_m = profile.base_floor_z_m + wall_height_m / 2.0

    # The root is a real structural floor.  Each exterior wall is emitted as
    # aperture-aware elevation members so an entrance never sits in front of a
    # hidden solid wall.
    add(
        _scene_object(
            "house.main",
            SceneObjectType.HOUSE,
            centre_x_m,
            profile.front_y_m + profile.depth_m / 2.0,
            profile.base_floor_z_m - 0.1,
            profile.width_m,
            profile.depth_m,
            0.2,
            MountingSurfaceMaterial.CONCRETE,
            tags=("property-owner-building", "structural-floor-root"),
        )
    )
    add(
        _scene_object(
            "house.foundation.plinth",
            SceneObjectType.HOUSE,
            centre_x_m,
            profile.front_y_m + profile.depth_m / 2.0,
            profile.base_floor_z_m / 2.0,
            profile.width_m,
            profile.depth_m,
            profile.base_floor_z_m,
            MountingSurfaceMaterial.CONCRETE,
            parent_id="house.main",
            tags=(
                "foundation",
                "terrain-supported",
                "ground-floor-plinth",
            ),
        )
    )
    planes = {
        "front": _ElevationPlane(
            "front",
            centre_x_m,
            profile.front_y_m,
            profile.base_floor_z_m,
            1.0,
            0.0,
            0.0,
            -1.0,
            profile.width_m,
        ),
        "rear": _ElevationPlane(
            "rear",
            centre_x_m,
            rear_y_m,
            profile.base_floor_z_m,
            1.0,
            0.0,
            0.0,
            1.0,
            profile.width_m,
        ),
        "east": _ElevationPlane(
            "east",
            right_x_m,
            profile.front_y_m + profile.depth_m / 2.0,
            profile.base_floor_z_m,
            0.0,
            1.0,
            1.0,
            0.0,
            profile.depth_m,
        ),
    }
    openings = build_front_openings(profile)
    bay_backing_opening_stems: set[str] = set()
    if profile.has_bay and profile.bay_count < 2:
        lower_front_windows = tuple(
            opening
            for opening in openings
            if opening.elevation == "front"
            and not opening.is_door
            and opening.bottom_v_m < 2.5
        )
        if not lower_front_windows:
            raise ValueError("CANTED_BAY_REQUIRES_FRONT_WINDOW_APERTURE")
        backing_opening = max(
            lower_front_windows, key=lambda opening: opening.centre_u_m
        )
        bay_backing_opening_stems.add(backing_opening.semantic_stem)
        if profile.bay_storeys == 2:
            bay_backing_opening_stems.update(
                opening.semantic_stem
                for opening in openings
                if opening.elevation == "front"
                and not opening.is_door
                and abs(opening.centre_u_m - backing_opening.centre_u_m) <= 1.0e-9
            )
        contained_x_m = _contained_canted_bay_centre_x_m(
            backing_width_m=backing_opening.width_m,
            front_elevation_left_x_m=left_x_m,
            front_elevation_right_x_m=right_x_m,
        )
        contained_u_m = contained_x_m - centre_x_m
        openings = tuple(
            replace(opening, centre_u_m=contained_u_m)
            if opening.elevation == "front"
            and not opening.is_door
            and abs(opening.centre_u_m - backing_opening.centre_u_m) <= 1.0e-9
            else opening
            for opening in openings
        )
    rear_openings = _rear_openings(profile, centre_x_m)
    east_openings = _east_openings(profile)
    opening_inventory = assign_opening_privacy_roles(
        (
            *openings,
            *rear_openings,
            *east_openings,
        ),
        seed,
    )
    openings = tuple(item for item in opening_inventory if item.elevation == "front")
    rear_openings = tuple(
        item for item in opening_inventory if item.elevation == "rear"
    )
    east_openings = tuple(
        item for item in opening_inventory if item.elevation == "east"
    )
    _add_x_aperture_wall(
        objects,
        profile,
        planes["front"],
        openings,
        wall_thickness_m,
        material=profile.elevation_material,
    )
    _add_x_aperture_wall(
        objects,
        profile,
        planes["rear"],
        rear_openings,
        wall_thickness_m,
        material=profile.elevation_material,
    )
    _add_y_aperture_wall(
        objects,
        profile,
        planes["east"],
        east_openings,
        wall_thickness_m,
        material=profile.elevation_material,
    )
    if profile.settlement_attachment == "detached":
        add(
            _scene_object(
                "house.wall.west",
                SceneObjectType.ELEVATION_WALL,
                left_x_m,
                profile.front_y_m + profile.depth_m / 2.0,
                wall_centre_z_m,
                wall_thickness_m,
                profile.depth_m,
                wall_height_m,
                profile.elevation_material,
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
        if opening.semantic_stem in bay_backing_opening_stems:
            # Retain the wall aperture as the bay-to-house connection, but the
            # bay replaces the ordinary front-elevation window assembly at this slot.
            continue
        _add_opening_geometry(
            objects,
            planes[opening.elevation],
            opening,
            wall_thickness_m,
            window_subdivision_style=profile.window_subdivision_style,
        )

    _add_roof(objects, profile, centre_x_m)
    if profile.has_complex_glazing and profile.roof_form == "gable":
        _add_gable_glazing(objects, profile, centre_x_m)
    if profile.has_projected_glazing and not profile.has_rear_conservatory:
        _add_supported_glazing_forms(objects, profile, centre_x_m)
    _add_eaves_and_chimney(objects, profile, centre_x_m, left_x_m)
    if profile.entry_extension_form == "enclosed-stair":
        _add_raised_entry_extension(objects, profile, centre_x_m)
    if profile.has_porch:
        door = next(item for item in objects if item.semantic_id == "house.door.front")
        _add_porch(objects, profile, door.geometry.center_x_m)
    if profile.has_bay:
        if profile.bay_count < 2:
            lower_front_windows = tuple(
                opening
                for opening in openings
                if opening.elevation == "front"
                and not opening.is_door
                and opening.bottom_v_m < 2.5
            )
            backing_opening = max(
                lower_front_windows, key=lambda opening: opening.centre_u_m
            )
            _add_canted_bay(
                objects,
                profile,
                backing_width_m=backing_opening.width_m,
                front_elevation_left_x_m=left_x_m,
                front_elevation_right_x_m=right_x_m,
            )
        else:
            _add_bow_bay(objects, profile, centre_x_m)
            _add_corner_oriel(objects, profile, centre_x_m)
    if profile.has_projected_glazing and not profile.has_rear_conservatory:
        _add_dormer_and_clerestory_glazing(objects, profile, centre_x_m)
    if profile.has_rear_conservatory:
        _add_rear_conservatory(objects, profile, centre_x_m)
    objects.extend(
        build_interior_background(
            profile,
            planes,
            (*openings, *rear_openings, *east_openings),
            seed=seed,
        )
    )
    validate_interior_background(objects)
    _validate_window_assembly_clearance(objects)
    _validate_window_projection_clearance(objects)
    return tuple(objects)


def _validate_window_assembly_clearance(objects: list[SceneObject]) -> None:
    """Reject any generated exterior-window assemblies that occupy one volume.

    A window is its complete exterior envelope, not merely its glass.  This
    catches panes layered over a neighbour's frame, sill, lintel, or reveal
    before the scene reaches OpenUSD or a backend.
    """
    assemblies: dict[str, list[SceneObject]] = {}
    for item in objects:
        assembly_id = _window_assembly_id(item)
        if assembly_id is not None:
            assemblies.setdefault(assembly_id, []).append(item)
    assembly_ids = tuple(sorted(assemblies))
    members = tuple(member for key in assembly_ids for member in assemblies[key])
    if len(members) < 2:
        return
    owners = np.fromiter(
        (
            owner_index
            for owner_index, key in enumerate(assembly_ids)
            for _ in assemblies[key]
        ),
        dtype=np.intp,
        count=len(members),
    )
    overlaps = _aabb_overlap_matrix(_scene_object_aabbs(members))
    overlaps &= owners[:, None] != owners[None, :]
    overlaps &= np.triu(np.ones(overlaps.shape, dtype=bool), k=1)
    violations = np.argwhere(overlaps)
    if violations.size:
        violating_assemblies = {
            tuple(sorted((assembly_ids[owners[first]], assembly_ids[owners[second]])))
            for first, second in violations
        }
        first_id, second_id = min(violating_assemblies)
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
    """Keep porch projections out of the front-elevation span occupied by windows."""
    windows = [item for item in objects if _window_assembly_id(item) is not None]
    projections = [item for item in objects if "porch-canopy" in item.tags]
    if not windows or not projections:
        return
    projection_bounds = _scene_object_aabbs(projections)
    window_bounds = _scene_object_aabbs(windows)
    overlaps = np.all(
        projection_bounds[:, None, 0, :] < window_bounds[None, :, 1, :],
        axis=2,
    ) & np.all(
        window_bounds[None, :, 0, :] < projection_bounds[:, None, 1, :],
        axis=2,
    )
    violations = np.argwhere(overlaps)
    if violations.size:
        projection_index, window_index = violations[0]
        raise ValueError(
            "HOUSE_WINDOW_PROJECTION_OVERLAP:"
            f"{projections[projection_index].semantic_id}:"
            f"{windows[window_index].semantic_id}"
        )


def _scene_object_aabbs(
    objects: tuple[SceneObject, ...] | list[SceneObject],
) -> np.ndarray:
    """Cross the data model edge once into a contiguous ``[N, 2, 3]`` matrix."""
    bounds = np.empty((len(objects), 2, 3), dtype=float)
    for index, item in enumerate(objects):
        value = world_frame_bounds_array(item.geometry.shared_geometry)
        if value is None:
            raise RuntimeError("window geometry must define finite bounds")
        bounds[index] = value
    return bounds


def _aabb_overlap_matrix(bounds: np.ndarray) -> np.ndarray:
    """Compare every strict 3D AABB pair in native NumPy loops."""
    return np.all(bounds[:, None, 0, :] < bounds[None, :, 1, :], axis=2) & np.all(
        bounds[None, :, 0, :] < bounds[:, None, 1, :], axis=2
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
    adjoining_base_z_m = profile.base_floor_z_m
    adjoining_wall_height_m = profile.wall_height_m
    adjoining_wall_centre_z_m = adjoining_base_z_m + adjoining_wall_height_m / 2.0

    objects.extend(
        (
            _scene_object(
                "house.party-wall.west",
                SceneObjectType.ELEVATION_WALL,
                subject_left_x_m,
                centre_y_m,
                adjoining_wall_centre_z_m,
                wall_thickness_m,
                profile.depth_m,
                adjoining_wall_height_m,
                MountingSurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=("structural-wall", "west", "shared-party-wall"),
            ),
            _scene_object(
                "house.adjoining.west.outer-wall",
                SceneObjectType.NEIGHBOUR_HOUSE,
                subject_left_x_m - adjoining_width_m,
                centre_y_m,
                adjoining_wall_centre_z_m,
                wall_thickness_m,
                profile.depth_m,
                adjoining_wall_height_m,
                profile.adjoining_elevation_material,
                parent_id="house.main",
                owner="neighbour",
                tags=("settlement-attachment", "outer-wall", "adjoining-house"),
            ),
        )
    )
    front_plane = _ElevationPlane(
        elevation="adjoining-west-front",
        origin_x_m=adjoining_centre_x_m,
        origin_y_m=profile.front_y_m,
        floor_z_m=profile.base_floor_z_m,
        tangent_x=1.0,
        tangent_y=0.0,
        outward_x=0.0,
        outward_y=-1.0,
        span_m=adjoining_width_m,
    )
    rear_plane = _ElevationPlane(
        elevation="adjoining-west-rear",
        origin_x_m=adjoining_centre_x_m,
        origin_y_m=profile.front_y_m + profile.depth_m,
        floor_z_m=profile.base_floor_z_m,
        tangent_x=1.0,
        tangent_y=0.0,
        outward_x=0.0,
        outward_y=1.0,
        span_m=adjoining_width_m,
    )
    front_openings = _adjoining_front_openings(profile, front_plane.elevation)
    rear_openings = _adjoining_rear_openings(profile, rear_plane.elevation)
    for plane, openings in (
        (front_plane, front_openings),
        (rear_plane, rear_openings),
    ):
        _add_x_aperture_wall(
            objects,
            profile,
            plane,
            openings,
            wall_thickness_m,
            semantic_prefix="house.adjoining.west.elevation",
            parent_id="house.main",
            owner="neighbour",
            material=profile.adjoining_elevation_material,
        )
        for opening in openings:
            _add_opening_geometry(
                objects,
                plane,
                opening,
                wall_thickness_m,
                parent_id="house.main",
                owner="neighbour",
                window_subdivision_style=profile.window_subdivision_style,
            )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        # The east eave is the shared party wall: a roof overhang there would
        # pass through the subject house's roof.  Only the outer west eave
        # overhangs.
        pane_width_m = adjoining_width_m / 2.0 + (0.22 if side == "west" else 0.0)
        objects.append(
            _scene_object(
                f"house.adjoining.west.roof.{side}",
                SceneObjectType.ROOF,
                adjoining_centre_x_m + direction * pane_width_m / 2.0,
                centre_y_m,
                _eaves_world_frame_z_m(profile) + rise_m / 2.0,
                pane_width_m,
                profile.depth_m + 0.34,
                roof_thickness_m,
                MountingSurfaceMaterial.SLATE,
                parent_id="house.main",
                owner="neighbour",
                pitch_deg=direction * profile.roof_pitch_deg,
                tags=("settlement-attachment", "pitched-roof", side),
            )
        )
    for end, y_m in (
        ("front", profile.front_y_m + wall_thickness_m / 2.0),
        (
            "rear",
            profile.front_y_m + profile.depth_m - wall_thickness_m / 2.0,
        ),
    ):
        objects.append(
            SceneObject(
                semantic_id=f"house.adjoining.west.gable.{end}",
                scene_object_type=SceneObjectType.GABLE,
                interaction_role=InteractionRole.STATIC_COLLIDABLE,
                geometry=GablePrismGeometry(
                    center_x_m=adjoining_centre_x_m,
                    center_y_m=y_m,
                    center_z_m=_eaves_world_frame_z_m(profile) + rise_m / 2.0,
                    size_x_m=adjoining_width_m,
                    size_y_m=wall_thickness_m,
                    size_z_m=rise_m,
                    pitch_deg=profile.roof_pitch_deg,
                ),
                material=profile.adjoining_elevation_material,
                owner="neighbour",
                parent_id="house.main",
                protected=True,
                tags=("settlement-attachment", "closed-gable", end),
            )
        )


def _adjoining_front_openings(
    profile: HouseShellProfile, elevation: str
) -> tuple[_Opening, ...]:
    """Return windows for every grounded neighbour level.

    An adjoining raised entrance is omitted unless its own access extension is
    modelled.  This contextual neighbour therefore cannot acquire an
    unsupported door merely by sharing the subject house's level stack.
    """
    openings = [
        _Opening(
            f"house.adjoining.west.window.front.{level.name}.{side}",
            direction * 1.35,
            1.15,
            profile.level_bottom_v_m(
                level.name, _level_window_sill_m(profile, level.name)
            ),
            1.35,
            elevation=elevation,
        )
        for level in profile.levels
        for side, direction in (("left", -1.0), ("right", 1.0))
    ]
    if not profile.has_raised_entrance:
        openings.append(
            _Opening(
                "house.adjoining.west.door.front",
                0.0,
                1.0,
                profile.level_bottom_v_m(profile.entrance_level),
                2.1,
                is_door=True,
                elevation=elevation,
            )
        )
    return tuple(openings)


def _adjoining_rear_openings(
    profile: HouseShellProfile, elevation: str
) -> tuple[_Opening, ...]:
    """Return aligned windows for every visible neighbour level."""
    return tuple(
        _Opening(
            f"house.adjoining.west.window.rear.{level.name}.{side}",
            direction * 1.35,
            1.35,
            profile.level_bottom_v_m(
                level.name, _level_window_sill_m(profile, level.name)
            ),
            1.35,
            elevation=elevation,
        )
        for level in profile.levels
        for side, direction in (("left", -1.0), ("right", 1.0))
    )


def _level_window_sill_m(profile: HouseShellProfile, level_name: str) -> float:
    """Choose the aperture sill within one physical level."""
    if level_name == profile.levels[0].name and profile.has_raised_entrance:
        return 0.35
    if level_name == profile.entrance_level:
        return 0.65 if profile.has_raised_entrance else 0.9
    return 0.25
