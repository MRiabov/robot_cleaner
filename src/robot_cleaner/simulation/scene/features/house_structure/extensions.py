"""Extension-wall geometry and property-owner scene object translation helpers."""

from collections.abc import Callable
from dataclasses import replace

from robot_cleaner.shared.geometry.primitives.primitives import Point2D
from robot_cleaner.simulation.scene.features.openings.door_profiles import (
    extension_door_opening_panel_arrangement,
)
from robot_cleaner.simulation.scene.infrastructure.construction.objects import (
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.construction.profiles import (
    ExtensionDoorSpec,
    ExtensionWallSpec,
    ExtensionWindowSpec,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)

_DEFAULT_EXTENSION_WALL_HEIGHT_M = 3.0
_MINIMUM_EXTENSION_WALL_HEIGHT_M = 2.4
_ROOF_ASSEMBLY_ABOVE_WALL_M = 0.23
_UPPER_WINDOW_CLEARANCE_M = 0.15


def _shared_extension_garden_walls(
    objects: list[SceneObject],
    centre_x_m: float,
    centre_y_m: float,
    width_m: float,
    depth_m: float,
    height_m: float,
) -> dict[str, str]:
    """Find garden walls within 0.5 m of an extension side and overlapping it."""
    result: dict[str, str] = {}
    for side, x_m in (
        ("front-left", centre_x_m - width_m / 2.0),
        ("front-right", centre_x_m + width_m / 2.0),
    ):
        for item in objects:
            if (
                item.scene_object_type is not SceneObjectType.WALL
                or "job_site_edge" not in item.tags
            ):
                continue
            bounds = item.geometry.world_frame_bounds
            overlaps_y = (
                bounds.minimum.y_m < centre_y_m + depth_m / 2.0
                and bounds.maximum.y_m > centre_y_m - depth_m / 2.0
            )
            if (
                overlaps_y
                and bounds.maximum.z_m >= height_m
                and abs(item.geometry.center_x_m - x_m) < 0.5
            ):
                result[side] = item.semantic_id
                break
    return result


def _house_finished_floor_z_m(objects: list[SceneObject]) -> float:
    """Read the house-owned finished-floor datum for attached assemblies."""
    foundation = next(
        (item for item in objects if item.semantic_id == "house.foundation.plinth"),
        None,
    )
    if foundation is None:
        raise ValueError("O2_EXTENSION_MISSING_HOUSE_FOUNDATION")
    return foundation.geometry.world_frame_bounds.maximum.z_m


def _rear_extension_wall_height_m(
    objects: list[SceneObject],
    *,
    centre_x_m: float,
    width_m: float,
    floor_z_m: float,
) -> float:
    """Keep the complete flat-roof edge below overlapping upper rear sills."""
    minimum_x_m = centre_x_m - width_m / 2.0
    maximum_x_m = centre_x_m + width_m / 2.0
    upper_sills = [
        item.geometry.world_frame_bounds
        for item in objects
        if item.semantic_id.startswith("house.window.rear.upper.")
        and item.semantic_id.endswith(".sill")
        and item.geometry.world_frame_bounds.minimum.x_m < maximum_x_m
        and item.geometry.world_frame_bounds.maximum.x_m > minimum_x_m
    ]
    if not upper_sills:
        return _DEFAULT_EXTENSION_WALL_HEIGHT_M
    wall_height_m = min(
        _DEFAULT_EXTENSION_WALL_HEIGHT_M,
        min(bounds.minimum.z_m for bounds in upper_sills)
        - floor_z_m
        - _ROOF_ASSEMBLY_ABOVE_WALL_M
        - _UPPER_WINDOW_CLEARANCE_M,
    )
    if wall_height_m < _MINIMUM_EXTENSION_WALL_HEIGHT_M:
        raise ValueError("O2_EXTENSION_UPPER_WINDOW_CLEARANCE_UNACHIEVABLE")
    return wall_height_m


def extension_wall_window_ids(spec: ExtensionWallSpec) -> tuple[str, ...]:
    """Expose stable window roots for a local extension-wall configuration."""
    return tuple(
        f"rear.extension.wall.{spec.local_wall_id}.window.{index}"
        for index, _ in enumerate(spec.windows, start=1)
    )


def extension_wall_specs(
    features: tuple[str, ...], *, width_m: float, depth_m: float
) -> tuple[ExtensionWallSpec, ...]:
    """Choose a coherent, profile-sensitive opening arrangement for a rear extension."""
    side_window = ExtensionWindowSpec(
        depth_m / 2.0, 0.95, 0.85, 1.25, columns=1, rows=2
    )
    if "multiple-glazed-extensions" in features:
        garden_windows = (
            ExtensionWindowSpec(0.65, 0.9, 0.65, 1.55, columns=1, rows=3),
            ExtensionWindowSpec(1.65, 0.9, 0.65, 1.55, columns=1, rows=3),
            ExtensionWindowSpec(width_m - 0.65, 0.9, 0.65, 1.55),
        )
        sliding_width_m = min(2.4, width_m - 3.3)
        sliding_centre_m = (2.1 + width_m - 1.1) / 2.0
        return (
            ExtensionWallSpec("front-left", (side_window,)),
            ExtensionWallSpec("front-right", (side_window,)),
            ExtensionWallSpec(
                "garden-facing",
                garden_windows,
                (
                    ExtensionDoorSpec(
                        sliding_centre_m,
                        sliding_width_m,
                        2.15,
                        arrangement="sliding-patio",
                    ),
                ),
            ),
        )
    garden_windows = (
        ExtensionWindowSpec(0.85, 1.15, 0.8, 1.35),
        ExtensionWindowSpec(width_m - 0.85, 1.15, 0.8, 1.35),
    )
    if width_m >= 7.0:
        garden_windows = (
            ExtensionWindowSpec(0.85, 1.15, 0.8, 1.35),
            ExtensionWindowSpec(2.25, 1.15, 0.8, 1.35),
            ExtensionWindowSpec(width_m - 2.25, 1.15, 0.8, 1.35),
            ExtensionWindowSpec(width_m - 0.85, 1.15, 0.8, 1.35),
        )
    return (
        ExtensionWallSpec("front-left"),
        ExtensionWallSpec("front-right", (side_window,)),
        ExtensionWallSpec(
            "garden-facing",
            garden_windows,
            (
                ExtensionDoorSpec(
                    width_m / 2.0,
                    min(1.75, width_m - 3.05),
                    2.1,
                    arrangement="french-pair",
                ),
            ),
        ),
    )


def extension_wall_without_apertures(
    spec: ExtensionWallSpec, exclusion_m: tuple[float, float]
) -> ExtensionWallSpec:
    """Drop the windows a later structure would cut through.

    A glazed conservatory attaches to the garden-facing wall. A window that
    straddles one of its side walls is neither inside it nor outside it: the wall
    cuts the opening in half and the sill and panes show through the glazing.
    The conservatory replaces what it covers, the way a bay replaces its backing
    window, so a window that is not wholly clear of it is not emitted.
    """
    minimum_m, maximum_m = exclusion_m
    kept = tuple(
        window
        for window in spec.windows
        if window.centre_m + window.width_m / 2.0 <= minimum_m
        or window.centre_m - window.width_m / 2.0 >= maximum_m
    )
    return replace(spec, windows=kept) if len(kept) != len(spec.windows) else spec


def _validate_extension_wall_spec(
    spec: ExtensionWallSpec, length_m: float, wall_height_m: float
) -> None:
    """Reject overlapping or out-of-wall extension apertures before assembly."""
    intervals: list[tuple[float, float]] = []
    for window in spec.windows:
        if window.width_m <= 0.0 or window.height_m <= 0.0:
            raise ValueError("EXTENSION_WINDOW_NON_POSITIVE_SIZE")
        if window.columns < 1 or window.rows < 1:
            raise ValueError("EXTENSION_WINDOW_INVALID_SPLIT")
        start_m = window.centre_m - window.width_m / 2.0
        end_m = window.centre_m + window.width_m / 2.0
        if start_m < 0.0 or end_m > length_m:
            raise ValueError("EXTENSION_WINDOW_OUTSIDE_WALL")
        if window.sill_m < 0.0 or window.sill_m + window.height_m > wall_height_m:
            raise ValueError("EXTENSION_WINDOW_OUTSIDE_HEIGHT")
        intervals.append((start_m, end_m))
    for door in spec.doors:
        start_m = door.centre_m - door.width_m / 2.0
        end_m = door.centre_m + door.width_m / 2.0
        if door.width_m <= 0.0 or door.height_m <= 0.0:
            raise ValueError("EXTENSION_DOOR_NON_POSITIVE_SIZE")
        if start_m < 0.0 or end_m > length_m:
            raise ValueError("EXTENSION_DOOR_OUTSIDE_WALL")
        if door.height_m > wall_height_m:
            raise ValueError("EXTENSION_DOOR_OUTSIDE_HEIGHT")
        intervals.append((start_m, end_m))
    for (_, end_m), (next_start_m, _) in zip(sorted(intervals), sorted(intervals)[1:]):
        if end_m > next_start_m:
            raise ValueError("EXTENSION_OVERLAPPING_APERTURES")


def _append_extension_wall(
    objects: list[SceneObject],
    spec: ExtensionWallSpec,
    *,
    x_m: float,
    y_m: float,
    length_m: float,
    along_x: bool,
    base_z_m: float,
    wall_height_m: float,
) -> None:
    """Compile an aperture-aware local extension wall and its split glazing."""
    _validate_extension_wall_spec(spec, length_m, wall_height_m)
    thickness_m = 0.24
    origin_m = (x_m if along_x else y_m) - length_m / 2.0
    outward_sign = 1.0 if along_x or spec.local_wall_id.endswith("right") else -1.0

    def add_member(
        identifier: str,
        lateral_m: float,
        z_m: float,
        width_m: float,
        height_m: float,
        material: MountingSurfaceMaterial,
        type: SceneObjectType,
        tags: tuple[str, ...],
        *,
        depth_m: float = thickness_m,
        outward_offset_m: float = 0.0,
    ) -> None:
        objects.append(
            _scene_object(
                identifier,
                type,
                InteractionRole.STATIC_COLLIDABLE,
                lateral_m if along_x else x_m + outward_sign * outward_offset_m,
                y_m + outward_sign * outward_offset_m if along_x else lateral_m,
                base_z_m + z_m,
                width_m if along_x else depth_m,
                depth_m if along_x else width_m,
                height_m,
                material,
                "property_owner",
                parent_id="rear.extension",
                tags=tags,
            )
        )

    levels = sorted(
        {
            0.0,
            wall_height_m,
            *(w.sill_m for w in spec.windows),
            *(w.sill_m + w.height_m for w in spec.windows),
            *(door.height_m for door in spec.doors),
        }
    )
    for wall_band, (low_m, high_m) in enumerate(zip(levels, levels[1:])):
        intervals = sorted(
            [
                (w.centre_m - w.width_m / 2.0, w.centre_m + w.width_m / 2.0)
                for w in spec.windows
                if w.sill_m <= low_m and w.sill_m + w.height_m >= high_m
            ]
            + [
                (door.centre_m - door.width_m / 2.0, door.centre_m + door.width_m / 2.0)
                for door in spec.doors
                if door.height_m >= high_m
            ]
        )
        cursor_m = 0.0
        for index, (start_m, end_m) in enumerate(intervals):
            if start_m > cursor_m:
                add_member(
                    f"rear.extension.wall.{spec.local_wall_id}.wall-band.{wall_band}.pier.{index}",
                    origin_m + (cursor_m + start_m) / 2.0,
                    (low_m + high_m) / 2.0,
                    start_m - cursor_m,
                    high_m - low_m,
                    MountingSurfaceMaterial.BRICK,
                    SceneObjectType.ELEVATION_WALL,
                    ("rear-extension", "structural-wall", spec.local_wall_id),
                )
            cursor_m = end_m
        if cursor_m < length_m:
            add_member(
                f"rear.extension.wall.{spec.local_wall_id}.wall-band.{wall_band}.pier.final",
                origin_m + (cursor_m + length_m) / 2.0,
                (low_m + high_m) / 2.0,
                length_m - cursor_m,
                high_m - low_m,
                MountingSurfaceMaterial.BRICK,
                SceneObjectType.ELEVATION_WALL,
                ("rear-extension", "structural-wall", spec.local_wall_id),
            )
    for index, window in enumerate(spec.windows, start=1):
        root = f"rear.extension.wall.{spec.local_wall_id}.window.{index}"
        centre_m = origin_m + window.centre_m
        frame_width_m = 0.10
        frame_depth_m = 0.08
        frame_setback_m = 0.06
        outer_face_m = thickness_m / 2.0
        frame_offset_m = outer_face_m - frame_setback_m - frame_depth_m / 2.0
        pane_depth_m = 0.035
        # The glass is seated inside the frame's own depth; placing it behind
        # the frame leaves a visible slot around the pane at every corner.
        pane_offset_m = frame_offset_m
        for side, direction in (("start", -1.0), ("end", 1.0)):
            add_member(
                f"{root}.frame.{side}",
                centre_m + direction * (window.width_m - frame_width_m) / 2.0,
                window.sill_m + window.height_m / 2.0,
                frame_width_m,
                window.height_m,
                MountingSurfaceMaterial.UPVC,
                SceneObjectType.WINDOW_FRAME,
                (
                    "rear-extension",
                    "window-frame",
                    "recessed-window-frame",
                    spec.local_wall_id,
                ),
                depth_m=frame_depth_m,
                outward_offset_m=frame_offset_m,
            )
        for edge, z_m in (
            ("bottom", window.sill_m + frame_width_m / 2.0),
            ("top", window.sill_m + window.height_m - frame_width_m / 2.0),
        ):
            add_member(
                f"{root}.frame.{edge}",
                centre_m,
                z_m,
                window.width_m,
                frame_width_m,
                MountingSurfaceMaterial.UPVC,
                SceneObjectType.WINDOW_FRAME,
                (
                    "rear-extension",
                    "window-frame",
                    "recessed-window-frame",
                    spec.local_wall_id,
                ),
                depth_m=frame_depth_m,
                outward_offset_m=frame_offset_m,
            )
        clear_width_m = window.width_m - 2.0 * frame_width_m
        clear_height_m = window.height_m - 2.0 * frame_width_m
        split_width_m = 0.075
        pane_width_m = (
            clear_width_m - split_width_m * (window.columns - 1)
        ) / window.columns
        pane_height_m = (
            clear_height_m - split_width_m * (window.rows - 1)
        ) / window.rows
        for column in range(1, window.columns):
            add_member(
                f"{root}.mullion.{column}",
                centre_m
                - clear_width_m / 2.0
                + column * (pane_width_m + split_width_m)
                - split_width_m / 2.0,
                window.sill_m + window.height_m / 2.0,
                split_width_m,
                clear_height_m,
                MountingSurfaceMaterial.UPVC,
                SceneObjectType.WINDOW_FRAME,
                (
                    "rear-extension",
                    "window-mullion",
                    "recessed-window-frame",
                    spec.local_wall_id,
                ),
                depth_m=frame_depth_m,
                outward_offset_m=frame_offset_m,
            )
        for row in range(1, window.rows):
            add_member(
                f"{root}.transom.{row}",
                centre_m,
                window.sill_m
                + frame_width_m
                + row * (pane_height_m + split_width_m)
                - split_width_m / 2.0,
                clear_width_m,
                split_width_m,
                MountingSurfaceMaterial.UPVC,
                SceneObjectType.WINDOW_FRAME,
                (
                    "rear-extension",
                    "window-transom",
                    "recessed-window-frame",
                    spec.local_wall_id,
                ),
                depth_m=frame_depth_m,
                outward_offset_m=frame_offset_m,
            )
        for column in range(window.columns):
            for row in range(window.rows):
                add_member(
                    f"{root}.pane.{row}.{column}",
                    centre_m
                    - clear_width_m / 2.0
                    + pane_width_m / 2.0
                    + column * (pane_width_m + split_width_m),
                    window.sill_m
                    + frame_width_m
                    + pane_height_m / 2.0
                    + row * (pane_height_m + split_width_m),
                    pane_width_m,
                    pane_height_m,
                    MountingSurfaceMaterial.GLASS,
                    SceneObjectType.PANE,
                    (
                        "rear-extension",
                        "cleanable",
                        "recessed-glazing",
                        "extension-glazing",
                    ),
                    depth_m=pane_depth_m,
                    outward_offset_m=pane_offset_m,
                )
        reveal_depth_m = frame_setback_m
        reveal_offset_m = outer_face_m - reveal_depth_m / 2.0
        for side, direction in (("start", -1.0), ("end", 1.0)):
            add_member(
                f"{root}.reveal.{side}",
                centre_m + direction * (window.width_m / 2.0 - 0.025),
                window.sill_m + window.height_m / 2.0,
                0.05,
                window.height_m,
                MountingSurfaceMaterial.RENDER,
                SceneObjectType.ELEVATION_WALL,
                ("rear-extension", "window-reveal", "recessed-opening"),
                depth_m=reveal_depth_m,
                outward_offset_m=reveal_offset_m,
            )
        add_member(
            f"{root}.sill",
            centre_m,
            window.sill_m - 0.055,
            window.width_m + 0.18,
            0.11,
            MountingSurfaceMaterial.STONE,
            SceneObjectType.WINDOW_SILL,
            ("rear-extension", "projecting-sill", spec.local_wall_id),
            depth_m=0.28,
            outward_offset_m=0.06,
        )
    for index, door in enumerate(spec.doors, start=1):
        _append_extension_door(
            add_member,
            spec,
            door,
            index=index,
            origin_m=origin_m,
            thickness_m=thickness_m,
        )


def _append_extension_door(
    add_member: Callable[..., None],
    spec: ExtensionWallSpec,
    door: ExtensionDoorSpec,
    *,
    index: int,
    origin_m: float,
    thickness_m: float,
) -> None:
    """Emit one framed, optionally glazed door inside a validated wall aperture."""
    root = f"rear.extension.wall.{spec.local_wall_id}.door.{index}"
    centre_m = origin_m + door.centre_m
    frame_width_m = 0.11
    for side, direction in (("start", -1.0), ("end", 1.0)):
        add_member(
            f"{root}.frame.{side}",
            centre_m + direction * (door.width_m - frame_width_m) / 2.0,
            door.height_m / 2.0,
            frame_width_m,
            door.height_m,
            MountingSurfaceMaterial.UPVC,
            SceneObjectType.WINDOW_FRAME,
            ("rear-extension", "door-frame", spec.local_wall_id),
            depth_m=0.12,
            outward_offset_m=0.04,
        )
    add_member(
        f"{root}.frame.top",
        centre_m,
        door.height_m - frame_width_m / 2.0,
        door.width_m,
        frame_width_m,
        MountingSurfaceMaterial.UPVC,
        SceneObjectType.WINDOW_FRAME,
        ("rear-extension", "door-frame", spec.local_wall_id),
        depth_m=0.12,
        outward_offset_m=0.04,
    )
    opening_panel_width_m = door.width_m - 2.0 * frame_width_m
    opening_panel_height_m = door.height_m - frame_width_m
    opening_panel_bottom_m = frame_width_m / 2.0
    # Solid parts and glazing share one opening-panel plane, so a glazing
    # rectangle is held by the panel around it instead of hanging ahead of the
    # door.
    panel_offset_m = -0.01
    if door.glazed:
        arrangement = extension_door_opening_panel_arrangement(door.arrangement)
        for opening_panel in arrangement.leaves:
            for part in arrangement.profile.parts:
                is_glazing = part.role == "glazing"
                part_suffix = opening_panel.part_suffix(part.suffix)
                add_member(
                    root if not part_suffix else f"{root}.{part_suffix}",
                    centre_m
                    + (
                        opening_panel.centre_u_fraction
                        + part.centre_u_fraction * opening_panel.width_fraction
                    )
                    * opening_panel_width_m,
                    opening_panel_bottom_m
                    + (part.bottom_v_fraction + part.height_fraction / 2.0)
                    * opening_panel_height_m,
                    part.width_fraction
                    * opening_panel.width_fraction
                    * opening_panel_width_m,
                    part.height_fraction * opening_panel_height_m,
                    part.material,
                    SceneObjectType.PANE
                    if is_glazing
                    else (
                        SceneObjectType.DOOR
                        if not part_suffix
                        else SceneObjectType.WINDOW_FRAME
                    ),
                    (
                        "rear-extension",
                        "door-glazing" if is_glazing else "door-opening-panel-member",
                        "non-target" if is_glazing else "protected-door-opening-panel",
                        f"door-profile:{arrangement.profile.profile_id}",
                        f"door-arrangement:{arrangement.arrangement_id}",
                        spec.local_wall_id,
                    ),
                    depth_m=0.025 if is_glazing else 0.08,
                    outward_offset_m=panel_offset_m + opening_panel.outward_offset_m,
                )
        if arrangement.arrangement_id == "sliding-patio":
            for track, outward_offset_m in (("inner", 0.005), ("outer", 0.075)):
                for edge, centre_z_m in (
                    ("bottom", opening_panel_bottom_m + 0.035),
                    ("top", opening_panel_bottom_m + opening_panel_height_m - 0.035),
                ):
                    add_member(
                        f"{root}.track.{track}.{edge}",
                        centre_m,
                        centre_z_m,
                        opening_panel_width_m,
                        0.035,
                        MountingSurfaceMaterial.UPVC,
                        SceneObjectType.WINDOW_FRAME,
                        (
                            "rear-extension",
                            "sliding-patio-track",
                            "protected-door-hardware",
                            spec.local_wall_id,
                        ),
                        depth_m=0.035,
                        outward_offset_m=outward_offset_m,
                    )
            _append_door_handle(
                add_member,
                root,
                centre_m + opening_panel_width_m * 0.055,
                door.height_m * 0.52,
                spec.local_wall_id,
                suffix="sliding",
                height_m=0.42,
            )
        elif arrangement.arrangement_id == "french-pair":
            for side, direction in (("west", -1.0), ("east", 1.0)):
                _append_door_handle(
                    add_member,
                    root,
                    centre_m + direction * opening_panel_width_m * 0.045,
                    door.height_m * 0.51,
                    spec.local_wall_id,
                    suffix=side,
                    height_m=0.26,
                )
    else:
        add_member(
            root,
            centre_m,
            door.height_m / 2.0,
            opening_panel_width_m,
            opening_panel_height_m,
            MountingSurfaceMaterial.TIMBER,
            SceneObjectType.DOOR,
            ("rear-extension", "garden-access", spec.local_wall_id),
            depth_m=0.08,
            outward_offset_m=-0.01,
        )
    add_member(
        f"{root}.threshold",
        centre_m,
        0.06,
        door.width_m + 0.2,
        0.12,
        MountingSurfaceMaterial.STONE,
        SceneObjectType.STEP,
        ("rear-extension", "door-threshold", spec.local_wall_id),
        depth_m=0.34,
        outward_offset_m=thickness_m / 2.0 + 0.1,
    )


def _append_door_handle(
    add_member: Callable[..., None],
    root: str,
    centre_m: float,
    centre_z_m: float,
    local_wall_id: str,
    *,
    suffix: str,
    height_m: float,
) -> None:
    """Add visible protected hardware without changing door operability."""
    add_member(
        f"{root}.handle.{suffix}",
        centre_m,
        centre_z_m,
        0.025,
        height_m,
        MountingSurfaceMaterial.METAL,
        SceneObjectType.WINDOW_FRAME,
        ("rear-extension", "door-handle", "protected-door-hardware", local_wall_id),
        depth_m=0.035,
        outward_offset_m=0.095,
    )


def _fallback_house_form(profile_id: str) -> str:
    if "bungalow" in profile_id:
        return "glazed-bungalow"
    if "semi" in profile_id:
        return "semi-detached"
    if "terrace" in profile_id or "raised-basement" in profile_id:
        return "terrace"
    return "detached"


def _translate_property_owner_scene_objects(
    objects: list[SceneObject], translation: Point2D
) -> list[SceneObject]:
    """Apply sampled house placement to neutral geometry the property owner owns."""
    translated: list[SceneObject] = []
    for item in objects:
        if item.owner != "property_owner" and not item.semantic_id.startswith("house."):
            translated.append(item)
            continue
        geometry = item.geometry.model_copy(
            update={
                "center_x_m": item.geometry.center_x_m + translation.x_m,
                "center_y_m": item.geometry.center_y_m + translation.y_m,
            }
        )
        translated.append(item.model_copy(update={"geometry": geometry}))
    return translated
