"""Elevation opening arrangement and structural aperture geometry."""

from dataclasses import replace
from random import Random

from robot_cleaner.simulation.scene.features.openings.door_profiles import (
    door_opening_panel_profile,
)
from robot_cleaner.simulation.scene.features.openings.window_grid import (
    GridCell,
    rectangular_window_grid,
    window_grid_weights,
)
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    HouseShellProfile,
    RearExtensionFootprint,
    _ElevationPlane,
    _Opening,
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import SceneObject, SceneObjectType

_DOOR_PRIVACY_GLAZING_PROBABILITY = 0.85
_BATHROOM_PRIVACY_GLAZING_PROBABILITY = 0.90


def build_front_openings(profile: HouseShellProfile) -> tuple[_Opening, ...]:
    """Define a capacity-driven front elevation around its entrance aperture.

    The front elevation is not a fixed two-window template.  Its available
    wall span is split into independent, non-overlapping opening slots on each
    side of the door, so a wider detached house grows in actual wall apertures
    rather than by stacking panes over a smaller front elevation.
    """
    entrance_v_m = profile.level_bottom_v_m(profile.entrance_level)
    sill_v_m = entrance_v_m + (0.65 if profile.has_raised_entrance else 0.9)
    pane_height_m = 1.65 if profile.wall_height_m > 4.0 else 1.45
    door_centre_u_m = -0.25
    door_width_m = 1.05
    window_count = _front_window_count(profile)
    if window_count in {2, 3}:
        openings = list(
            _patterned_front_openings(
                profile,
                window_count=window_count,
                sill_v_m=sill_v_m,
                pane_height_m=pane_height_m,
                entrance_v_m=entrance_v_m,
            )
        )
    else:
        left_count = (window_count + 1) // 2
        names = _front_window_names(window_count)
        openings = [
            *_front_window_slots(
                profile,
                door_centre_u_m,
                door_width_m,
                names[:left_count],
                left_side=True,
                sill_v_m=sill_v_m,
                pane_height_m=pane_height_m,
            ),
            _Opening(
                "house.door.front",
                door_centre_u_m,
                door_width_m,
                entrance_v_m,
                2.1,
                is_door=True,
            ),
            *_front_window_slots(
                profile,
                door_centre_u_m,
                door_width_m,
                names[left_count:],
                left_side=False,
                sill_v_m=sill_v_m,
                pane_height_m=pane_height_m,
            ),
        ]
    primary_windows = tuple(opening for opening in openings if not opening.is_door)
    upper_level = profile.level_above(profile.entrance_level)
    if upper_level is not None:
        openings.extend(
            _aligned_level_windows(
                primary_windows,
                elevation="front",
                names=_upper_window_names(window_count),
                level_name=upper_level.name,
                bottom_v_m=profile.level_bottom_v_m(upper_level.name, 0.25),
                height_m=1.35,
            )
        )
    entrance_index = profile.levels.index(profile.level(profile.entrance_level))
    if entrance_index:
        lower_level = profile.levels[entrance_index - 1]
        openings.append(
            _Opening(
                f"house.window.front.{lower_level.name}",
                profile.width_m * 0.295,
                1.15,
                profile.level_bottom_v_m(lower_level.name, 0.35),
                1.2,
                reachable=False,
            )
        )
    return tuple(openings)


