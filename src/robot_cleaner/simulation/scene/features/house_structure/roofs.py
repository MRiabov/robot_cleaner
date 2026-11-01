"""Roof, fascia, chimney, and supported glazing geometry."""

from math import cos, pi, radians, sin, tan

from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.models import (
    GablePrismGeometry,
    HipRoofGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    HouseShellProfile,
    _chimney_roof_contact_z_m,
    _eaves_world_frame_z_m,
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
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
        roof_z_m = _eaves_world_frame_z_m(profile) + roof_thickness_m / 2.0
        objects.append(
            _scene_object(
                "house.roof.west",
                SceneObjectType.ROOF,
                centre_x_m,
                profile.front_y_m + profile.depth_m / 2.0,
                roof_z_m,
                profile.width_m + 2.0 * roof_overhang_m,
                profile.depth_m + 2.0 * roof_overhang_m,
                roof_thickness_m,
                MountingSurfaceMaterial.SLATE,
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
            _scene_object(
                f"house.roof.fascia.{side}",
                SceneObjectType.ROOF_FASCIA,
                x_m,
                y_m,
                roof_z_m,
                size_x_m,
                size_y_m,
                fascia_height_m,
                MountingSurfaceMaterial.METAL,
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
            scene_object_type=SceneObjectType.PANE,
            interaction_role=InteractionRole.STATIC_COLLIDABLE,
            geometry=GablePrismGeometry(
                center_x_m=centre_x_m,
                center_y_m=profile.front_y_m - 0.03,
                center_z_m=_eaves_world_frame_z_m(profile) + rise_m * 0.28,
                size_x_m=min(1.6, profile.width_m * 0.24),
                size_y_m=0.04,
                size_z_m=rise_m * 0.55,
                pitch_deg=profile.roof_pitch_deg,
            ),
            material=MountingSurfaceMaterial.GLASS,
            owner="property_owner",
            parent_id="house.main",
            reachable=False,
            tags=("gable-glazing", "triangular-pane", "complex-glazing", "non-target"),
        )
    )


def _add_supported_glazing_forms(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Add bounded exact-outline panes and their physical picture surrounds.

    These are mounted just proud of the front elevation so their silhouette is
    visible to both USD and the backend.  Every outline stays non-target until the
    cleaning policy has an exact supported local outline implementation.
    """
    plane_y_m = profile.front_y_m - 0.05
    base_z_m = profile.entrance_floor_z_m + 1.45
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
            min(base_z_m + 2.05, _eaves_world_frame_z_m(profile) - 0.5),
            _ellipse_outline(0.48, 0.30),
        ),
        (
            "trapezoid",
            centre_x_m + profile.width_m * 0.09,
            min(base_z_m + 2.05, _eaves_world_frame_z_m(profile) - 0.5),
            ((-0.52, -0.34), (0.52, -0.34), (0.34, 0.34), (-0.34, 0.34)),
        ),
    )
    for form, x_m, z_m, outline in forms:
        prefix = f"house.window.complex.{form}"
        objects.append(
            SceneObject(
                semantic_id=f"{prefix}.pane",
                scene_object_type=SceneObjectType.PANE,
                interaction_role=InteractionRole.STATIC_COLLIDABLE,
                geometry=PolygonPaneGeometry(
                    center_x_m=x_m,
                    center_y_m=plane_y_m,
                    center_z_m=z_m,
                    vertices_xz_m=outline,
                    thickness_m=0.035,
                ),
                material=MountingSurfaceMaterial.GLASS,
                owner="property_owner",
                parent_id="house.main",
                reachable=False,
                tags=(
                    "complex-glazing",
                    f"{form}-pane",
                    "exact-outline",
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
    """Return a repeatable 12-sided counter-clockwise ellipse approximation."""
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
            _scene_object(
                f"{prefix}.frame.surround.{side}",
                SceneObjectType.WINDOW_FRAME,
                member_x_m,
                y_m - 0.035,
                member_z_m,
                size_x_m,
                0.10,
                size_z_m,
                MountingSurfaceMaterial.UPVC,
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
    ridge_z_m = _eaves_world_frame_z_m(profile) + rise_m
    objects.append(
        SceneObject(
            semantic_id="house.roof.west",
            scene_object_type=SceneObjectType.ROOF,
            interaction_role=InteractionRole.STATIC_COLLIDABLE,
            geometry=HipRoofGeometry(
                center_x_m=centre_x_m,
                center_y_m=profile.front_y_m + profile.depth_m / 2.0,
                center_z_m=(_eaves_world_frame_z_m(profile) + ridge_z_m) / 2.0,
                size_x_m=profile.width_m + 0.4,
                size_y_m=profile.depth_m + 0.4,
                size_z_m=rise_m,
            ),
            material=MountingSurfaceMaterial.SLATE,
            owner="property_owner",
            parent_id="house.main",
            protected=True,
            tags=("hipped-roof", "watertight-hip-mesh"),
        )
    )
    objects.append(
        _scene_object(
            "house.roof.ridge",
            SceneObjectType.ROOF_RIDGE,
            centre_x_m,
            profile.front_y_m + profile.depth_m / 2.0,
            ridge_z_m,
            0.22,
            min(profile.width_m, profile.depth_m) * 0.28,
            0.18,
            MountingSurfaceMaterial.METAL,
            parent_id="house.main",
            protected=True,
            tags=("hip-ridge",),
        )
    )


def _add_gable_roof(
    objects: list[SceneObject], profile: HouseShellProfile, centre_x_m: float
) -> None:
    """Create a closed gable roof with planes, ridge, fascia and soffit.

    The roof planes shed the weather and provide the collision envelope. Ridge,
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
    eaves_z_m = _eaves_world_frame_z_m(profile)
    outer_eave_z_m = eaves_z_m - overhang_x_m * tan(pitch_rad)
    slope_length_m = outer_run_m / cos(pitch_rad)
    roof_z_m = (
        outer_eave_z_m + eaves_z_m + wall_rise_m
    ) / 2.0 + roof_thickness_m * cos(pitch_rad) / 2.0
    for side, direction in (("west", -1.0), ("east", 1.0)):
        objects.append(
            _scene_object(
                f"house.roof.{side}",
                SceneObjectType.ROOF,
                centre_x_m + direction * outer_run_m / 2.0,
                profile.front_y_m + profile.depth_m / 2.0,
                roof_z_m,
                slope_length_m,
                profile.depth_m + 2.0 * overhang_y_m,
                roof_thickness_m,
                MountingSurfaceMaterial.SLATE,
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
                scene_object_type=SceneObjectType.GABLE,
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
                material=profile.elevation_material,
                owner="property_owner",
                parent_id="house.main",
                protected=True,
                tags=("gable", "watertight-gable-prism", end),
            )
        )
    objects.append(
        _scene_object(
            "house.roof.ridge",
            SceneObjectType.ROOF_RIDGE,
            centre_x_m,
            profile.front_y_m + profile.depth_m / 2.0,
            eaves_z_m + wall_rise_m + roof_thickness_m * cos(pitch_rad),
            0.18,
            profile.depth_m + 2.0 * overhang_y_m + 0.08,
            0.18,
            MountingSurfaceMaterial.METAL,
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
                _scene_object(
                    f"house.roof.fascia.{end}.{side}",
                    SceneObjectType.ROOF_FASCIA,
                    centre_x_m + direction * outer_run_m / 2.0,
                    y_m,
                    roof_z_m,
                    slope_length_m + 0.04,
                    0.12,
                    0.22,
                    MountingSurfaceMaterial.TIMBER,
                    parent_id="house.main",
                    protected=True,
                    pitch_deg=direction * profile.roof_pitch_deg,
                    tags=("roof-fascia", end, side),
                )
            )
        objects.append(
            _scene_object(
                f"house.roof.soffit.{end}",
                SceneObjectType.ROOF_SOFFIT,
                centre_x_m,
                y_m,
                eaves_z_m - 0.06,
                profile.width_m + 2.0 * overhang_x_m,
                0.28,
                0.12,
                MountingSurfaceMaterial.RENDER,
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
            _scene_object(
                "house.gutter.front",
                SceneObjectType.GUTTER,
                centre_x_m,
                profile.front_y_m - 0.15,
                _eaves_world_frame_z_m(profile) - 0.08,
                profile.width_m + 0.45,
                0.12,
                0.12,
                MountingSurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "front-eaves"),
            ),
            _scene_object(
                "house.gutter.rear",
                SceneObjectType.GUTTER,
                centre_x_m,
                rear_y_m + 0.15,
                _eaves_world_frame_z_m(profile) - 0.08,
                profile.width_m + 0.45,
                0.12,
                0.12,
                MountingSurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "rear-eaves"),
            ),
            _scene_object(
                "house.downpipe.front.west",
                SceneObjectType.DOWNPIPE,
                left_x_m + 0.18,
                profile.front_y_m - 0.17,
                profile.base_floor_z_m + profile.wall_height_m / 2.0,
                0.12,
                0.12,
                profile.wall_height_m,
                MountingSurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "projecting-front-elevation-fixture"),
            ),
            _scene_object(
                "house.downpipe.front.east",
                SceneObjectType.DOWNPIPE,
                centre_x_m + (centre_x_m - left_x_m) - 0.18,
                profile.front_y_m - 0.17,
                profile.base_floor_z_m + profile.wall_height_m / 2.0,
                0.12,
                0.12,
                profile.wall_height_m,
                MountingSurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "projecting-front-elevation-fixture"),
            ),
            _scene_object(
                "house.downpipe.rear.west",
                SceneObjectType.DOWNPIPE,
                left_x_m + 0.18,
                rear_y_m + 0.17,
                profile.base_floor_z_m + profile.wall_height_m / 2.0,
                0.12,
                0.12,
                profile.wall_height_m,
                MountingSurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "rear-elevation-fixture"),
            ),
            _scene_object(
                "house.downpipe.rear.east",
                SceneObjectType.DOWNPIPE,
                centre_x_m + (centre_x_m - left_x_m) - 0.18,
                rear_y_m + 0.17,
                profile.base_floor_z_m + profile.wall_height_m / 2.0,
                0.12,
                0.12,
                profile.wall_height_m,
                MountingSurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("drainage", "rear-elevation-fixture"),
            ),
        )
    )
    chimney_base_z_m = _chimney_roof_contact_z_m(profile) - 0.18
    objects.append(
        _scene_object(
            "house.chimney.main",
            SceneObjectType.CHIMNEY,
            centre_x_m - profile.width_m * 0.17,
            profile.front_y_m + profile.depth_m * 0.58,
            chimney_base_z_m + 1.55 / 2.0,
            0.72,
            0.72,
            1.55,
            MountingSurfaceMaterial.BRICK,
            parent_id="house.main",
            protected=True,
            tags=("chimney", "roof-penetration"),
        )
    )
    objects.append(
        _scene_object(
            "house.chimney.main.pot",
            SceneObjectType.CHIMNEY,
            centre_x_m - profile.width_m * 0.17,
            profile.front_y_m + profile.depth_m * 0.58,
            chimney_base_z_m + 1.55 + 0.5 / 2.0,
            0.46,
            0.46,
            0.5,
            MountingSurfaceMaterial.METAL,
            parent_id="house.chimney.main",
            protected=True,
            tags=("chimney", "chimney-pot"),
        )
    )
