"""Facade opening layout and structural aperture geometry."""

from robot_cleaner.domain.procedural_environment import (
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
)
from robot_cleaner.simulation.environment.architecture.residential.common import (
    HouseShellProfile,
    _eaves_world_z_m,
    _object,
    _Opening,
)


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