def _patterned_front_openings(
    profile: HouseShellProfile,
    *,
    window_count: int,
    sill_v_m: float,
    pane_height_m: float,
    entrance_v_m: float,
) -> tuple[_Opening, ...]:
    """Build one deliberate two-storey elevation from named vertical bays.

    Two-window elevations use a central, left, or right entry.  Three-window
    elevations use one of three four-slot compositions, with the entry taking
    a defined slot and every remaining window continuing through both storeys.
    """
    if window_count == 2:
        pattern_offsets = (
            (-0.28, 0.28),  # central entry with flanking bays
            (-0.31, 0.25),  # gently offset entry with balanced masonry reveals
            (-0.20, 0.34),  # mirrored variation without a corner-hugging bay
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
    door_centre_u_m = -0.25 * mirror_sign
    openings = [
        _Opening(
            f"house.window.front.{name}",
            offset * profile.width_m,
            window_width_m,
            sill_v_m,
            pane_height_m,
            reachable=index == 0,
        )
        for index, (name, offset) in enumerate(zip(names, window_offsets, strict=True))
    ]
    openings.append(
        _Opening(
            "house.door.front",
            door_centre_u_m,
            1.05,
            entrance_v_m,
            2.1,
            is_door=True,
        )
    )
    return tuple(openings)


def _front_window_count(profile: HouseShellProfile) -> int:
    """Choose independent front openings from usable front-elevation width.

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
    door_centre_u_m: float,
    door_width_m: float,
    names: tuple[str, ...],
    *,
    left_side: bool,
    sill_v_m: float,
    pane_height_m: float,
    semantic_prefix: str = "house.window.front",
    elevation: str = "front",
) -> tuple[_Opening, ...]:
    """Distribute front-window apertures across one physical wall span."""
    if not names:
        return ()
    corner_clearance_m = 0.70
    door_clearance_m = 0.38
    wall_left_m = -profile.width_m / 2.0
    wall_right_m = profile.width_m / 2.0
    if left_side:
        span_start_m = wall_left_m + corner_clearance_m
        span_end_m = door_centre_u_m - door_width_m / 2.0 - door_clearance_m
    else:
        span_start_m = door_centre_u_m + door_width_m / 2.0 + door_clearance_m
        span_end_m = wall_right_m - corner_clearance_m
    span_m = span_end_m - span_start_m
    gap_m = 0.38
    window_width_m = min(1.85, (span_m - gap_m * (len(names) - 1)) / len(names))
    if window_width_m < 0.90:
        raise ValueError("HOUSE_FRONT_ELEVATION_CAPACITY_EXCEEDED")
    return tuple(
        _Opening(
            f"{semantic_prefix}.{name}",
            span_start_m + window_width_m / 2.0 + index * (window_width_m + gap_m),
            window_width_m,
            sill_v_m,
            pane_height_m,
            reachable=index == 0 and left_side,
            elevation=elevation,
        )
        for index, name in enumerate(names)
    )


def _upper_window_names(ground_window_count: int) -> tuple[str, ...]:
    """Keep a conventional upper storey aligned to a two- or three-bay elevation."""
    return (
        ("left", "centre", "right") if ground_window_count >= 3 else ("left", "right")
    )


def _aligned_level_windows(
    lower_openings: tuple[_Opening, ...],
    *,
    elevation: str,
    names: tuple[str, ...],
    level_name: str,
    bottom_v_m: float,
    height_m: float,
) -> tuple[_Opening, ...]:
    """Stack one level's windows directly above an existing front-elevation bay set."""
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
            f"house.window.{elevation}.{level_name}.{name}",
            source.centre_u_m,
            source.width_m,
            bottom_v_m,
            height_m,
            reachable=False,
            elevation=elevation,
        )
        for name, source in zip(names, source_openings, strict=True)
    )


# A window clipped by an attached extension keeps this much wall between its
# surround and the extension's face, and is dropped below the width it could
# still be built at: a narrower one is a slot, not a window.
_REAR_EXTENSION_REVEAL_M = 0.15
_MINIMUM_CLIPPED_REAR_WINDOW_WIDTH_M = 0.60


def _clip_rear_windows_to_extension(
    openings: tuple[_Opening, ...],
    footprint: RearExtensionFootprint | None,
    centre_x_m: float,
) -> tuple[_Opening, ...]:
    """Keep each rear ground-floor window out of the attached extension's walls.

    The extension is a room standing in front of the rear elevation, so its two
    side walls occupy that elevation's plane. A window laid out across the whole
    rear wall can therefore straddle one of them, and its frame, sill, and lintel
    run into solid brick. A straddling window keeps whichever side of the
    extension it mostly belongs to - the exposed wall outside it, or the cavity
    inside it - and is clipped clear of the wall with a reveal.
    """
    if footprint is None:
        return openings
    cavity_left_m, cavity_right_m = footprint.cavity_x_m
    outer_left_m, outer_right_m = footprint.outer_x_m
    result: list[_Opening] = []
    for opening in openings:
        if opening.is_door:
            result.append(opening)
            continue
        left_m = opening.centre_u_m - opening.width_m / 2.0 + centre_x_m
        right_m = opening.centre_u_m + opening.width_m / 2.0 + centre_x_m
        if right_m <= outer_left_m or left_m >= outer_right_m:
            result.append(opening)
            continue
        outside_left_m = min(right_m, outer_left_m) - left_m
        outside_right_m = right_m - max(left_m, outer_right_m)
        inside_m = min(right_m, cavity_right_m) - max(left_m, cavity_left_m)
        match max(
            (outside_left_m, "west"), (outside_right_m, "east"), (inside_m, "inside")
        )[1]:
            case "west":
                right_m = outer_left_m - _REAR_EXTENSION_REVEAL_M
            case "east":
                left_m = outer_right_m + _REAR_EXTENSION_REVEAL_M
            case _:
                left_m = max(left_m, cavity_left_m + _REAR_EXTENSION_REVEAL_M)
                right_m = min(right_m, cavity_right_m - _REAR_EXTENSION_REVEAL_M)
        width_m = right_m - left_m
        if width_m < _MINIMUM_CLIPPED_REAR_WINDOW_WIDTH_M:
            # The extension leaves no wall to build this aperture on; the rear
            # elevation keeps its remaining windows rather than the scene
            # refusing a draw.
            continue
        result.append(
            replace(
                opening,
                centre_u_m=(left_m + right_m) / 2.0 - centre_x_m,
                width_m=width_m,
            )
        )
    return tuple(result)


