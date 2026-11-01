"""Bounded visual room slices behind transparent residential glazing."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from random import Random

import numpy as np

from robot_cleaner.simulation.scene.features.openings.openings import (
    _elevation_member,
)
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    HouseShellProfile,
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

INTERIOR_BACKGROUND_REVISION = "m8-interior-background-v1"
INTERIOR_BACKGROUND_TAG = "interior-background"
_CURTAIN_STATES = ("open", "partly-drawn", "closed", "tied", "bare")
_ROOM_SHELL_INSET_M = 0.38
_INTERIOR_KINDS = frozenset(
    {
        SceneObjectType.INTERIOR_BACKDROP,
        SceneObjectType.CURTAIN,
        SceneObjectType.LAMP,
        SceneObjectType.INTERIOR_DECOR,
    }
)


def build_interior_background(
    profile: HouseShellProfile,
    planes: Mapping[str, _ElevationPlane],
    openings: Iterable[_Opening],
    *,
    seed: int,
) -> tuple[SceneObject, ...]:
    """Build repeatable full-depth visible rooms behind house apertures."""
    opening_tuple = tuple(opening for opening in openings if not opening.is_door)
    if not opening_tuple:
        raise ValueError("M8_INTERIOR_BACKGROUND_OPENINGS_MISSING")
    members: list[SceneObject] = []
    _add_room_closures(members, profile)
    for index, opening in enumerate(opening_tuple):
        _add_curtain(members, planes[opening.elevation], opening, seed, index)
    for storey, _level in enumerate(profile.levels):
        for elevation in ("front", "rear"):
            storey_openings = tuple(
                opening
                for opening in opening_tuple
                if opening.elevation == elevation
                and _storey_for_opening(opening, profile) == storey
            )
            if storey_openings:
                _add_lamp_and_decor(
                    members,
                    profile,
                    planes[elevation],
                    storey_openings,
                    elevation,
                    storey,
                    seed,
                )
    return tuple(members)


def validate_interior_background(
    objects: Iterable[SceneObject], *, require: bool = True
) -> None:
    """Refuse when visual room context escapes or touches exterior geometry."""
    scene_object_tuple = tuple(objects)
    background = tuple(
        item for item in scene_object_tuple if INTERIOR_BACKGROUND_TAG in item.tags
    )
    if not background:
        if require:
            raise ValueError("M8_INTERIOR_BACKGROUND_MISSING")
        return
    house = next(
        (item for item in scene_object_tuple if item.semantic_id == "house.main"), None
    )
    if house is None:
        if require:
            raise ValueError("M8_INTERIOR_BACKGROUND_HOUSE_MISSING")
        return
    if any(
        item.scene_object_type not in _INTERIOR_KINDS
        or item.interaction_role is not InteractionRole.KINEMATIC_VISUAL
        for item in background
    ):
        raise ValueError("M8_INTERIOR_BACKGROUND_ROLE_INVALID")
    if any(item.parent_id != "house.main" for item in background):
        raise ValueError("M8_INTERIOR_BACKGROUND_PARENT_INVALID")
    house_bounds = _bounds_matrix((house,))[0]
    background_bounds = _bounds_matrix(background)
    tolerance_m = 0.02
    if np.any(
        (background_bounds[:, 0, :2] < house_bounds[0, :2] + tolerance_m)
        | (background_bounds[:, 1, :2] > house_bounds[1, :2] - tolerance_m)
    ):
        raise ValueError("M8_INTERIOR_BACKGROUND_OUTSIDE_SHELL")
    required_kinds = {
        SceneObjectType.INTERIOR_BACKDROP,
        SceneObjectType.CURTAIN,
        SceneObjectType.LAMP,
        SceneObjectType.INTERIOR_DECOR,
    }
    if required_kinds - {item.scene_object_type for item in background}:
        raise ValueError("M8_INTERIOR_BACKGROUND_FAMILY_MISSING")
    closures = {
        tag
        for item in background
        if item.scene_object_type is SceneObjectType.INTERIOR_BACKDROP
        for tag in item.tags
        if tag.startswith("elevation:")
    }
    if closures != {"elevation:front", "elevation:rear", "elevation:east"}:
        raise ValueError("M8_INTERIOR_BACKGROUND_SIGHTLINE_UNCLOSED")
    curtains = tuple(
        item for item in background if item.scene_object_type is SceneObjectType.CURTAIN
    )
    if not curtains or any(
        not any(tag.startswith("curtain-position:") for tag in item.tags)
        for item in curtains
    ):
        raise ValueError("M8_INTERIOR_BACKGROUND_CURTAIN_POSITION_INVALID")
    exterior = tuple(
        item
        for item in scene_object_tuple
        if item.scene_object_type
        in {
            SceneObjectType.ELEVATION_WALL,
            SceneObjectType.PANE,
            SceneObjectType.WINDOW_FRAME,
            SceneObjectType.WINDOW_SILL,
        }
    )
    exterior_bounds = _bounds_matrix(exterior)
    overlaps = np.all(
        (background_bounds[:, None, 0, :] < exterior_bounds[None, :, 1, :])
        & (exterior_bounds[None, :, 0, :] < background_bounds[:, None, 1, :]),
        axis=2,
    )
    if np.any(overlaps):
        raise ValueError("M8_INTERIOR_BACKGROUND_EXTERIOR_INTERSECTION")


def interior_background_summary(objects: Iterable[SceneObject]) -> dict[str, object]:
    """Return manifest-ready repeatable inventory and cost tables."""
    background = tuple(item for item in objects if INTERIOR_BACKGROUND_TAG in item.tags)
    states = sorted(
        {
            tag.removeprefix("curtain-position:")
            for item in background
            for tag in item.tags
            if tag.startswith("curtain-position:")
        }
    )
    return {
        "revision": INTERIOR_BACKGROUND_REVISION,
        "entity_count": len(background),
        "semantic_ids": tuple(sorted(item.semantic_id for item in background)),
        "curtain_states": tuple(states),
        "interaction_role": InteractionRole.KINEMATIC_VISUAL.value,
        "changes_exterior_job_specification": False,
    }


def _add_room_closures(members: list[SceneObject], profile: HouseShellProfile) -> None:
    centre_x_m = 6.0
    centre_y_m = profile.front_y_m + profile.depth_m / 2.0
    # The current shell uses 300 mm aperture-wall members. Keep every visual
    # closure beyond their inner face, including the floor/ceiling half-depth.
    inset_m = _ROOM_SHELL_INSET_M
    wall_thickness_m = 0.06
    interior_width_m = profile.width_m - 2.0 * inset_m
    interior_depth_m = profile.depth_m - 2.0 * inset_m
    if interior_width_m <= 0.0 or interior_depth_m <= 0.0:
        raise ValueError("M8_INTERIOR_BACKGROUND_SHELL_TOO_SMALL")
    for storey, level in enumerate(profile.levels):
        floor_z_m = level.floor_z_m
        ceiling_z_m = (
            profile.levels[storey + 1].floor_z_m
            if storey + 1 < len(profile.levels)
            else profile.eaves_z_m - 0.10
        )
        room_height_m = ceiling_z_m - floor_z_m
        if room_height_m <= 0.6:
            raise ValueError("M8_INTERIOR_BACKGROUND_STOREY_HEIGHT_INVALID")
        common_tags = (
            INTERIOR_BACKGROUND_TAG,
            "visual-only-full-room",
            f"storey:{storey}",
        )
        members.extend(
            (
                _interior_scene_object(
                    f"house.interior.storey.{storey}.partition.middle",
                    SceneObjectType.INTERIOR_BACKDROP,
                    centre_x_m,
                    centre_y_m,
                    floor_z_m + room_height_m / 2.0,
                    interior_width_m,
                    wall_thickness_m,
                    room_height_m,
                    MountingSurfaceMaterial.INTERIOR_PAINT,
                    (
                        *common_tags,
                        "sightline-closure",
                        "elevation:front",
                        "elevation:rear",
                        "room-partition",
                    ),
                ),
                _interior_scene_object(
                    f"house.interior.storey.{storey}.lining.west",
                    SceneObjectType.INTERIOR_BACKDROP,
                    centre_x_m - profile.width_m / 2.0 + inset_m,
                    centre_y_m,
                    floor_z_m + room_height_m / 2.0,
                    wall_thickness_m,
                    interior_depth_m,
                    room_height_m,
                    MountingSurfaceMaterial.INTERIOR_PAINT,
                    (
                        *common_tags,
                        "sightline-closure",
                        "elevation:east",
                        "interior-wall-lining",
                    ),
                ),
                _interior_scene_object(
                    f"house.interior.storey.{storey}.floor",
                    SceneObjectType.INTERIOR_BACKDROP,
                    centre_x_m,
                    centre_y_m,
                    floor_z_m + 0.02,
                    interior_width_m,
                    interior_depth_m,
                    0.04,
                    MountingSurfaceMaterial.TIMBER,
                    (*common_tags, "room-floor"),
                ),
                _interior_scene_object(
                    f"house.interior.storey.{storey}.ceiling",
                    SceneObjectType.INTERIOR_BACKDROP,
                    centre_x_m,
                    centre_y_m,
                    ceiling_z_m - 0.04,
                    interior_width_m,
                    interior_depth_m,
                    0.08,
                    MountingSurfaceMaterial.INTERIOR_PAINT,
                    (*common_tags, "storey-separation", "ceiling"),
                ),
            )
        )


def _add_curtain(
    members: list[SceneObject],
    plane: _ElevationPlane,
    opening: _Opening,
    seed: int,
    index: int,
) -> None:
    if opening.room_use == "bathroom":
        return
    if abs(opening.centre_u_m) + opening.width_m / 2.0 > plane.span_m / 2.0 - 0.24:
        return
    curtain_variant_offset = Random(f"{INTERIOR_BACKGROUND_REVISION}:{seed}").randrange(
        len(_CURTAIN_STATES)
    )
    run_state = _CURTAIN_STATES[(curtain_variant_offset + index) % len(_CURTAIN_STATES)]
    if run_state == "bare":
        return
    tags = (
        INTERIOR_BACKGROUND_TAG,
        "interior-curtain",
        f"curtain-position:{run_state}",
        f"elevation:{opening.elevation}",
        f"opening:{opening.semantic_stem}",
    )
    members.append(
        _kinematic_elevation_member(
            f"house.interior.curtain.{opening.semantic_stem}.rod",
            SceneObjectType.CURTAIN,
            plane,
            opening,
            opening.centre_u_m,
            -0.38,
            opening.bottom_v_m + opening.height_m - 0.06,
            opening.width_m - 0.16,
            0.04,
            0.04,
            MountingSurfaceMaterial.METAL,
            tags,
        )
    )
    panel_fraction, panel_height_fraction = {
        "open": (0.15, 0.94),
        "partly-drawn": (0.32, 0.94),
        "closed": (0.48, 0.94),
        "tied": (0.13, 0.62),
    }[run_state]
    panel_width_m = opening.width_m * panel_fraction
    sill_clearance_m = 0.08
    panel_height_m = opening.height_m * panel_height_fraction - sill_clearance_m
    lateral_offset_m = opening.width_m / 2.0 - 0.08 - panel_width_m / 2.0
    for side, direction in (("west", -1.0), ("east", 1.0)):
        members.append(
            _kinematic_elevation_member(
                f"house.interior.curtain.{opening.semantic_stem}.panel.{side}",
                SceneObjectType.CURTAIN,
                plane,
                opening,
                opening.centre_u_m + direction * lateral_offset_m,
                -0.40,
                opening.bottom_v_m + sill_clearance_m + panel_height_m / 2.0,
                panel_width_m,
                0.025,
                panel_height_m,
                MountingSurfaceMaterial.TEXTILE,
                (*tags, side),
            )
        )


def _add_lamp_and_decor(
    members: list[SceneObject],
    profile: HouseShellProfile,
    plane: _ElevationPlane,
    openings: tuple[_Opening, ...],
    elevation: str,
    storey: int,
    seed: int,
) -> None:
    selected = openings[
        Random(f"lamp:{seed}:{elevation}:{storey}").randrange(len(openings))
    ]
    floor_z_m = profile.levels[storey].floor_z_m
    ceiling_z_m = (
        profile.levels[storey + 1].floor_z_m
        if storey + 1 < len(profile.levels)
        else profile.eaves_z_m - 0.10
    )
    x_m, y_m, _ = plane.world_frame_center(selected.centre_u_m, 0.0, -1.35)
    root = f"house.interior.storey.{storey}.room.{elevation}"
    tags = (
        INTERIOR_BACKGROUND_TAG,
        f"storey:{storey}",
        f"room:{elevation}",
        "interior-lamp",
    )
    members.extend(
        (
            _interior_scene_object(
                f"{root}.lamp.cord",
                SceneObjectType.LAMP,
                x_m,
                y_m,
                ceiling_z_m - 0.28,
                0.025,
                0.025,
                0.48,
                MountingSurfaceMaterial.METAL,
                tags,
            ),
            _interior_scene_object(
                f"{root}.lamp.shade",
                SceneObjectType.LAMP,
                x_m,
                y_m,
                ceiling_z_m - 0.57,
                0.46,
                0.46,
                0.20,
                MountingSurfaceMaterial.TEXTILE,
                tags,
            ),
            _interior_scene_object(
                f"{root}.lamp.bulb",
                SceneObjectType.LAMP,
                x_m,
                y_m,
                ceiling_z_m - 0.70,
                0.12,
                0.12,
                0.16,
                MountingSurfaceMaterial.WARM_LIGHT,
                (*tags, "warm-interior-light"),
            ),
        )
    )
    decor_opening = openings[(openings.index(selected) + 1) % len(openings)]
    decor_x_m, decor_y_m, _ = plane.world_frame_center(
        decor_opening.centre_u_m, 0.0, -1.45
    )
    plant_x_m = min(
        decor_x_m + 0.24,
        6.0 + profile.width_m / 2.0 - _ROOM_SHELL_INSET_M - 0.25,
    )
    decor_tags = (
        INTERIOR_BACKGROUND_TAG,
        f"storey:{storey}",
        f"room:{elevation}",
        "basic-room-furniture",
    )
    members.extend(
        (
            _interior_scene_object(
                f"{root}.table.top",
                SceneObjectType.INTERIOR_DECOR,
                decor_x_m,
                decor_y_m,
                floor_z_m + 0.68,
                0.78,
                0.42,
                0.08,
                MountingSurfaceMaterial.TIMBER,
                (*decor_tags, "table"),
            ),
            _interior_scene_object(
                f"{root}.table.pedestal",
                SceneObjectType.INTERIOR_DECOR,
                decor_x_m,
                decor_y_m,
                floor_z_m + 0.34,
                0.10,
                0.10,
                0.64,
                MountingSurfaceMaterial.METAL,
                (*decor_tags, "table"),
            ),
            _interior_scene_object(
                f"{root}.plant.pot",
                SceneObjectType.INTERIOR_DECOR,
                plant_x_m,
                decor_y_m,
                floor_z_m + 0.83,
                0.24,
                0.24,
                0.24,
                MountingSurfaceMaterial.CERAMIC,
                (*decor_tags, "interior-plant", "pot"),
            ),
            _interior_scene_object(
                f"{root}.plant.foliage",
                SceneObjectType.INTERIOR_DECOR,
                plant_x_m,
                decor_y_m,
                floor_z_m + 1.12,
                0.42,
                0.36,
                0.52,
                MountingSurfaceMaterial.GRASS,
                (*decor_tags, "interior-plant", "foliage"),
            ),
            _interior_scene_object(
                f"{root}.sofa.base",
                SceneObjectType.INTERIOR_DECOR,
                6.85,
                y_m,
                floor_z_m + 0.34,
                1.65,
                0.72,
                0.48,
                MountingSurfaceMaterial.TEXTILE,
                (*decor_tags, "sofa"),
            ),
            _interior_scene_object(
                f"{root}.sofa.back",
                SceneObjectType.INTERIOR_DECOR,
                6.85,
                y_m + (0.28 if elevation == "front" else -0.28),
                floor_z_m + 0.76,
                1.65,
                0.16,
                0.76,
                MountingSurfaceMaterial.TEXTILE,
                (*decor_tags, "sofa"),
            ),
            _interior_scene_object(
                f"{root}.chair.seat",
                SceneObjectType.INTERIOR_DECOR,
                4.45,
                y_m,
                floor_z_m + 0.48,
                0.52,
                0.52,
                0.12,
                MountingSurfaceMaterial.TIMBER,
                (*decor_tags, "chair"),
            ),
            _interior_scene_object(
                f"{root}.chair.back",
                SceneObjectType.INTERIOR_DECOR,
                4.45,
                y_m + (0.22 if elevation == "front" else -0.22),
                floor_z_m + 0.82,
                0.52,
                0.10,
                0.72,
                MountingSurfaceMaterial.TIMBER,
                (*decor_tags, "chair"),
            ),
            _interior_scene_object(
                f"{root}.bookcase",
                SceneObjectType.INTERIOR_DECOR,
                8.75,
                centre_y_for_room(profile, elevation),
                floor_z_m + 0.92,
                0.82,
                0.28,
                1.80,
                MountingSurfaceMaterial.TIMBER,
                (*decor_tags, "bookcase"),
            ),
            _interior_scene_object(
                f"{root}.radiator",
                SceneObjectType.INTERIOR_DECOR,
                3.35,
                plane.world_frame_center(0.0, 0.0, -0.48)[1],
                floor_z_m + 0.48,
                0.88,
                0.12,
                0.62,
                MountingSurfaceMaterial.METAL,
                (*decor_tags, "radiator"),
            ),
        )
    )


def centre_y_for_room(profile: HouseShellProfile, elevation: str) -> float:
    """Return a stable deep-room furniture line for front or rear views."""
    direction = 1.0 if elevation == "front" else -1.0
    elevation_y_m = (
        profile.front_y_m
        if elevation == "front"
        else profile.front_y_m + profile.depth_m
    )
    return elevation_y_m + direction * min(profile.depth_m * 0.38, 2.05)


def _kinematic_elevation_member(
    semantic_id: str,
    type: SceneObjectType,
    plane: _ElevationPlane,
    opening: _Opening,
    center_u_m: float,
    outward_offset_m: float,
    center_v_m: float,
    lateral_size_m: float,
    depth_m: float,
    size_z_m: float,
    material: MountingSurfaceMaterial,
    tags: tuple[str, ...],
) -> SceneObject:
    member = _elevation_member(
        semantic_id,
        type,
        plane,
        opening,
        center_u_m,
        outward_offset_m,
        center_v_m,
        lateral_size_m,
        depth_m,
        size_z_m,
        material,
        tags=tags,
    )
    return member.model_copy(
        update={"interaction_role": InteractionRole.KINEMATIC_VISUAL}
    )


def _interior_scene_object(
    semantic_id: str,
    type: SceneObjectType,
    x_m: float,
    y_m: float,
    z_m: float,
    size_x_m: float,
    size_y_m: float,
    size_z_m: float,
    material: MountingSurfaceMaterial,
    tags: tuple[str, ...],
) -> SceneObject:
    return _scene_object(
        semantic_id,
        type,
        x_m,
        y_m,
        z_m,
        size_x_m,
        size_y_m,
        size_z_m,
        material,
        parent_id="house.main",
        tags=tags,
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
    )


def _storey_for_opening(opening: _Opening, profile: HouseShellProfile) -> int:
    absolute_bottom_z_m = profile.base_floor_z_m + opening.bottom_v_m
    return max(
        index
        for index, level in enumerate(profile.levels)
        if level.floor_z_m <= absolute_bottom_z_m + 1.0e-6
    )


def _bounds_matrix(objects: Iterable[SceneObject]) -> np.ndarray:
    items = tuple(objects)
    bounds = tuple(
        value
        for item in items
        if (value := world_frame_bounds_array(item.geometry.shared_geometry))
        is not None
    )
    if not items or len(bounds) != len(items):
        raise ValueError("M8_INTERIOR_BACKGROUND_BOUNDS_UNAVAILABLE")
    return np.stack(bounds)
