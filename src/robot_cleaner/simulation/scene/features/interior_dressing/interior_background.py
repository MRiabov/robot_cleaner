"""Bounded visual room slices behind transparent residential glazing."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from random import Random

import numpy as np

from robot_cleaner.simulation.scene.features.openings.openings import (
    _facade_member,
)
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    HouseShellProfile,
    _FacadePlane,
    _Opening,
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import world_bounds_array
from robot_cleaner.simulation.scene.infrastructure.materials import SurfaceMaterial
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectKind,
)

INTERIOR_BACKGROUND_REVISION = "m8-interior-background-v1"
INTERIOR_BACKGROUND_TAG = "interior-background"
_CURTAIN_STATES = ("open", "partly-drawn", "closed", "tied", "bare")
_ROOM_SHELL_INSET_M = 0.38
_INTERIOR_KINDS = frozenset(
    {
        SceneObjectKind.INTERIOR_BACKDROP,
        SceneObjectKind.CURTAIN,
        SceneObjectKind.LAMP,
        SceneObjectKind.INTERIOR_DECOR,
    }
)


def build_interior_background(
    profile: HouseShellProfile,
    planes: Mapping[str, _FacadePlane],
    openings: Iterable[_Opening],
    *,
    seed: int,
) -> tuple[SceneObject, ...]:
    """Build deterministic full-depth visible rooms behind house apertures."""
    opening_tuple = tuple(opening for opening in openings if not opening.is_door)
    if not opening_tuple:
        raise ValueError("M8_INTERIOR_BACKGROUND_OPENINGS_MISSING")
    members: list[SceneObject] = []
    _add_room_closures(members, profile)
    for index, opening in enumerate(opening_tuple):
        _add_curtain(members, planes[opening.elevation], opening, seed, index)
    for storey, _level in enumerate(profile.levels):
        for facade in ("front", "rear"):
            storey_openings = tuple(
                opening
                for opening in opening_tuple
                if opening.elevation == facade
                and _storey_for_opening(opening, profile) == storey
            )
            if storey_openings:
                _add_lamp_and_decor(
                    members,
                    profile,
                    planes[facade],
                    storey_openings,
                    facade,
                    storey,
                    seed,
                )
    return tuple(members)


def validate_interior_background(
    objects: Iterable[SceneObject], *, require: bool = True
) -> None:
    """Fail closed when visual room context escapes or touches exterior geometry."""
    object_tuple = tuple(objects)
    background = tuple(
        item for item in object_tuple if INTERIOR_BACKGROUND_TAG in item.tags
    )
    if not background:
        if require:
            raise ValueError("M8_INTERIOR_BACKGROUND_MISSING")
        return
    house = next(
        (item for item in object_tuple if item.semantic_id == "house.main"), None
    )
    if house is None:
        if require:
            raise ValueError("M8_INTERIOR_BACKGROUND_HOUSE_MISSING")
        return
    if any(
        item.scene_object_kind not in _INTERIOR_KINDS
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
        SceneObjectKind.INTERIOR_BACKDROP,
        SceneObjectKind.CURTAIN,
        SceneObjectKind.LAMP,
        SceneObjectKind.INTERIOR_DECOR,
    }
    if required_kinds - {item.scene_object_kind for item in background}:
        raise ValueError("M8_INTERIOR_BACKGROUND_FAMILY_MISSING")
    closures = {
        tag
        for item in background
        if item.scene_object_kind is SceneObjectKind.INTERIOR_BACKDROP
        for tag in item.tags
        if tag.startswith("facade:")
    }
    if closures != {"facade:front", "facade:rear", "facade:east"}:
        raise ValueError("M8_INTERIOR_BACKGROUND_SIGHTLINE_UNCLOSED")
    curtains = tuple(
        item for item in background if item.scene_object_kind is SceneObjectKind.CURTAIN
    )
    if not curtains or any(
        not any(tag.startswith("curtain-state:") for tag in item.tags)
        for item in curtains
    ):
        raise ValueError("M8_INTERIOR_BACKGROUND_CURTAIN_STATE_INVALID")
    exterior = tuple(
        item
        for item in object_tuple
        if item.scene_object_kind
        in {
            SceneObjectKind.ELEVATION_WALL,
            SceneObjectKind.PANE,
            SceneObjectKind.WINDOW_FRAME,
            SceneObjectKind.WINDOW_SILL,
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
    """Return manifest-ready deterministic inventory and cost surfaces."""
    background = tuple(item for item in objects if INTERIOR_BACKGROUND_TAG in item.tags)
    states = sorted(
        {
            tag.removeprefix("curtain-state:")
            for item in background
            for tag in item.tags
            if tag.startswith("curtain-state:")
        }
    )
    return {
        "revision": INTERIOR_BACKGROUND_REVISION,
        "entity_count": len(background),
        "semantic_ids": tuple(sorted(item.semantic_id for item in background)),
        "curtain_states": tuple(states),
        "interaction_role": InteractionRole.KINEMATIC_VISUAL.value,
        "changes_exterior_task_truth": False,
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
                _interior_object(
                    f"house.interior.storey.{storey}.partition.middle",
                    SceneObjectKind.INTERIOR_BACKDROP,
                    centre_x_m,
                    centre_y_m,
                    floor_z_m + room_height_m / 2.0,
                    interior_width_m,
                    wall_thickness_m,
                    room_height_m,
                    SurfaceMaterial.INTERIOR_PAINT,
                    (
                        *common_tags,
                        "sightline-closure",
                        "facade:front",
                        "facade:rear",
                        "room-partition",
                    ),
                ),
                _interior_object(
                    f"house.interior.storey.{storey}.lining.west",
                    SceneObjectKind.INTERIOR_BACKDROP,
                    centre_x_m - profile.width_m / 2.0 + inset_m,
                    centre_y_m,
                    floor_z_m + room_height_m / 2.0,
                    wall_thickness_m,
                    interior_depth_m,
                    room_height_m,
                    SurfaceMaterial.INTERIOR_PAINT,
                    (
                        *common_tags,
                        "sightline-closure",
                        "facade:east",
                        "interior-wall-lining",
                    ),
                ),
                _interior_object(
                    f"house.interior.storey.{storey}.floor",
                    SceneObjectKind.INTERIOR_BACKDROP,
                    centre_x_m,
                    centre_y_m,
                    floor_z_m + 0.02,
                    interior_width_m,
                    interior_depth_m,
                    0.04,
                    SurfaceMaterial.TIMBER,
                    (*common_tags, "room-floor"),
                ),
                _interior_object(
                    f"house.interior.storey.{storey}.ceiling",
                    SceneObjectKind.INTERIOR_BACKDROP,
                    centre_x_m,
                    centre_y_m,
                    ceiling_z_m - 0.04,
                    interior_width_m,
                    interior_depth_m,
                    0.08,
                    SurfaceMaterial.INTERIOR_PAINT,
                    (*common_tags, "storey-separation", "ceiling"),
                ),
            )
        )


def _add_curtain(
    members: list[SceneObject],
    plane: _FacadePlane,
    opening: _Opening,
    seed: int,
    index: int,
) -> None:
    if opening.room_use == "bathroom":
        return
    if abs(opening.centre_u_m) + opening.width_m / 2.0 > plane.span_m / 2.0 - 0.24:
        return
    state_offset = Random(f"{INTERIOR_BACKGROUND_REVISION}:{seed}").randrange(
        len(_CURTAIN_STATES)
    )
    state = _CURTAIN_STATES[(state_offset + index) % len(_CURTAIN_STATES)]
    if state == "bare":
        return
    tags = (
        INTERIOR_BACKGROUND_TAG,
        "interior-curtain",
        f"curtain-state:{state}",
        f"facade:{opening.elevation}",
        f"opening:{opening.semantic_stem}",
    )
    members.append(
        _kinematic_facade_member(
            f"house.interior.curtain.{opening.semantic_stem}.rod",
            SceneObjectKind.CURTAIN,
            plane,
            opening,
            opening.centre_u_m,
            -0.38,
            opening.bottom_v_m + opening.height_m - 0.06,
            opening.width_m - 0.16,
            0.04,
            0.04,
            SurfaceMaterial.METAL,
            tags,
        )
    )
    panel_fraction, panel_height_fraction = {
        "open": (0.15, 0.94),
        "partly-drawn": (0.32, 0.94),
        "closed": (0.48, 0.94),
        "tied": (0.13, 0.62),
    }[state]
    panel_width_m = opening.width_m * panel_fraction
    sill_clearance_m = 0.08
    panel_height_m = opening.height_m * panel_height_fraction - sill_clearance_m
    lateral_offset_m = opening.width_m / 2.0 - 0.08 - panel_width_m / 2.0
    for side, direction in (("west", -1.0), ("east", 1.0)):
        members.append(
            _kinematic_facade_member(
                f"house.interior.curtain.{opening.semantic_stem}.panel.{side}",
                SceneObjectKind.CURTAIN,
                plane,
                opening,
                opening.centre_u_m + direction * lateral_offset_m,
                -0.40,
                opening.bottom_v_m + sill_clearance_m + panel_height_m / 2.0,
                panel_width_m,
                0.025,
                panel_height_m,
                SurfaceMaterial.TEXTILE,
                (*tags, side),
            )
        )


def _add_lamp_and_decor(
    members: list[SceneObject],
    profile: HouseShellProfile,
    plane: _FacadePlane,
    openings: tuple[_Opening, ...],
    facade: str,
    storey: int,
    seed: int,
) -> None:
    selected = openings[
        Random(f"lamp:{seed}:{facade}:{storey}").randrange(len(openings))
    ]
    floor_z_m = profile.levels[storey].floor_z_m
    ceiling_z_m = (
        profile.levels[storey + 1].floor_z_m
        if storey + 1 < len(profile.levels)
        else profile.eaves_z_m - 0.10
    )
    x_m, y_m, _ = plane.world_center(selected.centre_u_m, 0.0, -1.35)
    root = f"house.interior.storey.{storey}.room.{facade}"
    tags = (
        INTERIOR_BACKGROUND_TAG,
        f"storey:{storey}",
        f"room:{facade}",
        "interior-lamp",
    )
    members.extend(
        (
            _interior_object(
                f"{root}.lamp.cord",
                SceneObjectKind.LAMP,
                x_m,
                y_m,
                ceiling_z_m - 0.28,
                0.025,
                0.025,
                0.48,
                SurfaceMaterial.METAL,
                tags,
            ),
            _interior_object(
                f"{root}.lamp.shade",
                SceneObjectKind.LAMP,
                x_m,
                y_m,
                ceiling_z_m - 0.57,
                0.46,
                0.46,
                0.20,
                SurfaceMaterial.TEXTILE,
                tags,
            ),
            _interior_object(
                f"{root}.lamp.bulb",
                SceneObjectKind.LAMP,
                x_m,
                y_m,
                ceiling_z_m - 0.70,
                0.12,
                0.12,
                0.16,
                SurfaceMaterial.WARM_LIGHT,
                (*tags, "warm-interior-light"),
            ),
        )
    )
    decor_opening = openings[(openings.index(selected) + 1) % len(openings)]
    decor_x_m, decor_y_m, _ = plane.world_center(decor_opening.centre_u_m, 0.0, -1.45)
    plant_x_m = min(
        decor_x_m + 0.24,
        6.0 + profile.width_m / 2.0 - _ROOM_SHELL_INSET_M - 0.25,
    )
    decor_tags = (
        INTERIOR_BACKGROUND_TAG,
        f"storey:{storey}",
        f"room:{facade}",
        "basic-room-furniture",
    )
    members.extend(
        (
            _interior_object(
                f"{root}.table.top",
                SceneObjectKind.INTERIOR_DECOR,
                decor_x_m,
                decor_y_m,
                floor_z_m + 0.68,
                0.78,
                0.42,
                0.08,
                SurfaceMaterial.TIMBER,
                (*decor_tags, "table"),
            ),
            _interior_object(
                f"{root}.table.pedestal",
                SceneObjectKind.INTERIOR_DECOR,
                decor_x_m,
                decor_y_m,
                floor_z_m + 0.34,
                0.10,
                0.10,
                0.64,
                SurfaceMaterial.METAL,
                (*decor_tags, "table"),
            ),
            _interior_object(
                f"{root}.plant.pot",
                SceneObjectKind.INTERIOR_DECOR,
                plant_x_m,
                decor_y_m,
                floor_z_m + 0.83,
                0.24,
                0.24,
                0.24,
                SurfaceMaterial.CERAMIC,
                (*decor_tags, "interior-plant", "pot"),
            ),
            _interior_object(
                f"{root}.plant.foliage",
                SceneObjectKind.INTERIOR_DECOR,
                plant_x_m,
                decor_y_m,
                floor_z_m + 1.12,
                0.42,
                0.36,
                0.52,
                SurfaceMaterial.GRASS,
                (*decor_tags, "interior-plant", "foliage"),
            ),
            _interior_object(
                f"{root}.sofa.base",
                SceneObjectKind.INTERIOR_DECOR,
                6.85,
                y_m,
                floor_z_m + 0.34,
                1.65,
                0.72,
                0.48,
                SurfaceMaterial.TEXTILE,
                (*decor_tags, "sofa"),
            ),
            _interior_object(
                f"{root}.sofa.back",
                SceneObjectKind.INTERIOR_DECOR,
                6.85,
                y_m + (0.28 if facade == "front" else -0.28),
                floor_z_m + 0.76,
                1.65,
                0.16,
                0.76,
                SurfaceMaterial.TEXTILE,
                (*decor_tags, "sofa"),
            ),
            _interior_object(
                f"{root}.chair.seat",
                SceneObjectKind.INTERIOR_DECOR,
                4.45,
                y_m,
                floor_z_m + 0.48,
                0.52,
                0.52,
                0.12,
                SurfaceMaterial.TIMBER,
                (*decor_tags, "chair"),
            ),
            _interior_object(
                f"{root}.chair.back",
                SceneObjectKind.INTERIOR_DECOR,
                4.45,
                y_m + (0.22 if facade == "front" else -0.22),
                floor_z_m + 0.82,
                0.52,
                0.10,
                0.72,
                SurfaceMaterial.TIMBER,
                (*decor_tags, "chair"),
            ),
            _interior_object(
                f"{root}.bookcase",
                SceneObjectKind.INTERIOR_DECOR,
                8.75,
                centre_y_for_room(profile, facade),
                floor_z_m + 0.92,
                0.82,
                0.28,
                1.80,
                SurfaceMaterial.TIMBER,
                (*decor_tags, "bookcase"),
            ),
            _interior_object(
                f"{root}.radiator",
                SceneObjectKind.INTERIOR_DECOR,
                3.35,
                plane.world_center(0.0, 0.0, -0.48)[1],
                floor_z_m + 0.48,
                0.88,
                0.12,
                0.62,
                SurfaceMaterial.METAL,
                (*decor_tags, "radiator"),
            ),
        )
    )


def centre_y_for_room(profile: HouseShellProfile, facade: str) -> float:
    """Return a stable deep-room furniture line for front or rear views."""
    direction = 1.0 if facade == "front" else -1.0
    facade_y_m = (
        profile.front_y_m if facade == "front" else profile.front_y_m + profile.depth_m
    )
    return facade_y_m + direction * min(profile.depth_m * 0.38, 2.05)


def _kinematic_facade_member(
    semantic_id: str,
    kind: SceneObjectKind,
    plane: _FacadePlane,
    opening: _Opening,
    center_u_m: float,
    outward_offset_m: float,
    center_v_m: float,
    lateral_size_m: float,
    depth_m: float,
    size_z_m: float,
    material: SurfaceMaterial,
    tags: tuple[str, ...],
) -> SceneObject:
    member = _facade_member(
        semantic_id,
        kind,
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


def _interior_object(
    semantic_id: str,
    kind: SceneObjectKind,
    x_m: float,
    y_m: float,
    z_m: float,
    size_x_m: float,
    size_y_m: float,
    size_z_m: float,
    material: SurfaceMaterial,
    tags: tuple[str, ...],
) -> SceneObject:
    return _scene_object(
        semantic_id,
        kind,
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
        if (value := world_bounds_array(item.geometry.shared_geometry)) is not None
    )
    if not items or len(bounds) != len(items):
        raise ValueError("M8_INTERIOR_BACKGROUND_BOUNDS_UNAVAILABLE")
    return np.stack(bounds)
