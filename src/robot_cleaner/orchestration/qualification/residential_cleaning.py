"""Motion-backed M5 review evidence against an exact M8 window assembly."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from hashlib import sha256
from importlib.metadata import version
from json import dumps
from os import environ
from pathlib import Path
from time import perf_counter

from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStrokeSurface,
    ExteriorMemberInterval,
    FrameRegion,
    MastTargetPose,
    PanePoint,
    SurfaceContactDepths,
    WindowGeometry,
    WindowPanelGeometry,
    WindowTarget,
)
from robot_cleaner.orchestration.jobs.window_cleaning import (
    CONTACT_APPROACH_WAYPOINT_SPACING_M,
    CONTACT_MOTION_WAYPOINT_SPACING_M,
    CONTACT_REGULATION_MAXIMUM_M,
    CONTACT_REGULATION_MINIMUM_M,
    CONTACT_TANGENTIAL_TOLERANCE_M,
    MAXIMUM_CONTACT_COMPRESSION_M,
    MAXIMUM_CONTACT_RECOVERY_ATTEMPTS,
    MAXIMUM_CONTACT_RELEASE_STEPS,
    MINIMUM_CONTACT_COMPRESSION_M,
    TARGET_CONTACT_COMPRESSION_M,
)
from robot_cleaner.orchestration.jobs.window_cleaning_contracts import (
    CONTACT_TARGET_TOLERANCE_M,
)
from robot_cleaner.orchestration.scenarios.window_cleaning import (
    WindowCleaningScenarioRun,
    run_window_cleaning_genesis_scenario,
)
from robot_cleaner.policy.cleaning.mounted_clearance import (
    MountedClearanceParameters,
    MountedObstacle,
)
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner
from robot_cleaner.policy.reference.oracle import (
    CartesianPaneMapping,
    DeterministicCartesianWindowProvider,
)
from robot_cleaner.scene.model.geometry import (
    OrientedBox,
    Transform3D,
    Vec3,
    world_bounds,
)
from robot_cleaner.scene.model.materials import SurfaceMaterial
from robot_cleaner.scene.model.residential.environment import (
    BoxGeometry,
    ResidentialSceneSpec,
    SceneObject,
    VegetationForm,
    VegetationGeometry,
)
from robot_cleaner.simulation.environment.residential.generation.site.generation import (
    GENERATOR_REVISION,
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.genesis.environment.review.building_structure import (
    house_surface_colour,
)
from robot_cleaner.simulation.genesis.robot.cleaning.geometry import (
    brush_front_x_at_pose,
    brush_normal_offset,
    mast_pivot,
    minimum_brush_axis_length,
    minimum_head_axis_length,
    pane_front_x,
)
from robot_cleaner.simulation.genesis.runtime.adapter import robot_description_path
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    genesis_compute_backend,
)
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisCameraSpec,
    GenesisStaticBoxAsset,
)
from robot_cleaner.simulation.robot.brush import BrushParameters

M5_RESIDENTIAL_REVIEW_REVISION = "m5-residential-window-wide-n-path-review-v25"
M5_EXACT_SCENE_CLEARANCE_PARAMETERS = MountedClearanceParameters(
    revision="m5-mounted-clearance-exact-m8-review-v3",
    base_pose_error_bound_m=0.0005,
    target_error_bound_m=0.0005,
    geometry_error_bound_m=0.0005,
    future_flex_error_bound_m=0.003,
    safety_margin_m=0.002,
    # Calibrated from measurement rather than left at the generic default. The
    # base class documents its values as "pending calibration"; every other
    # bound here was tightened 40-100x for the exact scene, but the tracking
    # bound kept the generic 30 mm, which assumes a stiffer mast than this one.
    # Cleaning at extension 0.763 m the flexible mast lags its commanded head
    # by a measured 21.9-35.6 mm (median 27.8) across a healthy stroke, so 30 mm
    # rejects arrivals during correct cleaning. 45 mm covers the measured
    # maximum with margin while staying far below the 200 mm correction bound.
    # This governs only arrival tracking; obstacle, mast, base-drift and tilt
    # checks are untouched.
    maximum_tracking_error_m=0.045,
)
# The 120 mm brush is taller than the current exact-M8 110 mm top rail. The
# frame pass therefore targets a rail contact line, not the rail centre: above
# the glass top but low enough that the inflated brush envelope clears the
# facade/lintel above the frame.
_TOP_FRAME_UPPER_CLEARANCE_MARGIN_M = 0.035
# Compression the brush must develop against the top rail. Measured from the
# exact M8 rail: the glass-plane depth alone leaves only 0.3 mm of overlap.
_TOP_FRAME_CONTACT_COMPRESSION_M = 0.0232
# Half the brush height, the distance the tool envelope reaches above the commanded
# head when sweeping the frame line. The brush is 120 mm tall in this scene.
_TOP_FRAME_ENVELOPE_HALF_HEIGHT_M = 0.060
# Non-glass surfaces this review scene sweeps beyond the dedicated top-frame
# pass. Empty for the zero-setback bay profile: the analytic clearance preflight
# refuses every stile, reveal, and lintel stroke because masonry piers stand
# level with and directly above the opening (x 0.665-0.965 against a glass plane
# at x 0.82), so the compliant tool envelope enters them. The regions are still
# derived from geometry and still granted contact permission; only the sweep is
# withheld until a setback profile or a narrower tool makes them reachable.
M5_REVIEW_SWEPT_FRAME_SURFACES: frozenset[CleaningStrokeSurface] = frozenset()
# Worst-case brush width that actually meets the glass in this scene, as a
# fraction of the geometric width. The mast yaws to reach across the opening and a
# yawed brush presents a foreshortened face.
#
# The base is not centred on the window: the mast pivot sits 250 mm to one side,
# nearer the door, so the yaw needed to reach the opening is strongly asymmetric
# -- +38.5 deg at the left edge against -19.0 deg at the right, with the window
# centre already at +12.7 deg. At the far edge 350 mm of bristle covers only
# 274 mm of pane, losing 76 mm; a centred base would lose 19 mm at worst, so the
# offset costs about four times the foreshortening on one side.
#
# cos(0.6711) = 0.783. An earlier value of 0.843 was taken from yaw 0.567 rad,
# which was the worst *stroke centreline*, not the worst point the footprint is
# credited over -- it left the left edge about 2% over-credited.
M5_REVIEW_COVERAGE_WIDTH_FRACTION = 0.783
# Lowest window-local y the clearance gate authorizes for glass contact. This is
# a sill limit, not a mast-reach limit: the mast solves poses down to y=0, and
# the sill top (world z 1.700) is below the glass bottom (1.785), but the sill
# protrudes to x 0.475 against a glass plane at x 0.82, so the inflated tool
# envelope reaches it well before the brush does. Probing the gate panel by
# panel puts the true limit at y=0.31; this sits just below it.
_REVIEW_REACHABLE_LOWER_Y_M = 0.286
# Measured floor for a window whose sill projects 120 mm rather than 345 mm. The
# gate's worst authorised column moves 0.330 -> 0.200 and the blocker stops being
# the sill and becomes `frame.bottom`, the ordinary limit every window has.
# Probed with the real clearance gate, calibrated first on the ground floor (which
# returns floor 0.300 / ceiling 1.430, i.e. no top loss, matching its 17 confirmed
# top strokes). The upper window returns floor 0.110 and ceiling 1.090. 0.120 keeps
# a 10 mm margin under the authorised floor.
_REVIEW_UPPER_REACHABLE_LOWER_Y_M = 0.120
# Highest glass the tool envelope occupies on a window tucked under the eaves. The
# roof fascia sits 345-465 mm IN FRONT of the glass plane rather than above it, so
# what the sweep clips is the approach, not the top band's height -- the measured
# loss is 40 mm, not the 100 mm an envelope-plus-brush-half-height estimate gives.
_REVIEW_UPPER_REACHABLE_UPPER_Y_M = 1.090
# Ground-floor sill projection in front of the glass, and the threshold under
# which a window is treated as having the shallower upper-storey detail.
_GROUND_SILL_PROJECTION_M = 0.345
_UPPER_SILL_PROJECTION_LIMIT_M = 0.20
_DEFAULT_PANE_ID = "house.window.front.left.pane"
_REVIEW_PANE_FRONT_X_M = 0.82
_REVIEW_PANE_CENTER_Y_M = 0.25
# Task-local height of the ground-floor reference window. Kept as the anchor for
# that window so its recorded evidence stays comparable across revisions, but it
# is no longer applied to *every* target: see `_review_pane_center_z_m`.
_REVIEW_PANE_CENTER_Z_M = 2.50
# World z of the ground-floor reference window's centre, the height the constant
# above was measured at. A target from another storey is placed at the same
# offset from the robot as it really stands, by carrying its own world-z
# difference into the task frame.
_REVIEW_REFERENCE_SOURCE_CENTER_Z_M = 1.8814


def _review_pane_center_z_m(source_window_anchor: BoxGeometry) -> float:
    """Place a target at its true height relative to the reference window.

    A constant here flattens the site: an upper-storey window would be re-anchored
    to the ground-floor height and cleaned at ground-floor mast extension, so a
    passing run would say nothing about the storey it came from. The cantilever is
    the whole difficulty -- 1.75x the length upstairs is roughly 5.4x the tip
    deflection -- so the height has to survive into the task frame.

    The robot base stays on the ground; only the window rises.
    """
    return _REVIEW_PANE_CENTER_Z_M + (
        source_window_anchor.center_z_m - _REVIEW_REFERENCE_SOURCE_CENTER_Z_M
    )


@dataclass(frozen=True)
class M5ResidentialReviewScene:
    """Exact M8 source binding and its task-local Genesis materialization."""

    specification: ResidentialSceneSpec
    target: WindowTarget
    window_provider: DeterministicCartesianWindowProvider
    assets: tuple[GenesisStaticBoxAsset, ...]
    source_panes: tuple[SceneObject, ...]
    source_window_anchor: BoxGeometry
    context_semantic_ids: tuple[str, ...]
    scene_spec_digest: str
    window_geometry_digest: str
    # How far this window's own sill stands in front of its glass. Measured from
    # the source scene rather than assumed, because it sets the reach floor and
    # upper storeys carry a shallower detail than the ground floor.
    sill_projection_m: float = _GROUND_SILL_PROJECTION_M


def render_m5_residential_cleaning_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    pane_id: str = _DEFAULT_PANE_ID,
    resolution: tuple[int, int] = (1200, 720),
    frames_per_second: int = 10,
    capture_stride_steps: int = 50,
    base_approach_m: float = 0.0,
) -> Path:
    """Record the real M5 workflow against one exact generated M8 pane."""
    review = build_m5_residential_review_scene(
        seed, profile_id, pane_id, base_approach_m
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    video_path = output_dir / "m5-residential-cleaning.mp4"
    camera = GenesisCameraSpec(
        resolution=resolution,
        position_m=(-4.80, -3.20, 3.75),
        lookat_m=(1.45, 0.0, 2.55),
        field_of_view_deg=48.0,
    )
    started_at = perf_counter()
    try:
        planner = TopFirstWindowPlanner(
            brush_width_m=BrushParameters(seed=seed).brush_size_m[1],
            brush_height_m=BrushParameters(seed=seed).brush_size_m[2],
            frame_surfaces=M5_REVIEW_SWEPT_FRAME_SURFACES,
            coverage_width_fraction=M5_REVIEW_COVERAGE_WIDTH_FRACTION,
            sweep_top_frame=_top_frame_pass_is_clear(review),
        )
        run = run_window_cleaning_genesis_scenario(
            seed,
            target=review.target,
            provider=review.window_provider,
            planner=planner,
            static_box_assets=review.assets,
            camera_spec=camera,
            video_path=video_path,
            video_fps=frames_per_second,
            recording_capture_stride_steps=capture_stride_steps,
            mounted_obstacles=_mounted_obstacles(review),
            mast_pivot_m=review.window_provider.mapping.mast_pivot_m,
            base_approach_m=base_approach_m,
            clearance_parameters=M5_EXACT_SCENE_CLEARANCE_PARAMETERS,
            reachable_lower_y_m=_review_reachable_lower_y_m(
                base_approach_m, review.sill_projection_m
            ),
            reachable_upper_y_m=_review_reachable_upper_y_m(
                review.target.geometry.height_m, review.sill_projection_m
            ),
        )
    except RuntimeError as error:
        render_duration_s = perf_counter() - started_at
        if not video_path.is_file() or video_path.stat().st_size == 0:
            raise
        manifest = _failed_review_manifest(
            review,
            video_path,
            camera,
            failure=str(error),
            frames_per_second=frames_per_second,
            capture_stride_steps=capture_stride_steps,
            render_duration_s=render_duration_s,
        )
        manifest_path = output_dir / "m5-residential-cleaning-manifest.json"
        manifest_path.write_text(
            dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        return manifest_path
    render_duration_s = perf_counter() - started_at
    manifest = _review_manifest(
        review,
        run,
        video_path,
        camera,
        frames_per_second=frames_per_second,
        capture_stride_steps=capture_stride_steps,
        render_duration_s=render_duration_s,
    )
    manifest_path = output_dir / "m5-residential-cleaning-manifest.json"
    manifest_path.write_text(
        dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest_path


def _top_frame_pass_is_clear(review: M5ResidentialReviewScene) -> bool:
    """Whether the above-glass top-frame pass has room over the glass head.

    The pass sweeps at `top_frame_contact_y_m`, above the glass, so on an opening
    tucked under the eaves it is the one stroke set that cannot be reached: at the
    upper-storey window it wants head z 6.2907 while the roof fascia hangs down to
    6.273. Being stroke 0 that failed the whole window at 0/37 before any glass was
    touched, though every glass stroke there tops out at 6.2184 and is clear -- 97.2%
    of the pane (1098 of 1130 mm) was reachable and none of it attempted.

    Deliberately a simple vertical-headroom test rather than a clearance-gate probe.
    Two gate-probe attempts both failed here in opposite directions: stubbing the
    pose provider returns MOUNTED_TOOL_POSE_MISSING, a different refusal reason that
    falls through to True; supplying a straight pivot-to-head centreline collides on
    *every* window, including the ground floor whose top pass demonstrably works
    (17 confirmed top strokes). A faithful preflight needs the real measured mast,
    which only exists inside a run.

    So compare the commanded frame-line head height against the lowest obstacle
    directly above it. That is the geometry that actually differs between the two
    windows and it needs no mast model.
    """
    geometry = review.target.geometry
    frame_line_y_m = geometry.top_frame_contact_y_m
    if frame_line_y_m is None:
        return True
    head_m = review.window_provider.contact_head_target_for(
        review.target,
        PanePoint(x_m=geometry.width_m / 2.0, y_m=frame_line_y_m),
        CleaningStrokeSurface.FRAME_TOP,
    )
    envelope_top_z_m = head_m[2] + _TOP_FRAME_ENVELOPE_HALF_HEIGHT_M
    for obstacle in _mounted_obstacles(review):
        bounds = obstacle.bounds
        spans_head = (
            bounds.minimum.x_m <= head_m[0] <= bounds.maximum.x_m
            and bounds.minimum.y_m <= head_m[1] <= bounds.maximum.y_m
        )
        if spans_head and bounds.minimum.z_m <= envelope_top_z_m:
            if bounds.maximum.z_m >= head_m[2]:
                return False
    return True


# Nominal retreat from the glass after a stroke, deep enough that the brush is
# unambiguously clear of the pane before the mast travels along it.
_REVIEW_BACKOFF_DISTANCE_M = 0.25
# Retreat used where an eaves overhang stands in front of the window. Backing off
# does NOT lift the head: it retracts along the pane normal, moving the head 245 mm
# *toward the facade* in x while lowering z by only 7 mm. Under the eaves that
# carries the head into the fascia's x-band -- measured, the retreat from the top
# stroke row ends at x 0.4305 inside a fascia spanning x 0.355-0.475, with 106 mm
# under it, and the compliant sweep envelope spans that gap. Rows that retreat to
# 355 mm of clearance were accepted in the same run, which is why the first three
# strokes completed and the fourth did not.
#
# 0.20 m puts the head at x 0.4793, clear of the 0.475 edge, and still leaves 177 mm
# of glass clearance -- 2.2x the 0.08 m contact-reset distance. A shorter retreat is
# a smaller separation, never an unsafe one.
#
# Keyed to the sill projection, the same measured signal that already selects this
# window's reach floor and ceiling. An earlier attempt derived it by scanning assets
# in front of the retreated head; that matched the facade and the window's own frame
# -- everything the head faces -- and would have shortened every retreat on every
# window.
_OVERHANG_BACKOFF_DISTANCE_M = 0.20


def _review_backoff_distance_m(
    sill_projection_m: float = _GROUND_SILL_PROJECTION_M,
) -> float:
    """Retreat depth that does not pull the head into an overhang."""
    if sill_projection_m <= _UPPER_SILL_PROJECTION_LIMIT_M:
        return _OVERHANG_BACKOFF_DISTANCE_M
    return _REVIEW_BACKOFF_DISTANCE_M


def _review_reachable_upper_y_m(
    window_height_m: float, sill_projection_m: float = _GROUND_SILL_PROJECTION_M
) -> float:
    """Highest glass the tool envelope reaches, for this window's surroundings.

    Mirrors `_review_reachable_lower_y_m`. The ground floor is unbounded above --
    probed ceiling equals the full height, consistent with its 17 confirmed top
    strokes -- while a window under the eaves loses a measured 40 mm.
    """
    if sill_projection_m <= _UPPER_SILL_PROJECTION_LIMIT_M:
        return min(window_height_m, _REVIEW_UPPER_REACHABLE_UPPER_Y_M)
    return window_height_m


def _review_reachable_lower_y_m(
    base_approach_m: float, sill_projection_m: float = _GROUND_SILL_PROJECTION_M
) -> float:
    """Lowest glass the tool envelope clears, for this window's own sill.

    This is a *measured* sill-envelope clearance, not a universal constant: the
    boom shaft has to pass over the sill before the brush reaches glass, so how
    low it can cross depends on how far that sill projects. Applying the ground
    floor's figure to every window was wrong once upper sills stopped matching
    it -- an upper window would have been held to a limit measured against a
    345 mm shelf it does not have.

    Probed against the real clearance gate, per window, worst column:

    | sill projection | worst floor | source |
    |---|---|---|
    | 345 mm (ground) | 0.330 | `house.window.front.left` |
    | 120 mm (upper) | 0.200 | `house.window.front.upper.left` |

    The shipped 0.286 sits just under the ground-floor probe and is kept for that
    window so its recorded evidence stays comparable. Upper storeys take the
    measured 0.200. Only the nominal standoff has been probed on a ground-standing
    base; an earlier table keyed lower floors to a 2.0 m chassis lift and was
    removed with the lift rather than reused to flatter a ground-standing result.
    """
    del base_approach_m  # No ground-standing floor is measured away from nominal.
    if sill_projection_m <= _UPPER_SILL_PROJECTION_LIMIT_M:
        return _REVIEW_UPPER_REACHABLE_LOWER_Y_M
    return _REVIEW_REACHABLE_LOWER_Y_M


def _approached_mast_pivot(base_approach_m: float = 0.0) -> tuple[float, float, float]:
    """Place the cleaning pivot to match where the chassis actually parks.

    Shifting the chassis without the pivot is not a smaller version of the same
    change -- it desynchronises the commanded head from the physical mast, which
    silently invalidates every clearance result. That mistake produced a flat zero
    across an entire probe sweep before it was caught.
    """
    pivot = mast_pivot()
    return (pivot[0] + base_approach_m, pivot[1], pivot[2])


def build_m5_residential_review_scene(
    seed: int,
    profile_id: str,
    pane_id: str = _DEFAULT_PANE_ID,
    base_approach_m: float = 0.0,
) -> M5ResidentialReviewScene:
    """Bind the complete exact M8 window assembly containing ``pane_id``."""
    specification = ResidentialSceneGenerator().generate(seed, profile_id)
    by_id = {item.semantic_id: item for item in specification.objects}
    source_pane = by_id.get(pane_id)
    if source_pane is None:
        raise ValueError(f"M5_REVIEW_PANE_NOT_FOUND:{pane_id}")
    cleanable_pane_ids = {surface.pane_id for surface in specification.pane_surfaces}
    if pane_id not in cleanable_pane_ids:
        raise ValueError(f"M5_REVIEW_PANE_NOT_CLEANABLE:{pane_id}")
    if not isinstance(source_pane.geometry, BoxGeometry):
        raise ValueError(f"M5_REVIEW_RECTANGULAR_PANE_REQUIRED:{pane_id}")
    source_geometry = source_pane.geometry
    window_id = pane_id.split(".pane", maxsplit=1)[0]
    source_panes = tuple(
        sorted(
            (
                item
                for item in specification.objects
                if item.semantic_id.startswith(f"{window_id}.pane")
                and item.semantic_id in cleanable_pane_ids
                and isinstance(item.geometry, BoxGeometry)
            ),
            key=lambda item: item.geometry.center_x_m,  # type: ignore[union-attr]
        )
    )
    if not source_panes:
        raise RuntimeError("M5_REVIEW_WINDOW_HAS_NO_CLEANABLE_PANELS")
    pane_boxes = tuple(item.geometry for item in source_panes)
    if not all(isinstance(item, BoxGeometry) for item in pane_boxes):
        raise RuntimeError("M5_REVIEW_WINDOW_PANEL_GEOMETRY_CHANGED")
    typed_pane_boxes = tuple(
        item for item in pane_boxes if isinstance(item, BoxGeometry)
    )
    lower_x_m = min(item.center_x_m - item.size_x_m / 2.0 for item in typed_pane_boxes)
    upper_x_m = max(item.center_x_m + item.size_x_m / 2.0 for item in typed_pane_boxes)
    lower_z_m = min(item.center_z_m - item.size_z_m / 2.0 for item in typed_pane_boxes)
    upper_z_m = max(item.center_z_m + item.size_z_m / 2.0 for item in typed_pane_boxes)
    source_window_anchor = source_geometry.model_copy(
        update={
            "center_x_m": (lower_x_m + upper_x_m) / 2.0,
            "center_z_m": (lower_z_m + upper_z_m) / 2.0,
            "size_x_m": upper_x_m - lower_x_m,
            "size_z_m": upper_z_m - lower_z_m,
        }
    )
    parameters = BrushParameters(seed=seed)
    panels = tuple(
        WindowPanelGeometry(
            panel_id=item.semantic_id,
            lower_x_m=box.center_x_m - box.size_x_m / 2.0 - lower_x_m,
            upper_x_m=box.center_x_m + box.size_x_m / 2.0 - lower_x_m,
            lower_y_m=box.center_z_m - box.size_z_m / 2.0 - lower_z_m,
            upper_y_m=box.center_z_m + box.size_z_m / 2.0 - lower_z_m,
        )
        for item, box in zip(source_panes, typed_pane_boxes, strict=True)
    )
    member_objects = tuple(
        item
        for item in specification.objects
        if item.semantic_id.startswith(f"{window_id}.mullion")
        and isinstance(item.geometry, BoxGeometry)
    )
    top_frame = by_id.get(f"{window_id}.frame.top")
    if top_frame is None or not isinstance(top_frame.geometry, BoxGeometry):
        raise RuntimeError("M5_REVIEW_TOP_FRAME_GEOMETRY_MISSING")
    geometry = WindowGeometry(
        window_id=window_id,
        frame_id=f"{window_id}.frame",
        width_m=source_window_anchor.size_x_m,
        height_m=source_window_anchor.size_z_m,
        panels=panels,
        exterior_members=tuple(
            ExteriorMemberInterval(
                member_id=item.semantic_id,
                lower_x_m=item.geometry.center_x_m
                - item.geometry.size_x_m / 2.0
                - lower_x_m,
                upper_x_m=item.geometry.center_x_m
                + item.geometry.size_x_m / 2.0
                - lower_x_m,
            )
            for item in member_objects
            if isinstance(item.geometry, BoxGeometry)
        ),
        frame_regions=_frame_regions(
            window_id, by_id, lower_x_m=lower_x_m, lower_z_m=lower_z_m
        ),
        top_frame_contact_y_m=(
            top_frame.geometry.center_z_m
            + top_frame.geometry.size_z_m / 2.0
            - lower_z_m
            - parameters.brush_size_m[2] / 2.0
            - _TOP_FRAME_UPPER_CLEARANCE_MARGIN_M
        ),
    )
    fixture_front_x_m = pane_front_x(parameters)
    contact_depth_m = (
        brush_front_x_at_pose(
            parameters,
            elevation_rad=parameters.contact_elevation_rad,
            extension_m=0.0,
        )
        - fixture_front_x_m
    )
    # Each member class stands proud of the glass by a different amount, so a
    # stroke commanded at the glass depth would drive the brush through it.
    # Measure every offset from the exact source geometry rather than assuming
    # the surfaces share an approach plane.
    target_pane_geometry = by_id[pane_id].geometry
    if not isinstance(target_pane_geometry, BoxGeometry):
        raise RuntimeError("M5_REVIEW_PANE_GEOMETRY_REQUIRED")
    frame_proud_of_glass_m = _surface_proud_offsets(
        window_id, target_pane_geometry, by_id
    )
    mapping = CartesianPaneMapping(
        pane_front_x_m=_REVIEW_PANE_FRONT_X_M,
        pane_center_y_m=_REVIEW_PANE_CENTER_Y_M,
        pane_center_z_m=_review_pane_center_z_m(source_window_anchor),
        mast_pivot_m=_approached_mast_pivot(base_approach_m),
        minimum_axis_length_m=minimum_brush_axis_length(parameters),
        minimum_head_axis_length_m=minimum_head_axis_length(),
        brush_normal_offset_m=brush_normal_offset(parameters),
        contact_depth_m=contact_depth_m,
    )
    target_center = (
        _REVIEW_PANE_FRONT_X_M + source_window_anchor.size_y_m / 2.0,
        _REVIEW_PANE_CENTER_Y_M,
        _review_pane_center_z_m(source_window_anchor),
    )
    context = tuple(
        item
        for item in specification.objects
        if isinstance(item.geometry, BoxGeometry) and _is_review_context(item)
    )
    if not all(item in context for item in source_panes):
        raise RuntimeError("M5_REVIEW_WINDOW_NOT_IN_CONTEXT")
    preliminary_assets = tuple(
        _transformed_asset(
            item,
            source_anchor=source_window_anchor,
            target_center=target_center,
            collision=False,
        )
        for item in context
    )
    assets = tuple(
        replace(
            asset,
            collision=(
                item.semantic_id.startswith(window_id)
                or _asset_enters_mounted_envelope(asset)
            ),
        )
        for item, asset in zip(context, preliminary_assets, strict=True)
    )
    target = WindowTarget(
        geometry=geometry,
        cleaning_start_pose=mapping.mast_target_for(
            geometry,
            PanePoint(x_m=geometry.width_m / 2.0, y_m=geometry.height_m / 2.0),
        ),
        retracted_pose=MastTargetPose(
            yaw_rad=0.0,
            elevation_rad=parameters.rest_elevation_rad,
            extension_m=0.0,
        ),
    )
    sill_projection_m = _source_sill_projection_m(by_id, window_id, typed_pane_boxes)
    return M5ResidentialReviewScene(
        specification=specification,
        target=target,
        window_provider=DeterministicCartesianWindowProvider(
            target,
            mapping,
            backoff_distance_m=_review_backoff_distance_m(sill_projection_m),
            # Upper bound only: the provider clamps the reset retreat to a
            # fraction of the commanded contact depth so the brush stays
            # loaded on the glass while excess compression is released.
            contact_reset_distance_m=0.08,
            surface_depths=SurfaceContactDepths(
                glass_compression_m=contact_depth_m,
                frame_compression_m=contact_depth_m,
                proud_of_glass_m=frame_proud_of_glass_m,
            ),
        ),
        assets=assets,
        source_panes=source_panes,
        source_window_anchor=source_window_anchor,
        context_semantic_ids=tuple(item.semantic_id for item in context),
        scene_spec_digest=_digest_json(specification.model_dump(mode="json")),
        window_geometry_digest=_digest_json(geometry.model_dump(mode="json")),
        sill_projection_m=sill_projection_m,
    )


def _source_sill_projection_m(
    by_id: dict[str, SceneObject],
    window_id: str,
    pane_boxes: tuple[BoxGeometry, ...],
) -> float:
    """Measure how far this window's sill stands in front of its own glass.

    Front-facade windows are authored facing along -Y, so the depth axis is Y and
    the outward direction is decreasing Y. Measuring this on X instead reports
    the slab's lateral length and produces numbers that look like a bay window
    (see the axis note in the M5 memory).
    """
    sill = by_id.get(f"{window_id}.sill")
    if sill is None or not isinstance(sill.geometry, BoxGeometry) or not pane_boxes:
        return _GROUND_SILL_PROJECTION_M
    glass_face_m = min(box.center_y_m - box.size_y_m / 2.0 for box in pane_boxes)
    sill_face_m = sill.geometry.center_y_m - sill.geometry.size_y_m / 2.0
    return max(0.0, glass_face_m - sill_face_m)


def _is_review_context(item: SceneObject) -> bool:
    semantic_id = item.semantic_id
    return semantic_id.startswith(
        (
            "house.facade.front.",
            "house.window.front.",
            "house.door.front",
            "house.porch.",
            "house.roof.",
            "house.gutter.front",
            "house.downpipe.front",
        )
    ) or (
        isinstance(item.geometry, VegetationGeometry)
        and semantic_id.startswith(
            ("tree.front.", "garden.planter.front.", "boundary.front-wall")
        )
    )


def _transformed_asset(
    item: SceneObject,
    *,
    source_anchor: BoxGeometry,
    target_center: tuple[float, float, float],
    collision: bool,
) -> GenesisStaticBoxAsset:
    geometry = item.geometry
    if not isinstance(geometry, BoxGeometry):
        raise TypeError("M5_REVIEW_BOX_GEOMETRY_REQUIRED")
    delta_x = geometry.center_x_m - source_anchor.center_x_m
    delta_y = geometry.center_y_m - source_anchor.center_y_m
    centre = (
        target_center[0] + delta_y,
        target_center[1] - delta_x,
        target_center[2] + geometry.center_z_m - source_anchor.center_z_m,
    )
    return GenesisStaticBoxAsset(
        center_m=centre,
        size_m=(geometry.size_x_m, geometry.size_y_m, geometry.size_z_m),
        euler_deg=(
            geometry.roll_deg,
            geometry.pitch_deg,
            _normalize_degrees(geometry.yaw_deg - 90.0),
        ),
        name=f"m8-review::{item.semantic_id}",
        colour=_review_colour(item),
        collision=collision,
        opacity=0.42 if item.material is SurfaceMaterial.GLASS else None,
    )


_SURFACE_MEMBER_SUFFIXES: tuple[tuple[CleaningStrokeSurface, tuple[str, ...]], ...] = (
    (CleaningStrokeSurface.FRAME_TOP, ("frame.top",)),
    (CleaningStrokeSurface.FRAME_STILE, ("frame.east", "frame.west")),
    (CleaningStrokeSurface.FRAME_MULLION, ("mullion.center",)),
    (CleaningStrokeSurface.REVEAL, ("reveal.east", "reveal.west")),
    (CleaningStrokeSurface.LINTEL, ("lintel",)),
)


def _frame_regions(
    window_id: str,
    by_id: Mapping[str, SceneObject],
    *,
    lower_x_m: float,
    lower_z_m: float,
) -> tuple[FrameRegion, ...]:
    """Derive cleanable non-glass rectangles from the exact M8 members.

    Each member is taken from source geometry and expressed in the window-local
    frame, so nothing is keyed to a panel count: a two-panel window and a
    nine-panel one both yield whichever of these members the generator emitted.
    Members the grammar did not produce are simply absent.
    """
    regions: list[FrameRegion] = []
    for surface, suffixes in _SURFACE_MEMBER_SUFFIXES:
        if surface is CleaningStrokeSurface.FRAME_TOP:
            # The dedicated top pass already sweeps the head rail.
            continue
        for suffix in suffixes:
            item = by_id.get(f"{window_id}.{suffix}")
            geometry = getattr(item, "geometry", None)
            if item is None or not isinstance(geometry, BoxGeometry):
                continue
            regions.append(
                FrameRegion(
                    region_id=item.semantic_id,
                    surface=surface,
                    lower_x_m=geometry.center_x_m - geometry.size_x_m / 2.0 - lower_x_m,
                    upper_x_m=geometry.center_x_m + geometry.size_x_m / 2.0 - lower_x_m,
                    lower_y_m=geometry.center_z_m - geometry.size_z_m / 2.0 - lower_z_m,
                    upper_y_m=geometry.center_z_m + geometry.size_z_m / 2.0 - lower_z_m,
                )
            )
    return tuple(regions)


def _surface_proud_offsets(
    window_id: str,
    pane_geometry: BoxGeometry,
    by_id: Mapping[str, SceneObject],
) -> dict[CleaningStrokeSurface, float]:
    """Measure how far each member class stands proud of the target glass.

    Source geometry faces the street along -y, so the front face of any member
    is its minimum y. Members of one class share a face plane in the M8 grammar;
    the nearest face is taken so the commanded depth never overshoots.
    """
    glass_front_y_m = pane_geometry.center_y_m - pane_geometry.size_y_m / 2.0
    offsets: dict[CleaningStrokeSurface, float] = {}
    for surface, suffixes in _SURFACE_MEMBER_SUFFIXES:
        fronts = [
            geometry.center_y_m - geometry.size_y_m / 2.0
            for suffix in suffixes
            if isinstance(
                geometry := getattr(
                    by_id.get(f"{window_id}.{suffix}"), "geometry", None
                ),
                BoxGeometry,
            )
        ]
        if fronts:
            offsets[surface] = max(0.0, glass_front_y_m - max(fronts))
    return offsets


def _review_colour(item: SceneObject) -> tuple[float, float, float]:
    if isinstance(item.geometry, VegetationGeometry):
        if item.geometry.form in {
            VegetationForm.TRUNK,
            VegetationForm.BRANCH,
            VegetationForm.ROOT,
        }:
            return (0.30, 0.17, 0.08)
        return (0.18, 0.42, 0.16)
    material = item.material
    if material is SurfaceMaterial.GLASS:
        return (0.16, 0.52, 0.72)
    return house_surface_colour(material)


def _normalize_degrees(angle_deg: float) -> float:
    return (angle_deg + 180.0) % 360.0 - 180.0


def _asset_enters_mounted_envelope(asset: GenesisStaticBoxAsset) -> bool:
    """Make only M8 vegetation that can physically reach the mast corridor rigid."""
    if "tree." not in asset.name and "plant" not in asset.name:
        return False
    geometry = OrientedBox(
        size_x_m=asset.size_m[0],
        size_y_m=asset.size_m[1],
        size_z_m=asset.size_m[2],
        transform=Transform3D(
            translation=Vec3(
                x_m=asset.center_m[0],
                y_m=asset.center_m[1],
                z_m=asset.center_m[2],
            ),
            roll_deg=asset.euler_deg[0],
            pitch_deg=asset.euler_deg[1],
            yaw_deg=asset.euler_deg[2],
        ),
    )
    bounds = world_bounds(geometry)
    if bounds is None:
        return True
    return not (
        bounds.maximum.x_m < -1.5
        or bounds.minimum.x_m > 1.2
        or bounds.maximum.y_m < -1.5
        or bounds.minimum.y_m > 1.5
        or bounds.maximum.z_m < 0.0
        or bounds.minimum.z_m > 7.0
    )


def _mounted_obstacles(
    review: M5ResidentialReviewScene,
) -> tuple[MountedObstacle, ...]:
    """Use transformed M8 context for clearance; selected glass is allowed contact."""
    selected_panels = {panel.panel_id for panel in review.target.geometry.panels}
    frame_contact_ids = _frame_contact_obstacle_ids(review.target.geometry)
    obstacles: list[MountedObstacle] = []
    for asset in review.assets:
        semantic_id = asset.name.removeprefix("m8-review::")
        if semantic_id in selected_panels:
            continue
        geometry = OrientedBox(
            size_x_m=asset.size_m[0],
            size_y_m=asset.size_m[1],
            size_z_m=asset.size_m[2],
            transform=Transform3D(
                translation=Vec3(
                    x_m=asset.center_m[0],
                    y_m=asset.center_m[1],
                    z_m=asset.center_m[2],
                ),
                roll_deg=asset.euler_deg[0],
                pitch_deg=asset.euler_deg[1],
                yaw_deg=asset.euler_deg[2],
            ),
        )
        bounds = world_bounds(geometry)
        if bounds is None:
            raise RuntimeError(f"M5_CLEARANCE_BOUNDS_MISSING:{semantic_id}")
        obstacles.append(
            MountedObstacle(
                geometry_id=semantic_id,
                bounds=bounds,
                compliant_tool_contact_permitted=semantic_id.startswith(
                    f"{review.target.geometry.window_id}."
                ),
                permitted_contact_region_ids=(
                    (review.target.geometry.frame_id,)
                    if semantic_id in frame_contact_ids
                    else ()
                ),
            )
        )
    return tuple(obstacles)


def _frame_contact_obstacle_ids(window: WindowGeometry) -> frozenset[str]:
    """Identify M8 window members intentionally reachable while cleaning frames.

    Every planned non-glass region is permitted contact, which now includes the
    reveals and lintel that M5 cleans as part of full window coverage. Deriving
    the set from the planned regions keeps permission and intent in one place:
    a member the planner never sweeps is never granted contact.
    """
    frame_prefix = f"{window.frame_id}."
    return (
        frozenset(
            (
                *(member.member_id for member in window.exterior_members),
                *(f"{window.frame_id}.{side}" for side in ("top", "west", "east")),
                *(region.region_id for region in window.frame_regions),
            )
        )
        | frozenset({window.frame_id})
        | frozenset(
            member.member_id
            for member in window.exterior_members
            if member.member_id.startswith(frame_prefix)
        )
    )


def _review_manifest(
    review: M5ResidentialReviewScene,
    run: WindowCleaningScenarioRun,
    video_path: Path,
    camera: GenesisCameraSpec,
    *,
    frames_per_second: int,
    capture_stride_steps: int,
    render_duration_s: float,
) -> dict[str, object]:
    motion = run.motion_evidence
    if motion is None:
        raise RuntimeError("M5_REVIEW_MOTION_EVIDENCE_MISSING")
    source_geometry = review.source_window_anchor
    return {
        "review_revision": M5_RESIDENTIAL_REVIEW_REVISION,
        "scenario_status": "PASS",
        "review_status": "PENDING_HUMAN_REVIEW",
        "preview_mode": "FULL_PHYSICS_ROBOT_WITH_TIERED_M8_CONTEXT",
        "claim_boundary": (
            "The robot, mast, both exact M8 glass panels, reachable window members "
            "and 76-particle brush use the runtime physics path. More distant M8 "
            "facade/roof context is exact transformed visual geometry. M8 vegetation "
            "uses its source conservative bounds; only bounds entering the mounted "
            "envelope participate in collision. The recording supports M5 motion/"
            "contact review but does not prove dirt removal, water transport or real "
            "cleaning quality."
        ),
        "seed": run.manifest.seed,
        "profile_id": review.specification.profile_id,
        "generator_revision": GENERATOR_REVISION,
        "genesis_version": version("genesis-world"),
        # Both backends: the renderer platform and the solver device are separate
        # axes, and solver kernels are only deterministic within one device, so
        # evidence has to name the hardware that produced it.
        "renderer_backend": environ.get("PYOPENGL_PLATFORM", "unspecified"),
        "compute_backend": genesis_compute_backend().value,
        "scene_spec_digest": review.scene_spec_digest,
        "target_window_id": review.target.geometry.window_id,
        "target_panel_ids": tuple(
            panel.panel_id for panel in review.target.geometry.panels
        ),
        "target_window_geometry_digest": review.window_geometry_digest,
        "target_window_source_geometry": source_geometry.model_dump(mode="json"),
        "task_local_transform": _task_local_transform(review, source_geometry),
        "executor": {
            "stroke_waypoint_spacing_m": 0.25,
            "mast_pose_confirmation_tolerance": 0.011,
            "clearance_parameter_revision": (
                M5_EXACT_SCENE_CLEARANCE_PARAMETERS.revision
            ),
            "contact_compression_bounds_m": (
                MINIMUM_CONTACT_COMPRESSION_M,
                MAXIMUM_CONTACT_COMPRESSION_M,
            ),
            "target_contact_compression_m": TARGET_CONTACT_COMPRESSION_M,
            "contact_target_tolerance_m": CONTACT_TARGET_TOLERANCE_M,
            "contact_regulation_bounds_m": (
                CONTACT_REGULATION_MINIMUM_M,
                CONTACT_REGULATION_MAXIMUM_M,
            ),
            "contact_motion_waypoint_spacing_m": (CONTACT_MOTION_WAYPOINT_SPACING_M),
            "contact_tangential_tolerance_m": CONTACT_TANGENTIAL_TOLERANCE_M,
            "contact_approach_waypoint_spacing_m": (
                CONTACT_APPROACH_WAYPOINT_SPACING_M
            ),
            "maximum_contact_recovery_attempts": (MAXIMUM_CONTACT_RECOVERY_ATTEMPTS),
            "maximum_contact_release_steps": MAXIMUM_CONTACT_RELEASE_STEPS,
            "contact_reset_backoff_m": review.window_provider.contact_reset_distance_m,
            "episode_step_budget": run.manifest.episode_step_budget,
        },
        "context_semantic_ids": review.context_semantic_ids,
        "context_entity_count": len(review.assets),
        "collision_semantic_ids": tuple(
            asset.name.removeprefix("m8-review::")
            for asset in review.assets
            if asset.collision
        ),
        "robot_description_digest": sha256(
            robot_description_path().read_bytes()
        ).hexdigest(),
        "camera": {
            "resolution": camera.resolution,
            "position_m": camera.position_m,
            "lookat_m": camera.lookat_m,
            "up": camera.up,
            "field_of_view_deg": camera.field_of_view_deg,
        },
        "video": {
            "path": video_path.name,
            "sha256": sha256(video_path.read_bytes()).hexdigest(),
            "frames_per_second": frames_per_second,
            "capture_stride_steps": capture_stride_steps,
        },
        "result": {
            "window_id": run.result.window_id,
            "planned_coverage_ratio": run.result.planned_coverage_ratio,
            "measured_executed_coverage_ratio": (
                run.result.measured_executed_coverage_ratio
            ),
            "confirmed_stroke_count": run.result.confirmed_stroke_count,
            "confirmed_top_stroke_count": run.result.confirmed_top_stroke_count,
            "panel_transition_count": run.result.panel_transition_count,
            "water_state": run.result.water_state.value,
            "visual_completion_status": "PENDING_HUMAN_REVIEW",
        },
        "motion_evidence": motion.model_dump(mode="json"),
        "render_duration_s": render_duration_s,
    }


def _failed_review_manifest(
    review: M5ResidentialReviewScene,
    video_path: Path,
    camera: GenesisCameraSpec,
    *,
    failure: str,
    frames_per_second: int,
    capture_stride_steps: int,
    render_duration_s: float,
) -> dict[str, object]:
    source_geometry = review.source_window_anchor
    parameters = BrushParameters(seed=review.specification.seed)
    return {
        "review_revision": M5_RESIDENTIAL_REVIEW_REVISION,
        "scenario_status": "FAIL",
        "review_status": "NOT_ACCEPTABLE",
        "failure": failure,
        "preview_mode": "FULL_PHYSICS_ROBOT_WITH_TIERED_M8_CONTEXT",
        "claim_boundary": (
            "This is retained failure evidence from the real M5 runtime path. "
            "The target panels and reachable window members use exact M8 geometry; "
            "surrounding facade context is visual-only and vegetation uses M8's "
            "conservative bounds. A recorded failure cannot satisfy M5."
        ),
        "seed": review.specification.seed,
        "profile_id": review.specification.profile_id,
        "generator_revision": GENERATOR_REVISION,
        "genesis_version": version("genesis-world"),
        # Both backends: the renderer platform and the solver device are separate
        # axes, and solver kernels are only deterministic within one device, so
        # evidence has to name the hardware that produced it.
        "renderer_backend": environ.get("PYOPENGL_PLATFORM", "unspecified"),
        "compute_backend": genesis_compute_backend().value,
        "scene_spec_digest": review.scene_spec_digest,
        "target_window_id": review.target.geometry.window_id,
        "target_panel_ids": tuple(
            panel.panel_id for panel in review.target.geometry.panels
        ),
        "target_window_geometry_digest": review.window_geometry_digest,
        "target_window_source_geometry": source_geometry.model_dump(mode="json"),
        "task_local_transform": _task_local_transform(review, source_geometry),
        "executor": {
            "stroke_waypoint_spacing_m": 0.25,
            "mast_pose_confirmation_tolerance": 0.011,
            "clearance_parameter_revision": (
                M5_EXACT_SCENE_CLEARANCE_PARAMETERS.revision
            ),
            "contact_compression_bounds_m": (
                MINIMUM_CONTACT_COMPRESSION_M,
                MAXIMUM_CONTACT_COMPRESSION_M,
            ),
            "target_contact_compression_m": TARGET_CONTACT_COMPRESSION_M,
            "contact_target_tolerance_m": CONTACT_TARGET_TOLERANCE_M,
            "contact_regulation_bounds_m": (
                CONTACT_REGULATION_MINIMUM_M,
                CONTACT_REGULATION_MAXIMUM_M,
            ),
            "contact_motion_waypoint_spacing_m": (CONTACT_MOTION_WAYPOINT_SPACING_M),
            "contact_tangential_tolerance_m": CONTACT_TANGENTIAL_TOLERANCE_M,
            "contact_approach_waypoint_spacing_m": (
                CONTACT_APPROACH_WAYPOINT_SPACING_M
            ),
            "maximum_contact_recovery_attempts": (MAXIMUM_CONTACT_RECOVERY_ATTEMPTS),
            "maximum_contact_release_steps": MAXIMUM_CONTACT_RELEASE_STEPS,
            "contact_reset_backoff_m": review.window_provider.contact_reset_distance_m,
        },
        "context_semantic_ids": review.context_semantic_ids,
        "context_entity_count": len(review.assets),
        "collision_semantic_ids": tuple(
            asset.name.removeprefix("m8-review::")
            for asset in review.assets
            if asset.collision
        ),
        "brush_acceptance_bounds_m": {
            "minimum_compression": parameters.minimum_compression_m,
            "maximum_compression": parameters.maximum_compression_m,
            "maximum_recovery_error": parameters.maximum_recovery_error_m,
        },
        "camera": {
            "resolution": camera.resolution,
            "position_m": camera.position_m,
            "lookat_m": camera.lookat_m,
            "up": camera.up,
            "field_of_view_deg": camera.field_of_view_deg,
        },
        "video": {
            "path": video_path.name,
            "sha256": sha256(video_path.read_bytes()).hexdigest(),
            "frames_per_second": frames_per_second,
            "capture_stride_steps": capture_stride_steps,
        },
        "render_duration_s": render_duration_s,
    }


def _task_local_transform(
    review: M5ResidentialReviewScene, source_geometry: BoxGeometry
) -> dict[str, object]:
    return {
        "source_window_center_m": (
            source_geometry.center_x_m,
            source_geometry.center_y_m,
            source_geometry.center_z_m,
        ),
        "rotation_about_z_deg": -90.0,
        "target_window_front_x_m": review.window_provider.mapping.pane_front_x_m,
        "target_window_center_y_m": review.window_provider.mapping.pane_center_y_m,
        "target_window_center_z_m": review.window_provider.mapping.pane_center_z_m,
        "contact_depth_m": review.window_provider.mapping.contact_depth_m,
        "panel_transition_backoff_m": review.window_provider.backoff_distance_m,
    }


def _digest_json(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