def _rear_openings(
    profile: HouseShellProfile, centre_x_m: float
) -> tuple[_Opening, ...]:
    """Define a back elevation that mirrors the selected storey capacity."""
    rear_level = profile.level(profile.rear_door_level)
    rear_v_m = profile.level_bottom_v_m(rear_level.name)
    sill_v_m = rear_v_m + (0.35 if profile.has_raised_entrance else 0.90)
    ground_window_count = min(3, _front_window_count(profile))
    left_count = (ground_window_count + 1) // 2
    names = ("west", "centre", "east")[:ground_window_count]
    door_centre_u_m = -0.25
    door_width_m = 1.05
    openings = [
        *_front_window_slots(
            profile,
            door_centre_u_m,
            door_width_m,
            names[:left_count],
            left_side=True,
            sill_v_m=sill_v_m,
            pane_height_m=1.35,
            semantic_prefix="house.window.rear",
            elevation="rear",
        ),
        _Opening(
            "house.door.rear",
            door_centre_u_m,
            door_width_m,
            rear_v_m,
            2.1,
            is_door=True,
            elevation="rear",
        ),
        *_front_window_slots(
            profile,
            door_centre_u_m,
            door_width_m,
            names[left_count:],
            left_side=False,
            sill_v_m=sill_v_m,
            pane_height_m=1.35,
            semantic_prefix="house.window.rear",
            elevation="rear",
        ),
    ]
    source_windows = tuple(opening for opening in openings if not opening.is_door)
    clipped = {
        opening.semantic_stem: opening
        for opening in _clip_rear_windows_to_extension(
            source_windows, profile.rear_extension_footprint, centre_x_m
        )
    }
    openings = [
        opening if opening.is_door else clipped[opening.semantic_stem]
        for opening in openings
        if opening.is_door or opening.semantic_stem in clipped
    ]
    for level in profile.levels:
        if level.name == rear_level.name:
            continue
        openings.extend(
            _aligned_level_windows(
                source_windows,
                elevation="rear",
                names=("west", "centre", "east")[:ground_window_count],
                level_name=level.name,
                bottom_v_m=profile.level_bottom_v_m(
                    level.name,
                    0.65 if level.name == profile.entrance_level else 0.25,
                ),
                height_m=1.35,
            )
        )
    return tuple(openings)


def _east_openings(profile: HouseShellProfile) -> tuple[_Opening, ...]:
    """Define separated side windows and the side-access door aperture."""
    entrance_v_m = profile.level_bottom_v_m(profile.entrance_level)
    sill_v_m = entrance_v_m + (0.65 if profile.has_raised_entrance else 0.90)
    windows = (
        _Opening(
            "house.window.side.east.front",
            profile.depth_m * (0.20 - 0.5),
            1.25,
            sill_v_m,
            1.25,
            reachable=False,
            elevation="east",
        ),
        _Opening(
            "house.window.side.east.rear",
            profile.depth_m * (0.43 - 0.5),
            1.15,
            sill_v_m,
            1.25,
            reachable=False,
            elevation="east",
        ),
    )
    if profile.side_door_level is None:
        return windows
    door_v_m = profile.level_bottom_v_m(profile.side_door_level)
    return (
        windows[0],
        _Opening(
            "house.door.side.east",
            profile.depth_m * (0.68 - 0.5),
            1.0,
            door_v_m,
            2.05,
            is_door=True,
            elevation="east",
        ),
        windows[1],
    )


