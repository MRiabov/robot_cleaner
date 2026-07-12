"""Deterministic architectural shell grammar for active residential properties.

The geometry here is simulator-neutral and deliberately precedes decorative
assets.  Every wall, roof, frame, sill, pane and bay is a semantic object with
metric dimensions.  Genesis receives these objects only through its adapter.
"""

from dataclasses import dataclass
from random import Random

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
    has_bay: bool = False
    has_porch: bool = False
    has_raised_entry: bool = False
    has_rear_conservatory: bool = False


def build_house_shell(profile_id: str, seed: int) -> tuple[SceneObject, ...]:
    """Return the stable, metric customer-house shell selected by a profile.

    Variations affect actual dimensions and component topology.  They do not
    merely change coverage tags or material colours.
    """
    profile = _shell_profile(profile_id, seed)
    return _build(profile)


def _shell_profile(profile_id: str, seed: int) -> HouseShellProfile:
    """Choose a constrained profile family with small deterministic variation."""
    random = Random(f"architecture:{profile_id}:{seed}")
    width_offset = random.choice((-0.2, 0.0, 0.2))
    if profile_id.startswith("dublin-"):
        return HouseShellProfile(
            width_m=9.8 + width_offset,
            depth_m=5.4,
            floor_z_m=0.65 if "raised-basement" in profile_id else 0.1,
            eaves_z_m=5.75,
            roof_pitch_deg=34.0,
            front_y_m=7.8,
            has_bay=("bay" in profile_id or "mixed-lawn" in profile_id),
            has_porch="zero-setback" in profile_id,
            has_raised_entry="raised-basement" in profile_id,
        )
    if profile_id.startswith("tralee-"):
        bungalow = "multi-glazed" in profile_id or "hedge-pedestrian" in profile_id
        return HouseShellProfile(
            width_m=(10.8 if bungalow else 9.6) + width_offset,
            depth_m=5.5,
            floor_z_m=0.1,
            eaves_z_m=3.35 if bungalow else 5.45,
            roof_pitch_deg=31.0,
            front_y_m=7.7,
            has_bay="car-occluded" in profile_id,
            has_porch="wide-gated" in profile_id,
            has_rear_conservatory="multi-glazed" in profile_id,
        )
    return HouseShellProfile(
        width_m=10.0 + width_offset,
        depth_m=5.4,
        floor_z_m=0.1,
        eaves_z_m=5.5,
        roof_pitch_deg=33.0,
        front_y_m=7.8,
        has_bay="split-level" in profile_id,
        has_porch="reverse-only" in profile_id,
        has_rear_conservatory="conservatory" in profile_id,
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
    wall_height_m = profile.eaves_z_m - profile.floor_z_m
    wall_centre_z_m = profile.floor_z_m + wall_height_m / 2.0

    # The main semantic object is the rear structural wall.  Front-wall geometry
    # is emitted as individual components so panes are genuine apertures.
    add(
        _object(
            "house.main",
            SceneObjectKind.HOUSE,
            centre_x_m,
            rear_y_m - wall_thickness_m / 2.0,
            wall_centre_z_m,
            profile.width_m,
            wall_thickness_m,
            wall_height_m,
            SurfaceMaterial.BRICK,
            tags=("customer-building", "rear-wall"),
        )
    )
    for side, x_m in (("west", left_x_m), ("east", right_x_m)):
        add(
            _object(
                f"house.wall.{side}",
                SceneObjectKind.FACADE,
                x_m,
                profile.front_y_m + profile.depth_m / 2.0,
                wall_centre_z_m,
                wall_thickness_m,
                profile.depth_m,
                wall_height_m,
                SurfaceMaterial.BRICK,
                parent_id="house.main",
                tags=("structural-wall", side),
            )
        )
    add(
        _object(
            "house.floor.ground",
            SceneObjectKind.HOUSE,
            centre_x_m,
            profile.front_y_m + profile.depth_m / 2.0,
            profile.floor_z_m - 0.1,
            profile.width_m,
            profile.depth_m,
            0.2,
            SurfaceMaterial.CONCRETE,
            parent_id="house.main",
            tags=("structural-floor",),
        )
    )

    openings = _front_openings(profile, centre_x_m)
    _add_front_aperture_wall(
        objects,
        profile,
        left_x_m,
        right_x_m,
        openings,
        wall_thickness_m,
    )
    for opening in openings:
        _add_opening_geometry(objects, profile, opening, wall_thickness_m)

    _add_gable_roof(objects, profile, centre_x_m)
    if profile.has_raised_entry:
        _add_entry_steps(objects, profile, centre_x_m)
    if profile.has_porch:
        _add_porch(objects, profile, centre_x_m)
    if profile.has_bay:
        _add_box_bay(objects, profile, centre_x_m)
    if profile.has_rear_conservatory:
        _add_rear_conservatory(objects, profile, centre_x_m)
    return tuple(objects)


@dataclass(frozen=True)
class _Opening:
    semantic_stem: str
    centre_x_m: float
    width_m: float
    bottom_z_m: float
    height_m: float
    is_door: bool = False
    reachable: bool | None = None


def _front_openings(
    profile: HouseShellProfile, centre_x_m: float
) -> tuple[_Opening, ...]:
    """Define front apertures in facade-local metric coordinates."""
    sill_z_m = profile.floor_z_m + (0.65 if profile.has_raised_entry else 0.9)
    pane_height_m = 1.65 if profile.eaves_z_m > 4.0 else 1.45
    return (
        _Opening(
            "house.window.front.left",
            centre_x_m - profile.width_m * 0.28,
            2.05,
            sill_z_m,
            pane_height_m,
            reachable=True,
        ),
        _Opening(
            "house.door.front",
            centre_x_m - 0.25,
            1.05,
            profile.floor_z_m,
            2.1,
            is_door=True,
        ),
        _Opening(
            "house.window.front.right",
            centre_x_m + profile.width_m * 0.29,
            2.15,
            sill_z_m + 0.15,
            pane_height_m,
            reachable=False,
        ),
    )


def _add_front_aperture_wall(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    left_x_m: float,
    right_x_m: float,
    openings: tuple[_Opening, ...],
    wall_thickness_m: float,
) -> None:
    """Fill every front-facade area except declared rectangular apertures."""
    front_wall_y_m = profile.front_y_m + wall_thickness_m / 2.0
    ordered = tuple(sorted(openings, key=lambda item: item.centre_x_m))
    cursor_x_m = left_x_m
    for index, opening in enumerate(ordered):
        opening_left_m = opening.centre_x_m - opening.width_m / 2.0
        _add_facade_block(
            objects,
            f"house.facade.front.pier.{index}",
            (cursor_x_m + opening_left_m) / 2.0,
            front_wall_y_m,
            profile.floor_z_m,
            profile.eaves_z_m,
            opening_left_m - cursor_x_m,
            wall_thickness_m,
        )
        if opening.bottom_z_m > profile.floor_z_m:
            _add_facade_block(
                objects,
                f"{opening.semantic_stem}.spandrel",
                opening.centre_x_m,
                front_wall_y_m,
                profile.floor_z_m,
                opening.bottom_z_m,
                opening.width_m,
                wall_thickness_m,
            )
        top_z_m = opening.bottom_z_m + opening.height_m
        _add_facade_block(
            objects,
            f"{opening.semantic_stem}.lintel",
            opening.centre_x_m,
            front_wall_y_m,
            top_z_m,
            profile.eaves_z_m,
            opening.width_m,
            wall_thickness_m,
        )
        cursor_x_m = opening.centre_x_m + opening.width_m / 2.0
    _add_facade_block(
        objects,
        "house.facade.front.pier.final",
        (cursor_x_m + right_x_m) / 2.0,
        front_wall_y_m,
        profile.floor_z_m,
        profile.eaves_z_m,
        right_x_m - cursor_x_m,
        wall_thickness_m,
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
            tags=("front-facade", "structural-wall"),
        )
    )


