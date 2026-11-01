"""Frontage access and terrain-support policy helpers."""

from math import cos, radians, sin, tan

from robot_cleaner.shared.geometry.primitives.primitives import Point2D
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.terrain.models import (
    ResidentialTerrainProfile,
)
from robot_cleaner.simulation.scene.infrastructure.construction.objects import (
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


def _moderate_grade_access_geometry(
    entrance_path: SceneObject,
    *,
    drive: SceneObject,
) -> list[SceneObject]:
    """Add discrete steps before the final level entrance-path landing."""
    result: list[SceneObject] = []
    # Match the top face endpoint used by O1 joint checks. A rolled drive's
    # AABB includes its thickness and therefore is not its physical route end.
    if not isinstance(drive.geometry, BoxGeometry):
        raise ValueError("O1_MODERATE_GRADE_DRIVE_NOT_BOX")
    drive_geometry = drive.geometry
    drive_end_y_m = drive_geometry.center_y_m + drive_geometry.size_y_m / 2.0 * cos(
        radians(drive_geometry.roll_deg)
    )
    landing_start_y_m = entrance_path.geometry.world_frame_bounds.minimum.y_m
    available_step_run_m = landing_start_y_m - drive_end_y_m
    if available_step_run_m <= 0.0:
        raise ValueError("O1_MODERATE_GRADE_NON_POSITIVE_STEP_RUN")
    # Ground-floor and raised-basement forms place the same visible entrance
    # landing at different physical offsets.  Four treads are appropriate only
    # when the available join is long enough; forcing four made a valid
    # ground-floor form fail compilation after the grade path had already
    # aligned its real support slab.  Keep the normal 0.08 m minimum tread run
    # and use fewer actual treads for the shorter, shallow transition.
    step_count = min(4, max(1, int(available_step_run_m / 0.08)))
    step_run_m = available_step_run_m / step_count
    if step_run_m < 0.08:
        raise ValueError("O1_MODERATE_GRADE_INSUFFICIENT_STEP_RUN")
    # The preceding drive is already on the native grade.  The former
    # implementation used the complete house-pad elevation here, which put
    # every thin step *inside* the last section of that slope.  Interpolate
    # from the actual end face of the compiled drive to the landing's walking
    # ground instead: each tread remains visible above its immediate approach
    # and the final riser lands exactly on the landing.
    drive_end_top_z_m = _box_walking_ground_z_m(drive_geometry, drive_end_y_m)
    landing_top_z_m = entrance_path.geometry.world_frame_bounds.maximum.z_m
    first_y_m = drive_end_y_m + step_run_m / 2.0
    step_top_z_ms = tuple(
        drive_end_top_z_m
        + (landing_top_z_m - drive_end_top_z_m) * (index + 1) / (step_count + 1)
        for index in range(step_count)
    )
    support_floor_z_m = min(
        entrance_path.geometry.world_frame_bounds.minimum.z_m,
        *(step_top_z_m - 0.12 for step_top_z_m in step_top_z_ms),
    )
    for index, step_top_z_m in enumerate(step_top_z_ms):
        step_lower_z_m = step_top_z_m - 0.12
        step_y_m = first_y_m + index * step_run_m
        result.append(
            _scene_object(
                f"job_site.grade.entrance-step.{index + 1}",
                SceneObjectType.PATH,
                InteractionRole.STATIC_COLLIDABLE,
                entrance_path.geometry.center_x_m,
                step_y_m,
                step_top_z_m - 0.06,
                entrance_path.geometry.size_x_m,
                step_run_m,
                0.12,
                MountingSurfaceMaterial.STONE,
                "property_owner",
                tags=("frontage-grade", "step", "12-degree"),
            )
        )
        support_height_m = step_lower_z_m - support_floor_z_m
        if support_height_m > 0.005:
            result.append(
                _scene_object(
                    f"job_site.grade.entrance-step-support.{index + 1}",
                    SceneObjectType.WALL,
                    InteractionRole.STATIC_COLLIDABLE,
                    entrance_path.geometry.center_x_m,
                    step_y_m,
                    support_floor_z_m + support_height_m / 2.0,
                    entrance_path.geometry.size_x_m,
                    step_run_m,
                    support_height_m,
                    MountingSurfaceMaterial.STONE,
                    "property_owner",
                    tags=("frontage-grade", "step-support", "12-degree"),
                )
            )
    return result


def _box_walking_ground_z_m(geometry: BoxGeometry, y_m: float) -> float:
    """Return a rolled hardscape slab's physical top face at world frame Y.

    An axis-aligned bound's maximum Z is only the approach endpoint for a
    positive roll.  Downhill grades reverse that relationship, so using it for
    access steps creates a visible flying first tread.
    """
    roll_rad = radians(geometry.roll_deg)
    projected_half_run_m = geometry.size_y_m * cos(roll_rad) / 2.0
    if not (
        geometry.center_y_m - projected_half_run_m - 1e-9
        <= y_m
        <= geometry.center_y_m + projected_half_run_m + 1e-9
    ):
        raise ValueError("O1_HARDSCAPE_WALKING_GROUND_OUTSIDE_SLAB")
    return (
        geometry.center_z_m
        + (y_m - geometry.center_y_m) * tan(roll_rad)
        + geometry.size_z_m / (2.0 * cos(roll_rad))
    )


def _steep_grade_access_geometry(
    drive: SceneObject,
    entrance_path: SceneObject,
    *,
    foundation: SceneObject,
    ground_base_z_m: float,
    pad_rise_m: float,
) -> list[SceneObject]:
    """Create explicit 30° treads, terraces, and retaining faces."""
    start_y_m = drive.geometry.world_frame_bounds.maximum.y_m
    end_y_m = entrance_path.geometry.world_frame_bounds.minimum.y_m
    run_m = end_y_m - start_y_m
    if run_m <= 0.0:
        raise ValueError("O1_STEEP_GRADE_NO_TRANSITION_RUN")
    centre_x_m = entrance_path.geometry.center_x_m
    total_rise_m = pad_rise_m - ground_base_z_m
    # Keep residential risers below 0.16 m for either an uphill or downhill
    # frontage. The sign controls the direction of travel; the structural
    # height of every tread is measured from the lower of the two datums.
    step_count = max(1, round(abs(total_rise_m) / 0.15))
    step_run_m = run_m / step_count
    lower_datum_z_m = min(ground_base_z_m, pad_rise_m)
    result: list[SceneObject] = []
    for index in range(step_count):
        top_elevation_m = ground_base_z_m + total_rise_m * (index + 1) / step_count
        # The final downhill tread terminates exactly at the lower pad. Keep a
        # thin, explicit finished tread there rather than constructing a
        # zero-height box or leaving an unmodelled final step.
        height_m = max(top_elevation_m - lower_datum_z_m, 0.04)
        result.append(
            _scene_object(
                f"job_site.grade.stair.{index + 1}",
                SceneObjectType.PATH,
                InteractionRole.STATIC_COLLIDABLE,
                centre_x_m,
                start_y_m + (index + 0.5) * step_run_m,
                lower_datum_z_m + height_m / 2.0,
                entrance_path.geometry.size_x_m,
                step_run_m,
                height_m,
                MountingSurfaceMaterial.STONE,
                "property_owner",
                tags=("frontage-grade", "stair", "30-degree", "non-drivable"),
            )
        )
    terrace_width_m = 3.5
    previous_terrace_top_z_m = ground_base_z_m
    for index, fraction in enumerate((1 / 3, 2 / 3), start=1):
        terrace_y_m = start_y_m + run_m * fraction
        terrace_top_z_m = ground_base_z_m + (pad_rise_m - ground_base_z_m) * fraction
        terrace_height_m = terrace_top_z_m - lower_datum_z_m
        retaining_height_m = abs(terrace_top_z_m - previous_terrace_top_z_m)
        for side, x_offset_m in (("west", -2.9), ("east", 2.9)):
            result.append(
                _scene_object(
                    f"job_site.grade.terrace.{index}.{side}",
                    SceneObjectType.PATIO,
                    InteractionRole.STATIC_COLLIDABLE,
                    centre_x_m + x_offset_m,
                    terrace_y_m,
                    lower_datum_z_m + terrace_height_m / 2.0,
                    terrace_width_m,
                    1.1,
                    terrace_height_m,
                    MountingSurfaceMaterial.PAVING,
                    "property_owner",
                    tags=("frontage-grade", "terrace", "30-degree"),
                )
            )
            result.append(
                _scene_object(
                    f"job_site.grade.retaining-wall.{index}.{side}",
                    SceneObjectType.WALL,
                    InteractionRole.STATIC_COLLIDABLE,
                    centre_x_m + x_offset_m,
                    terrace_y_m - 0.46,
                    min(previous_terrace_top_z_m, terrace_top_z_m)
                    + retaining_height_m / 2.0,
                    terrace_width_m,
                    0.18,
                    max(retaining_height_m, 0.28),
                    MountingSurfaceMaterial.STONE,
                    "property_owner",
                    tags=("frontage-grade", "retaining", "30-degree"),
                )
            )
        previous_terrace_top_z_m = terrace_top_z_m
    # The terrain deliberately remains level below the steep structural climb.
    # Stairs and terraces therefore carry their own mass down to that datum.
    # For a downhill frontage the house pad is the lower datum and the native
    # upper pad directly supports the entrance path. There is no suspended
    # volume to retain beneath it, so adding an uphill-style plinth would be a
    # duplicate, floating assembly.
    if total_rise_m < 0.0:
        return result
    # The final path used to remain a thin slab at the house pad, visibly
    # floating above the last stair and lower terrain.  Keep the path itself
    # readable as paving, but give it an explicit named plinth that is grounded
    # at the same datum as the stair and terrace supports.
    path_bounds = entrance_path.geometry.world_frame_bounds
    support_top_z_m = path_bounds.minimum.z_m
    support_height_m = support_top_z_m - ground_base_z_m
    if support_height_m <= 0.0:
        raise ValueError("O1_STEEP_GRADE_INVALID_ENTRANCE_PATH_SUPPORT")
    result.append(
        _scene_object(
            "job_site.grade.entrance-path-support",
            SceneObjectType.WALL,
            InteractionRole.STATIC_COLLIDABLE,
            entrance_path.geometry.center_x_m,
            entrance_path.geometry.center_y_m,
            ground_base_z_m + support_height_m / 2.0,
            entrance_path.geometry.size_x_m,
            entrance_path.geometry.size_y_m,
            support_height_m,
            MountingSurfaceMaterial.STONE,
            "property_owner",
            tags=("frontage-grade", "support-plinth", "30-degree"),
        )
    )
    # The stair and path cannot terminate against an empty volume below the
    # raised house.  The house plinth is intentionally a thin visible finish,
    # not the 6--7 m structural element that carries a 30-degree job job_site.  Build
    # a retained upper platform from the same lower datum as the stairs:
    #
    # - the centre is the named entrance-path support above;
    # - two flanks close the space either side of that access path; and
    #
    # The native Genesis upper pad carries the house foundation itself.  This
    # explicit band is therefore deliberately limited to the final run before
    # that pad, where the terrain is lower and the path/stair transition needs
    # a visible retained face.
    #
    # These are adjacent, not overlapping, volumes.  That keeps the stair
    # readable, gives the support a real continuous load path, and prevents
    # dark background voids from reading as a detached house or a gap behind
    # the upper stair riser.
    foundation_bounds = foundation.geometry.world_frame_bounds
    upper_platform_depth_m = entrance_path.geometry.size_y_m
    upper_platform_y_m = entrance_path.geometry.center_y_m
    flank_ranges = (
        ("west", foundation_bounds.minimum.x_m, path_bounds.minimum.x_m),
        ("east", path_bounds.maximum.x_m, foundation_bounds.maximum.x_m),
    )
    for side, minimum_x_m, maximum_x_m in flank_ranges:
        width_m = maximum_x_m - minimum_x_m
        if width_m <= 0.0:
            raise ValueError("O1_STEEP_GRADE_INVALID_UPPER_PLATFORM_FLANK")
        result.append(
            _scene_object(
                f"job_site.grade.upper-platform-fill.{side}",
                SceneObjectType.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                (minimum_x_m + maximum_x_m) / 2.0,
                upper_platform_y_m,
                ground_base_z_m + support_height_m / 2.0,
                width_m,
                upper_platform_depth_m,
                support_height_m,
                MountingSurfaceMaterial.STONE,
                "property_owner",
                tags=(
                    "frontage-grade",
                    "retained-platform",
                    "stair-backfill",
                    "30-degree",
                ),
            )
        )
    return result


def _terrain_case(seed: int) -> str:
    return (
        "flat",
        "longitudinal-slope",
        "cross-slope",
        "uneven-grass",
        "gravel-dirt",
        "cambered-drive",
        "mixed-edge",
    )[seed % 7]


def _terrain_case_height(case: str, x_m: float, y_m: float, difficulty: int) -> float:
    scale = max(difficulty, 1) * 0.03
    if case == "longitudinal-slope":
        return max(y_m - 0.6, 0.0) * scale
    if case == "cross-slope":
        return max(x_m + 10.0, 0.0) * scale
    if case == "uneven-grass":
        return scale * 2.5 * (0.5 + 0.5 * sin(x_m * 1.7) * cos(y_m * 1.3))
    if case == "gravel-dirt":
        return scale * (0.5 + abs(sin(x_m * 2.1 + y_m * 0.8)))
    if case == "cambered-drive":
        return scale * 2.0 * min(abs(x_m - 3.0) / 4.0, 1.0)
    if case == "mixed-edge":
        return (
            scale
            * 2.0
            * (
                0.2 * sin((x_m + y_m) * 0.9)
                + (0.45 if x_m < -2.0 or y_m > 14.0 else 0.0)
            )
        )
    return 0.0


def _soft_ground_fade(x_m: float, y_m: float) -> float:
    """Blend soft relief into hardscape datum so joins cannot become false ramps."""
    distance_m = min(
        _distance_to_rectangle(x_m, y_m, *rectangle)
        for rectangle in (
            (-100.0, -100.0, 100.0, 0.6),
            (0.8, 0.4, 5.2, 7.1),
            (4.8, 6.4, 6.1, 8.1),
            (0.8, 7.5, 11.2, 13.5),
        )
    )
    # Five metres gives the raised foundation/drive interfaces an observable
    # but gradual terrain transition instead of a one-cell artificial trench.
    return min(distance_m / 5.0, 1.0)


def _distance_to_rectangle(
    x_m: float, y_m: float, left_m: float, bottom_m: float, right_m: float, top_m: float
) -> float:
    outside_x_m = max(left_m - x_m, 0.0, x_m - right_m)
    outside_y_m = max(bottom_m - y_m, 0.0, y_m - top_m)
    return (outside_x_m**2 + outside_y_m**2) ** 0.5


def _drive_support_decision(grade_rad: float | None) -> str:
    if grade_rad is None:
        return "drive_support:unsupported"
    return (
        "drive_support:allowed"
        if grade_rad <= 0.0001
        else "drive_support:grade-rejected"
    )


def _frontage_drive_support_decision(
    profile: ResidentialTerrainProfile, grade_rad: float | None
) -> str:
    """Keep explicit frontage-grade support authorization conservative."""
    if profile.frontage_grade_deg == 0.0:
        return _drive_support_decision(grade_rad)
    if abs(profile.frontage_grade_deg) <= 3.0:
        return "drive_support:allowed"
    if abs(profile.frontage_grade_deg) <= 15.0:
        return "drive_support:grade-rejected"
    return "drive_support:manual-required"


def _frontage_access_outcomes(profile: ResidentialTerrainProfile) -> tuple[str, ...]:
    """Note grade-derived job specification without pretending steep stairs are driveable."""
    if profile.frontage_grade_deg == 0.0:
        return ()
    if abs(profile.frontage_grade_deg) <= 3.0:
        return (
            "frontage_spawn:qualified-hardstanding",
            "frontage_route:continuous-drive-valid",
            "frontage_retreat:continuous-drive-valid",
            "frontage_cleaning_base:qualified-hardstanding",
        )
    if abs(profile.frontage_grade_deg) <= 15.0:
        return (
            "frontage_spawn:qualified-hardstanding",
            "frontage_route:steps-required",
            "frontage_retreat:steps-required",
            "frontage_cleaning_base:landing-qualified",
            "frontage_skip:drive-support-rejected",
        )
    return (
        "frontage_spawn:qualified-lower-apron",
        "frontage_route:no-safe-direct-drive",
        "frontage_retreat:lower-apron-only",
        "frontage_cleaning_base:rejected",
        "frontage_skip:steep-frontage",
        "frontage_manual:required",
    )


def _is_flat_supported_region(
    x_m: float, y_m: float, house_translation: Point2D
) -> bool:
    """Keep building and hardscape footprints at a repeatable zero grade."""
    x_m -= house_translation.x_m
    y_m -= house_translation.y_m
    return (
        y_m <= 0.6
        or (0.8 <= x_m <= 5.2 and 0.4 <= y_m <= 7.1)
        or (4.8 <= x_m <= 6.1 and 6.4 <= y_m <= 8.1)
        or (0.8 <= x_m <= 11.2 and 7.5 <= y_m <= 13.5)
    )