def assign_opening_privacy_roles(
    openings: tuple[_Opening, ...], seed: int
) -> tuple[_Opening, ...]:
    """Assign reproducible privacy glass to doors and one bathroom aperture."""
    windows = tuple(opening for opening in openings if not opening.is_door)
    candidate_tiers = (
        tuple(
            opening
            for opening in windows
            if opening.elevation == "rear" and ".upper." in opening.semantic_stem
        ),
        tuple(opening for opening in windows if opening.elevation == "east"),
        tuple(opening for opening in windows if opening.elevation == "rear"),
        windows,
    )
    candidates = next(tier for tier in candidate_tiers if tier)
    bathroom_stem = Random(f"bathroom-aperture:{seed}").choice(candidates).semantic_stem
    assigned: list[_Opening] = []
    for opening in openings:
        room_use = "bathroom" if opening.semantic_stem == bathroom_stem else None
        probability = (
            _DOOR_PRIVACY_GLAZING_PROBABILITY
            if opening.is_door
            else _BATHROOM_PRIVACY_GLAZING_PROBABILITY
            if room_use == "bathroom"
            else 0.0
        )
        privacy_glazing = (
            Random(f"privacy-glazing:{seed}:{opening.semantic_stem}").random()
            < probability
        )
        assigned.append(
            replace(
                opening,
                room_use=room_use,
                privacy_glazing=privacy_glazing,
            )
        )
    return tuple(assigned)


def _opening_glazing_tags(opening: _Opening) -> tuple[str, ...]:
    tags: list[str] = []
    if opening.room_use is not None:
        tags.append(f"room-use:{opening.room_use}")
    if opening.privacy_glazing:
        tags.append("privacy-glazing")
    return tuple(tags)


def _add_x_aperture_wall(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    plane: _ElevationPlane,
    openings: tuple[_Opening, ...],
    wall_thickness_m: float,
    *,
    semantic_prefix: str = "house.elevation",
    parent_id: str = "house.main",
    owner: str = "property_owner",
    material: MountingSurfaceMaterial = MountingSurfaceMaterial.BRICK,
) -> None:
    """Fill an x-aligned front elevation around declared rectangular apertures.

    Horizontal wall bands let upper-storey and ground-storey windows share an x
    range while preserving genuine holes in the structural elevation.
    """
    _validate_elevation_openings_2d(plane, openings, profile.wall_height_m)
    elevations = sorted(
        {
            0.0,
            profile.wall_height_m,
            *(opening.bottom_v_m for opening in openings),
            *(opening.bottom_v_m + opening.height_m for opening in openings),
        }
    )
    for wall_band_index, (bottom_z_m, top_z_m) in enumerate(
        zip(elevations, elevations[1:])
    ):
        occupied = sorted(
            (
                opening.centre_u_m - opening.width_m / 2.0,
                opening.centre_u_m + opening.width_m / 2.0,
            )
            for opening in openings
            if opening.bottom_v_m <= bottom_z_m
            and opening.bottom_v_m + opening.height_m >= top_z_m
        )
        cursor_x_m = -plane.span_m / 2.0
        for interval_index, (opening_left_m, opening_right_m) in enumerate(occupied):
            _add_elevation_block(
                objects,
                f"{semantic_prefix}.{plane.elevation}.wall-band.{wall_band_index}.pier.{interval_index}",
                plane,
                (cursor_x_m + opening_left_m) / 2.0,
                bottom_z_m,
                top_z_m,
                opening_left_m - cursor_x_m,
                wall_thickness_m,
                parent_id=parent_id,
                owner=owner,
                material=material,
            )
            cursor_x_m = max(cursor_x_m, opening_right_m)
        _add_elevation_block(
            objects,
            f"{semantic_prefix}.{plane.elevation}.wall-band.{wall_band_index}.pier.final",
            plane,
            (cursor_x_m + plane.span_m / 2.0) / 2.0,
            bottom_z_m,
            top_z_m,
            plane.span_m / 2.0 - cursor_x_m,
            wall_thickness_m,
            parent_id=parent_id,
            owner=owner,
            material=material,
        )