def _add_opening_geometry(
    objects: list[SceneObject],
    profile: HouseShellProfile,
    opening: _Opening,
    wall_thickness_m: float,
) -> None:
    """Add a separate pane/door, frame and sill inside an aperture."""
    front_y_m = profile.front_y_m - 0.025
    if opening.is_door:
        objects.append(
            _object(
                opening.semantic_stem,
                SceneObjectKind.DOOR,
                opening.centre_x_m,
                front_y_m,
                opening.bottom_z_m + opening.height_m / 2.0,
                opening.width_m - 0.08,
                0.08,
                opening.height_m - 0.08,
                SurfaceMaterial.TIMBER,
                parent_id="house.main",
                tags=("front-door",),
            )
        )
        return

    frame_width_m = 0.11
    pane_width_m = opening.width_m - 2.0 * frame_width_m
    pane_height_m = opening.height_m - 2.0 * frame_width_m
    pane_id = f"{opening.semantic_stem}.pane"
    objects.append(
        _object(
            pane_id,
            SceneObjectKind.PANE,
            opening.centre_x_m,
            front_y_m - 0.02,
            opening.bottom_z_m + opening.height_m / 2.0,
            pane_width_m,
            0.035,
            pane_height_m,
            SurfaceMaterial.GLASS,
            parent_id="house.main",
            reachable=opening.reachable,
            tags=("cleanable", "front-glazing"),
        )
    )
    frame_y_m = front_y_m - 0.07
    for side, x_m in (
        ("west", opening.centre_x_m - opening.width_m / 2.0 + frame_width_m / 2.0),
        ("east", opening.centre_x_m + opening.width_m / 2.0 - frame_width_m / 2.0),
    ):
        objects.append(
            _object(
                f"{opening.semantic_stem}.frame.{side}",
                SceneObjectKind.WINDOW_FRAME,
                x_m,
                frame_y_m,
                opening.bottom_z_m + opening.height_m / 2.0,
                frame_width_m,
                0.1,
                opening.height_m,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("window-frame",),
            )
        )
    for edge, z_m in (
        ("bottom", opening.bottom_z_m + frame_width_m / 2.0),
        ("top", opening.bottom_z_m + opening.height_m - frame_width_m / 2.0),
    ):
        objects.append(
            _object(
                f"{opening.semantic_stem}.frame.{edge}",
                SceneObjectKind.WINDOW_FRAME,
                opening.centre_x_m,
                frame_y_m,
                z_m,
                opening.width_m,
                0.1,
                frame_width_m,
                SurfaceMaterial.UPVC,
                parent_id="house.main",
                protected=True,
                tags=("window-frame",),
            )
        )
    objects.append(
        _object(
            f"{opening.semantic_stem}.sill",
            SceneObjectKind.WINDOW_SILL,
            opening.centre_x_m,
            profile.front_y_m - 0.16,
            opening.bottom_z_m - 0.055,
            opening.width_m + 0.18,
            0.32,
            0.11,
            SurfaceMaterial.STONE,
            parent_id="house.main",
            protected=True,
            tags=("projecting-sill",),
        )
    )