def _add_y_aperture_wall(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    plane: _ElevationPlane,
    openings: tuple[_Opening, ...],
    wall_thickness_m: float,
    *,
    material: MountingSurfaceMaterial = MountingSurfaceMaterial.BRICK,
) -> None:
    """Fill a y-aligned elevation around side-access openings without overlap."""
    _validate_elevation_openings_2d(plane, openings, profile.wall_height_m)
    elevations = sorted(
        {
            0.0,
            profile.wall_height_m,
            *(opening.bottom_v_m for opening in openings),
            *(opening.bottom_v_m + opening.height_m for opening in openings),
        }
    )
    for wall_band_index, (bottom_z_m, top_z_m) in enumerate(
        zip(elevations, elevations[1:])
    ):
        occupied = sorted(
            (
                _opening_lateral_m(opening) - opening.width_m / 2.0,
                _opening_lateral_m(opening) + opening.width_m / 2.0,
            )
            for opening in openings
            if opening.bottom_v_m <= bottom_z_m
            and opening.bottom_v_m + opening.height_m >= top_z_m
        )
        cursor_y_m = -plane.span_m / 2.0
        for interval_index, (opening_front_m, opening_rear_m) in enumerate(occupied):
            _add_elevation_block(
                objects,
                f"house.elevation.{plane.elevation}.wall-band.{wall_band_index}.pier.{interval_index}",
                plane,
                (cursor_y_m + opening_front_m) / 2.0,
                bottom_z_m,
                top_z_m,
                opening_front_m - cursor_y_m,
                wall_thickness_m,
                material=material,
            )
            cursor_y_m = max(cursor_y_m, opening_rear_m)
        _add_elevation_block(
            objects,
            f"house.elevation.{plane.elevation}.wall-band.{wall_band_index}.pier.final",
            plane,
            (cursor_y_m + plane.span_m / 2.0) / 2.0,
            bottom_z_m,
            top_z_m,
            plane.span_m / 2.0 - cursor_y_m,
            wall_thickness_m,
            material=material,
        )


def _validate_elevation_openings_2d(
    plane: _ElevationPlane,
    openings: tuple[_Opening, ...],
    wall_height_m: float,
) -> None:
    """Reject invalid wall-local apertures before any 3D mesh is emitted."""
    half_span_m = plane.span_m / 2.0
    for opening in openings:
        if opening.elevation != plane.elevation:
            raise ValueError("HOUSE_OPENING_ELEVATION_PLANE_MISMATCH")
        if (
            opening.width_m <= 0.0
            or opening.height_m <= 0.0
            or opening.centre_u_m - opening.width_m / 2.0 < -half_span_m
            or opening.centre_u_m + opening.width_m / 2.0 > half_span_m
            or opening.bottom_v_m < 0.0
            or opening.bottom_v_m + opening.height_m > wall_height_m
        ):
            raise ValueError("HOUSE_OPENING_OUTSIDE_ELEVATION_2D")
    for index, first in enumerate(openings):
        first_left = first.centre_u_m - first.width_m / 2.0
        first_right = first.centre_u_m + first.width_m / 2.0
        first_top = first.bottom_v_m + first.height_m
        for second in openings[index + 1 :]:
            second_left = second.centre_u_m - second.width_m / 2.0
            second_right = second.centre_u_m + second.width_m / 2.0
            second_top = second.bottom_v_m + second.height_m
            if min(first_right, second_right) > max(first_left, second_left) and min(
                first_top, second_top
            ) > max(first.bottom_v_m, second.bottom_v_m):
                raise ValueError("HOUSE_OPENING_OVERLAP_2D")


def _add_elevation_block(
    objects: list[SceneObject],
    semantic_id: str,
    plane: _ElevationPlane,
    centre_u_m: float,
    bottom_v_m: float,
    top_v_m: float,
    width_m: float,
    thickness_m: float,
    *,
    parent_id: str = "house.main",
    owner: str = "property_owner",
    material: MountingSurfaceMaterial = MountingSurfaceMaterial.BRICK,
) -> None:
    """Add one positive-area elevation portion, skipping zero-width edges."""
    if width_m <= 0.001 or top_v_m <= bottom_v_m:
        return
    x_m, y_m, z_m = plane.world_frame_center(
        centre_u_m, (bottom_v_m + top_v_m) / 2.0, -thickness_m / 2.0
    )
    front_or_rear = plane.tangent_x != 0.0
    objects.append(
        _scene_object(
            semantic_id,
            SceneObjectType.ELEVATION_WALL,
            x_m,
            y_m,
            z_m,
            width_m if front_or_rear else thickness_m,
            thickness_m if front_or_rear else width_m,
            top_v_m - bottom_v_m,
            material,
            parent_id=parent_id,
            owner=owner,
            tags=(f"{plane.elevation}-elevation", "structural-wall"),
        )
    )


def _opening_lateral_m(opening: _Opening) -> float:
    """Return an aperture's horizontal coordinate in its elevation plane."""
    return opening.centre_u_m


def _add_opening_geometry(
    objects: list[SceneObject],
    plane: _ElevationPlane,
    opening: _Opening,
    wall_thickness_m: float,
    *,
    parent_id: str = "house.main",
    owner: str = "property_owner",
    window_subdivision_style: str = "regular",
) -> None:
    """Add orientation-aware assemblies inside real elevation openings."""
    lateral_m = _opening_lateral_m(opening)

    def member(
        semantic_id: str,
        type: SceneObjectType,
        lateral: float,
        plane_offset: float,
        center_v_m: float,
        lateral_size_m: float,
        depth_m: float,
        size_z_m: float,
        material: MountingSurfaceMaterial,
        *,
        protected: bool = False,
        reachable: bool | None = None,
        tags: tuple[str, ...] = (),
    ) -> SceneObject:
        return _elevation_member(
            semantic_id,
            type,
            plane,
            opening,
            lateral,
            plane_offset,
            center_v_m,
            lateral_size_m,
            depth_m,
            size_z_m,
            material,
            parent_id=parent_id,
            owner=owner,
            protected=protected,
            reachable=reachable,
            tags=tags,
        )

    if opening.is_door:
        opening_panel_width_m = opening.width_m - 0.08
        opening_panel_height_m = opening.height_m - 0.08
        opening_panel_bottom_v_m = opening.bottom_v_m + 0.04
        # Solid parts and glazing share one opening-panel plane. A glazing
        # rectangle moved ahead of the panel reads as a window carried in front
        # of the door, because nothing holds its edges.
        panel_offset_m = 0.03
        door_profile = door_opening_panel_profile(
            opening.elevation, architecture_style=window_subdivision_style
        )
        for part in door_profile.parts:
            semantic_id = (
                opening.semantic_stem
                if not part.suffix
                else f"{opening.semantic_stem}.{part.suffix}"
            )
            is_glazing = part.role == "glazing"
            objects.append(
                member(
                    semantic_id,
                    SceneObjectType.PANE
                    if is_glazing
                    else (
                        SceneObjectType.DOOR
                        if not part.suffix
                        else SceneObjectType.WINDOW_FRAME
                    ),
                    lateral_m + part.centre_u_fraction * opening_panel_width_m,
                    panel_offset_m,
                    opening_panel_bottom_v_m
                    + (part.bottom_v_fraction + part.height_fraction / 2.0)
                    * opening_panel_height_m,
                    part.width_fraction * opening_panel_width_m,
                    0.025 if is_glazing else 0.08,
                    part.height_fraction * opening_panel_height_m,
                    part.material,
                    protected=bool(part.suffix),
                    reachable=False if is_glazing else None,
                    tags=(
                        "door-glazing" if is_glazing else "door-opening-panel-member",
                        "non-target" if is_glazing else "protected-door-opening-panel",
                        f"door-profile:{door_profile.profile_id}",
                        f"{opening.elevation}-glazing"
                        if is_glazing
                        else f"{opening.elevation}-door",
                        *(_opening_glazing_tags(opening) if is_glazing else ()),
                    ),
                )
            )
        for side, direction in (("west", -1.0), ("east", 1.0)):
            objects.append(
                member(
                    f"{opening.semantic_stem}.frame.{side}",
                    SceneObjectType.WINDOW_FRAME,
                    lateral_m + direction * (opening.width_m / 2.0 - 0.07),
                    0.06,
                    opening.bottom_v_m + opening.height_m / 2.0,
                    0.14,
                    0.12,
                    opening.height_m,
                    MountingSurfaceMaterial.UPVC,
                    protected=True,
                    tags=("door-frame", side),
                )
            )
        objects.extend(
            (
                member(
                    f"{opening.semantic_stem}.frame.top",
                    SceneObjectType.WINDOW_FRAME,
                    lateral_m,
                    0.06,
                    opening.bottom_v_m + opening.height_m - 0.07,
                    opening.width_m,
                    0.12,
                    0.14,
                    MountingSurfaceMaterial.UPVC,
                    protected=True,
                    tags=("door-frame", "top"),
                ),
                member(
                    f"{opening.semantic_stem}.threshold",
                    SceneObjectType.STEP,
                    lateral_m,
                    0.22,
                    opening.bottom_v_m + 0.06,
                    opening.width_m + 0.2,
                    0.34,
                    0.12,
                    MountingSurfaceMaterial.STONE,
                    protected=True,
                    tags=("door-threshold", "elevation-connection", opening.elevation),
                ),
            )
        )
        return

    frame_width_m = 0.11
    frame_depth_m = 0.08
    frame_setback_m = 0.06
    frame_offset_m = -(frame_setback_m + frame_depth_m / 2.0)
    pane_depth_m = 0.035
    # Seat the glass inside the frame's own depth, as the canted-bay assembly
    # does. A pane placed behind the frame's back face leaves a slot all round
    # that reads as a gap between the window and its frame at every corner.
    pane_offset_m = frame_offset_m
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            member(
                f"{opening.semantic_stem}.frame.{side}",
                SceneObjectType.WINDOW_FRAME,
                lateral_m + direction * (opening.width_m / 2.0 - frame_width_m / 2.0),
                frame_offset_m,
                opening.bottom_v_m + opening.height_m / 2.0,
                frame_width_m,
                frame_depth_m,
                opening.height_m,
                MountingSurfaceMaterial.UPVC,
                protected=True,
                tags=("window-frame", "recessed-window-frame"),
            )
        )
    for edge, z_m in (
        ("bottom", opening.bottom_v_m + frame_width_m / 2.0),
        ("top", opening.bottom_v_m + opening.height_m - frame_width_m / 2.0),
    ):
        objects.append(
            member(
                f"{opening.semantic_stem}.frame.{edge}",
                SceneObjectType.WINDOW_FRAME,
                lateral_m,
                frame_offset_m,
                z_m,
                opening.width_m,
                frame_depth_m,
                frame_width_m,
                MountingSurfaceMaterial.UPVC,
                protected=True,
                tags=("window-frame", "recessed-window-frame"),
            )
        )
    mullion_width_m = 0.075
    transom_height_m = 0.075
    clear_width_m = opening.width_m - 2.0 * frame_width_m
    clear_height_m = opening.height_m - 2.0 * frame_width_m
    variant = _window_grid_variant(
        opening.semantic_stem,
        window_subdivision_style=window_subdivision_style,
    )
    column_weights, row_weights = window_grid_weights(variant)
    grid = rectangular_window_grid(
        clear_width_m,
        clear_height_m,
        column_weights=column_weights,
        row_weights=row_weights,
        mullion_width_m=mullion_width_m,
        transom_height_m=transom_height_m,
    )
    for grid_member in grid.mullions:
        identifier = (
            "center"
            if len(grid.mullions) == 1 or grid_member.index == len(grid.mullions) // 2
            else f"variant.{grid_member.index}"
        )
        objects.append(
            member(
                f"{opening.semantic_stem}.mullion.{identifier}",
                SceneObjectType.WINDOW_FRAME,
                lateral_m + grid_member.center_m,
                frame_offset_m,
                opening.bottom_v_m + opening.height_m / 2.0,
                mullion_width_m,
                frame_depth_m,
                clear_height_m,
                MountingSurfaceMaterial.UPVC,
                protected=True,
                tags=("window-mullion", "recessed-window-frame", variant),
            )
        )
    for grid_member in grid.transoms:
        identifier = (
            "center" if grid_member.index == 0 else f"variant.{grid_member.index}"
        )
        objects.append(
            member(
                f"{opening.semantic_stem}.transom.{identifier}",
                SceneObjectType.WINDOW_FRAME,
                lateral_m,
                frame_offset_m,
                opening.bottom_v_m + opening.height_m / 2.0 + grid_member.center_m,
                clear_width_m,
                frame_depth_m,
                transom_height_m,
                MountingSurfaceMaterial.UPVC,
                protected=True,
                tags=("window-transom", "recessed-window-frame", variant),
            )
        )
    objects.append(
        member(
            f"{opening.semantic_stem}.lintel",
            SceneObjectType.ELEVATION_WALL,
            lateral_m,
            -0.02,
            opening.bottom_v_m + opening.height_m + 0.08,
            opening.width_m + 0.16,
            wall_thickness_m + 0.04,
            0.16,
            MountingSurfaceMaterial.STONE,
            protected=True,
            tags=("window-lintel",),
        )
    )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            member(
                f"{opening.semantic_stem}.reveal.{side}",
                SceneObjectType.ELEVATION_WALL,
                lateral_m + direction * (opening.width_m / 2.0 - 0.025),
                -frame_setback_m / 2.0,
                opening.bottom_v_m + opening.height_m / 2.0,
                0.05,
                frame_setback_m,
                opening.height_m,
                MountingSurfaceMaterial.RENDER,
                tags=("window-reveal", "recessed-opening", side),
            )
        )
    for cell in grid.cells:
        objects.append(
            member(
                f"{opening.semantic_stem}.{_pane_suffix(cell, variant)}",
                SceneObjectType.PANE,
                lateral_m + cell.center_u_m,
                pane_offset_m,
                opening.bottom_v_m + opening.height_m / 2.0 + cell.center_v_m,
                cell.width_m,
                pane_depth_m,
                cell.height_m,
                MountingSurfaceMaterial.GLASS,
                reachable=opening.reachable,
                tags=(
                    "cleanable",
                    "recessed-glazing",
                    f"{opening.elevation}-glazing",
                    f"pane-row-{cell.row}-column-{cell.column}",
                    variant,
                    *_opening_glazing_tags(opening),
                ),
            )
        )
    objects.append(
        member(
            f"{opening.semantic_stem}.sill",
            SceneObjectType.WINDOW_SILL,
            lateral_m,
            -0.06,
            opening.bottom_v_m - 0.055,
            opening.width_m + 0.18,
            wall_thickness_m + 0.20,
            0.16,
            MountingSurfaceMaterial.STONE,
            protected=True,
            tags=("projecting-sill",),
        )
    )