def _add_gable_roof(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Create two collidable pitched roof planes with a real slope transform."""
    roof_thickness_m = 0.16
    half_width_m = profile.width_m / 2.0
    pitch_rise_m = half_width_m * 0.55
    roof_z_m = profile.eaves_z_m + pitch_rise_m / 2.0
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            _object(
                f"house.roof.{side}",
                SceneObjectKind.ROOF,
                centre_x_m + direction * half_width_m / 4.0,
                profile.front_y_m + profile.depth_m / 2.0,
                roof_z_m,
                half_width_m + 0.32,
                profile.depth_m + 0.5,
                roof_thickness_m,
                SurfaceMaterial.SLATE,
                parent_id="house.main",
                pitch_deg=direction * profile.roof_pitch_deg,
                tags=("pitched-roof", side),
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
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add a shallow porch canopy and columns that can occlude an approach."""
    objects.extend(
        (
            _object(
                "house.porch.canopy",
                SceneObjectKind.PORCH,
                centre_x_m - 0.25,
                profile.front_y_m - 0.55,
                profile.floor_z_m + 2.35,
                2.0,
                1.1,
                0.14,
                SurfaceMaterial.SLATE,
                parent_id="house.main",
                tags=("porch-canopy",),
            ),
            _object(
                "house.porch.column.west",
                SceneObjectKind.PORCH,
                centre_x_m - 1.08,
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
                centre_x_m + 0.58,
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
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Model a projecting box bay with separate front and angled side glazing."""
    bay_x_m = centre_x_m + profile.width_m * 0.29
    bay_y_m = profile.front_y_m - 0.62
    bottom_z_m = profile.floor_z_m + 0.85
    objects.extend(
        (
            _object(
                "house.bay.foundation",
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
                "house.bay.front.pane",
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
                tags=("cleanable", "bay-front"),
            ),
        )
    )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            _object(
                f"house.bay.side.{side}",
                SceneObjectKind.FACADE,
                bay_x_m + direction * 1.05,
                bay_y_m + 0.38,
                bottom_z_m + 0.82,
                0.18,
                1.05,
                1.65,
                SurfaceMaterial.RENDER,
                parent_id="house.main",
                yaw_deg=direction * 32.0,
                tags=("box-bay", "angled-side"),
            )
        )


def _add_rear_conservatory(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add a multi-pane rear glazed extension with independent pane semantics."""
    rear_y_m = profile.front_y_m + profile.depth_m + 0.9
    for index, offset_x_m in enumerate((-1.0, 0.0, 1.0), start=1):
        objects.append(
            _object(
                f"house.conservatory.rear.pane.{index}",
                SceneObjectKind.PANE,
                centre_x_m + offset_x_m,
                rear_y_m,
                1.35,
                0.85,
                0.035,
                2.3,
                SurfaceMaterial.GLASS,
                parent_id="house.main",
                reachable=False,
                tags=("conservatory", "non-target", "rear-glazing"),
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
) -> SceneObject:
    """Create one static, customer-owned architectural scene object."""
    return SceneObject(
        semantic_id=semantic_id,
        kind=kind,
        interaction_role=InteractionRole.STATIC_COLLIDABLE,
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
        owner="customer",
        parent_id=parent_id,
        protected=protected,
        reachable=reachable,
        tags=tags,
    )