def _window_grid_variant(
    semantic_stem: str,
    *,
    window_subdivision_style: str,
) -> str:
    """Choose visible, physical glazing-grid variations by stable aperture ID."""
    if semantic_stem.endswith(("west.outer", "east.outer", "rear.west")):
        return "four-light"
    if semantic_stem.endswith("centre-west"):
        return "picture-with-sidelights"
    if semantic_stem.endswith("centre-east"):
        return "three-light"
    if semantic_stem.endswith(("upper.centre", "rear.centre", "lower-ground")):
        return "sash-two-part"
    if semantic_stem.endswith("side.east.front"):
        return "toplight-over-pair"
    if semantic_stem.endswith("rear.east"):
        return "three-row"
    if window_subdivision_style == "irish-mixed":
        if semantic_stem.endswith(("left", "upper.left")):
            return "unequal-vertical-narrow-east"
        if semantic_stem.endswith(("right", "upper.right")):
            return "unequal-vertical-narrow-west"
    elif window_subdivision_style != "regular":
        raise ValueError(
            f"O3_WINDOW_SUBDIVISION_STYLE_UNSUPPORTED:{window_subdivision_style}"
        )
    return "two-over-two"


def _pane_suffix(cell: GridCell, variant: str) -> str:
    if cell.row == 0 and cell.column == 0:
        return "pane"
    if variant == "two-over-two":
        row = "lower" if cell.row == 0 else "upper"
        column = "left" if cell.column == 0 else "right"
        return f"pane.{row}.{column}"
    if variant.startswith("unequal-vertical"):
        return "pane" if cell.column == 0 else f"pane.column.{cell.column}"
    if variant in {"three-light", "picture-with-sidelights", "four-light"}:
        return "pane" if cell.column == 0 else f"pane.column.{cell.column}"
    if variant == "sash-two-part":
        return "pane" if cell.row == 0 else f"pane.row.{cell.row}"
    return f"pane.row.{cell.row}.column.{cell.column}"


def _elevation_member(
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
    *,
    parent_id: str = "house.main",
    owner: str = "property_owner",
    protected: bool = False,
    reachable: bool | None = None,
    tags: tuple[str, ...] = (),
) -> SceneObject:
    """Project one shallow 2D elevation layer through the wall's sole transform."""
    if opening.elevation != plane.elevation:
        raise ValueError("HOUSE_OPENING_ELEVATION_PLANE_MISMATCH")
    x_m, y_m, z_m = plane.world_frame_center(center_u_m, center_v_m, outward_offset_m)
    front_or_rear = plane.tangent_x != 0.0
    return _scene_object(
        semantic_id,
        type,
        x_m,
        y_m,
        z_m,
        lateral_size_m if front_or_rear else depth_m,
        depth_m if front_or_rear else lateral_size_m,
        size_z_m,
        material,
        parent_id=parent_id,
        owner=owner,
        protected=protected,
        reachable=reachable,
        tags=tags,
    )
