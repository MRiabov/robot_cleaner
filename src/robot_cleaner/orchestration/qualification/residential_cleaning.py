"""Motion-backed M5 review evidence against an exact M8 window assembly."""

from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
from importlib.metadata import version
from json import dumps
from math import ceil
from os import environ
from pathlib import Path
from time import perf_counter

from robot_cleaner.contracts.jobs.cleaning import (
    AdditionalCleaningRequest,
    CleaningTreatmentMode,
    ExteriorMemberInterval,
    MastTargetPose,
    PanePoint,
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
    PolygonPaneGeometry,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectKind,
    VegetationForm,
    VegetationGeometry,
)
from robot_cleaner.scene.model.residential.openings import ResidentialPaneSoiling
from robot_cleaner.simulation.environment.residential.generation.site.generation import (
    GENERATOR_REVISION,
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.evaluation.soiling_progress import SoilingVisualCell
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
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisCameraSpec,
    GenesisStaticBoxAsset,
)
from robot_cleaner.simulation.robot.brush import BrushParameters

M5_RESIDENTIAL_REVIEW_REVISION = "m5-residential-adhered-scrub-review-v26"
M5_EXACT_SCENE_CLEARANCE_PARAMETERS = MountedClearanceParameters(
    revision="m5-mounted-clearance-exact-m8-review-v2",
    base_pose_error_bound_m=0.0005,
    target_error_bound_m=0.0005,
    geometry_error_bound_m=0.0005,
    future_flex_error_bound_m=0.003,
    safety_margin_m=0.002,
)
# The 120 mm brush is taller than the current exact-M8 110 mm top rail. The
# frame pass therefore targets a rail contact line, not the rail centre: above
# the glass top but low enough that the inflated brush envelope clears the
# facade/lintel above the frame.
_TOP_FRAME_UPPER_CLEARANCE_MARGIN_M = 0.035
_DEFAULT_PANE_ID = "house.window.front.upper.left.pane"
_REVIEW_PANE_FRONT_X_M = 0.82
_REVIEW_PANE_CENTER_Y_M = 0.25
_REVIEW_PANE_CENTER_Z_M = 2.50
# Preserve the physical lower head-reach plane used by the original 1.43 m
# review window instead of incorrectly preserving its pane-local offset when a
# shorter exact-M8 window is selected.
_REVIEW_MINIMUM_REACHABLE_Z_M = 2.50 - 1.43 / 2.0 + 0.286
_SOILING_CELL_TARGET_SIZE_M = 0.12
_ADHERED_CELL_TARGET_SIZE_M = 0.03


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
    target_soiling: tuple[ResidentialPaneSoiling, ...]
    soiling_visual_cells: tuple[SoilingVisualCell, ...]
    scene_spec_digest: str
    window_geometry_digest: str


def render_m5_residential_cleaning_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    pane_id: str = _DEFAULT_PANE_ID,
    resolution: tuple[int, int] = (1200, 720),
    frames_per_second: int = 10,
    capture_stride_steps: int = 50,
    additional_cleaning_request: AdditionalCleaningRequest | None = None,
) -> Path:
    """Record the real M5 workflow against one exact generated M8 pane."""
    review = build_m5_residential_review_scene(seed, profile_id, pane_id)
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
            clearance_parameters=M5_EXACT_SCENE_CLEARANCE_PARAMETERS,
            reachable_lower_y_m=_reachable_lower_y_m(review.target.geometry),
            soiling_visual_cells=review.soiling_visual_cells,
            additional_cleaning_request=additional_cleaning_request,
        )
        _validate_soiling_removal(review, run)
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
            additional_cleaning_request=additional_cleaning_request,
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


def build_m5_residential_review_scene(
    seed: int, profile_id: str, pane_id: str = _DEFAULT_PANE_ID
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
    target_soiling = tuple(
        item for item in specification.pane_soiling if item.window_id == window_id
    )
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
    mapping = CartesianPaneMapping(
        pane_front_x_m=_REVIEW_PANE_FRONT_X_M,
        pane_center_y_m=_REVIEW_PANE_CENTER_Y_M,
        pane_center_z_m=_REVIEW_PANE_CENTER_Z_M,
        mast_pivot_m=mast_pivot(),
        minimum_axis_length_m=minimum_brush_axis_length(parameters),
        minimum_head_axis_length_m=minimum_head_axis_length(),
        brush_normal_offset_m=brush_normal_offset(parameters),
        contact_depth_m=contact_depth_m,
    )
    target_center = (
        _REVIEW_PANE_FRONT_X_M + source_window_anchor.size_y_m / 2.0,
        _REVIEW_PANE_CENTER_Y_M,
        _REVIEW_PANE_CENTER_Z_M,
    )
    target_soiling_visual_ids = {
        visual_id
        for assignment in target_soiling
        for visual_id in assignment.visual_object_ids
    }
    context = tuple(
        item
        for item in specification.objects
        if (
            isinstance(item.geometry, BoxGeometry)
            and _is_review_context(item, window_id=window_id)
            and item.semantic_id not in target_soiling_visual_ids
        )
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
    context_assets = tuple(
        replace(
            asset,
            collision=(
                (
                    item.semantic_id.startswith(window_id)
                    and item.kind is not SceneObjectKind.PANE_SOILING
                )
                or _asset_enters_mounted_envelope(asset)
            ),
        )
        for item, asset in zip(context, preliminary_assets, strict=True)
    )
    soiling_assets, soiling_visual_cells = _soiling_cell_assets(
        specification,
        assignments=target_soiling,
        panels=panels,
        source_anchor=source_window_anchor,
        target_center=target_center,
    )
    assets = (*context_assets, *soiling_assets)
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
    return M5ResidentialReviewScene(
        specification=specification,
        target=target,
        window_provider=DeterministicCartesianWindowProvider(
            target, mapping, backoff_distance_m=0.25
        ),
        assets=assets,
        source_panes=source_panes,
        source_window_anchor=source_window_anchor,
        context_semantic_ids=tuple(item.semantic_id for item in context),
        target_soiling=target_soiling,
        soiling_visual_cells=soiling_visual_cells,
        scene_spec_digest=_digest_json(specification.model_dump(mode="json")),
        window_geometry_digest=_digest_json(geometry.model_dump(mode="json")),
    )


def _is_review_context(item: SceneObject, *, window_id: str) -> bool:
    semantic_id = item.semantic_id
    facade = "rear" if ".rear." in window_id else "front"
    return semantic_id.startswith(
        (
            f"house.facade.{facade}.",
            f"house.window.{facade}.",
            f"house.door.{facade}",
            "house.porch.",
            "house.roof.",
            f"house.gutter.{facade}",
            f"house.downpipe.{facade}",
        )
    ) or (
        isinstance(item.geometry, VegetationGeometry)
        and semantic_id.startswith(
            (
                f"tree.{facade}.",
                f"garden.planter.{facade}.",
                f"boundary.{facade}-wall",
            )
        )
    )


def _reachable_lower_y_m(window: WindowGeometry) -> float:
    window_bottom_z_m = _REVIEW_PANE_CENTER_Z_M - window.height_m / 2.0
    return max(0.0, _REVIEW_MINIMUM_REACHABLE_Z_M - window_bottom_z_m)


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
        opacity=_review_opacity(item),
        runtime_mutable=False,
    )


def _soiling_cell_assets(
    specification: ResidentialSceneSpec,
    *,
    assignments: tuple[ResidentialPaneSoiling, ...],
    panels: tuple[WindowPanelGeometry, ...],
    source_anchor: BoxGeometry,
    target_center: tuple[float, float, float],
) -> tuple[tuple[GenesisStaticBoxAsset, ...], tuple[SoilingVisualCell, ...]]:
    """Partition target overlays so confirmed brush footprints can remove them."""
    objects_by_id = {item.semantic_id: item for item in specification.objects}
    panels_by_id = {panel.panel_id: panel for panel in panels}
    assets: list[GenesisStaticBoxAsset] = []
    cells: list[SoilingVisualCell] = []
    for assignment in assignments:
        panel = panels_by_id.get(assignment.pane_id)
        if panel is None:
            raise RuntimeError(f"M5_REVIEW_SOILING_PANEL_MISSING:{assignment.pane_id}")
        for visual_id in assignment.visual_object_ids:
            visual = objects_by_id.get(visual_id)
            if visual is None:
                raise RuntimeError(f"M5_REVIEW_SOILING_VISUAL_MISSING:{visual_id}")
            cell_geometries = _soiling_visual_cell_geometries(visual)
            for semantic_id, cell_geometry in cell_geometries:
                cell_object = visual.model_copy(
                    update={"semantic_id": semantic_id, "geometry": cell_geometry}
                )
                asset = replace(
                    _transformed_asset(
                        cell_object,
                        source_anchor=source_anchor,
                        target_center=target_center,
                        collision=False,
                    ),
                    runtime_mutable=True,
                )
                anchor_lower_x_m = (
                    source_anchor.center_x_m - source_anchor.size_x_m / 2.0
                )
                anchor_lower_z_m = (
                    source_anchor.center_z_m - source_anchor.size_z_m / 2.0
                )
                local_lower_x_m = (
                    cell_geometry.center_x_m
                    - cell_geometry.size_x_m / 2.0
                    - anchor_lower_x_m
                )
                local_lower_y_m = (
                    cell_geometry.center_z_m
                    - cell_geometry.size_z_m / 2.0
                    - anchor_lower_z_m
                )
                assets.append(asset)
                cells.append(
                    SoilingVisualCell(
                        asset_name=asset.name,
                        panel_id=assignment.pane_id,
                        lower_x_m=local_lower_x_m,
                        upper_x_m=local_lower_x_m + cell_geometry.size_x_m,
                        lower_y_m=local_lower_y_m,
                        upper_y_m=local_lower_y_m + cell_geometry.size_z_m,
                        required_passes=(
                            assignment.extra_pass_count
                            if assignment.extra_scrub_required
                            else 1 + assignment.extra_pass_count
                        ),
                        required_treatment=(
                            CleaningTreatmentMode.SCRUB
                            if assignment.extra_scrub_required
                            else CleaningTreatmentMode.NORMAL
                        ),
                    )
                )
    return tuple(assets), tuple(cells)


def _soiling_visual_cell_geometries(
    visual: SceneObject,
) -> tuple[tuple[str, BoxGeometry], ...]:
    geometry = visual.geometry
    if isinstance(geometry, BoxGeometry):
        return _box_soiling_cell_geometries(visual.semantic_id, geometry)
    if isinstance(geometry, PolygonPaneGeometry):
        return _polygon_soiling_cell_geometries(visual.semantic_id, geometry)
    raise RuntimeError(f"M5_REVIEW_SOILING_GEOMETRY_UNSUPPORTED:{visual.semantic_id}")


def _box_soiling_cell_geometries(
    visual_id: str, geometry: BoxGeometry
) -> tuple[tuple[str, BoxGeometry], ...]:
    column_count = max(1, ceil(geometry.size_x_m / _SOILING_CELL_TARGET_SIZE_M))
    row_count = max(1, ceil(geometry.size_z_m / _SOILING_CELL_TARGET_SIZE_M))
    cell_width_m = geometry.size_x_m / column_count
    cell_height_m = geometry.size_z_m / row_count
    return tuple(
        (
            f"{visual_id}.cleaning-cell.{row}.{column}",
            geometry.model_copy(
                update={
                    "center_x_m": (
                        geometry.center_x_m
                        - geometry.size_x_m / 2.0
                        + (column + 0.5) * cell_width_m
                    ),
                    "center_z_m": (
                        geometry.center_z_m
                        - geometry.size_z_m / 2.0
                        + (row + 0.5) * cell_height_m
                    ),
                    "size_x_m": cell_width_m,
                    "size_z_m": cell_height_m,
                }
            ),
        )
        for row in range(row_count)
        for column in range(column_count)
    )


def _polygon_soiling_cell_geometries(
    visual_id: str, geometry: PolygonPaneGeometry
) -> tuple[tuple[str, BoxGeometry], ...]:
    lower_x_m = min(point[0] for point in geometry.vertices_xz_m)
    upper_x_m = max(point[0] for point in geometry.vertices_xz_m)
    lower_z_m = min(point[1] for point in geometry.vertices_xz_m)
    upper_z_m = max(point[1] for point in geometry.vertices_xz_m)
    column_count = max(1, ceil((upper_x_m - lower_x_m) / _ADHERED_CELL_TARGET_SIZE_M))
    row_count = max(1, ceil((upper_z_m - lower_z_m) / _ADHERED_CELL_TARGET_SIZE_M))
    cell_width_m = (upper_x_m - lower_x_m) / column_count
    cell_height_m = (upper_z_m - lower_z_m) / row_count
    cells: list[tuple[str, BoxGeometry]] = []
    for row in range(row_count):
        for column in range(column_count):
            local_x_m = lower_x_m + (column + 0.5) * cell_width_m
            local_z_m = lower_z_m + (row + 0.5) * cell_height_m
            if not _point_in_polygon(local_x_m, local_z_m, geometry.vertices_xz_m):
                continue
            cells.append(
                (
                    f"{visual_id}.cleaning-cell.{row}.{column}",
                    BoxGeometry(
                        center_x_m=geometry.center_x_m + local_x_m,
                        center_y_m=geometry.center_y_m,
                        center_z_m=geometry.center_z_m + local_z_m,
                        size_x_m=cell_width_m,
                        size_y_m=geometry.thickness_m,
                        size_z_m=cell_height_m,
                        yaw_deg=geometry.yaw_deg,
                    ),
                )
            )
    if not cells:
        raise RuntimeError(f"M5_REVIEW_ADHERED_SOILING_EMPTY:{visual_id}")
    return tuple(cells)


def _point_in_polygon(
    x_m: float, y_m: float, vertices: tuple[tuple[float, float], ...]
) -> bool:
    inside = False
    previous_x_m, previous_y_m = vertices[-1]
    for current_x_m, current_y_m in vertices:
        if (current_y_m > y_m) != (previous_y_m > y_m):
            intersection_x_m = current_x_m + (
                (y_m - current_y_m)
                * (previous_x_m - current_x_m)
                / (previous_y_m - current_y_m)
            )
            if x_m < intersection_x_m:
                inside = not inside
        previous_x_m, previous_y_m = current_x_m, current_y_m
    return inside


def _review_colour(item: SceneObject) -> tuple[float, float, float]:
    if isinstance(item.geometry, VegetationGeometry):
        if item.geometry.form in {
            VegetationForm.TRUNK,
            VegetationForm.BRANCH,
            VegetationForm.ROOT,
        }:
            return (0.30, 0.17, 0.08)
        return (0.18, 0.42, 0.16)
    for tag, colour in {
        "pane-soiling-light_film": (0.47, 0.43, 0.32),
        "pane-soiling-moderate_film": (0.40, 0.34, 0.22),
        "pane-soiling-heavy_film": (0.31, 0.25, 0.15),
        "pane-soiling-adhered_spot": (0.24, 0.20, 0.12),
    }.items():
        if tag in item.tags:
            return colour
    material = item.material
    if material is SurfaceMaterial.GLASS:
        return (0.16, 0.52, 0.72)
    return house_surface_colour(material)


def _review_opacity(item: SceneObject) -> float | None:
    if item.material is SurfaceMaterial.GLASS:
        return 0.42
    for tag, opacity in {
        "pane-soiling-light_film": 0.28,
        "pane-soiling-moderate_film": 0.43,
        "pane-soiling-heavy_film": 0.62,
        "pane-soiling-adhered_spot": 0.82,
    }.items():
        if tag in item.tags:
            return opacity
    return None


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
    soiling_asset_names = {cell.asset_name for cell in review.soiling_visual_cells}
    obstacles: list[MountedObstacle] = []
    for asset in review.assets:
        if asset.name in soiling_asset_names:
            continue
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


def _validate_soiling_removal(
    review: M5ResidentialReviewScene, run: WindowCleaningScenarioRun
) -> None:
    expected = {cell.asset_name for cell in review.soiling_visual_cells}
    if not expected:
        raise RuntimeError("M5_REVIEW_TARGET_SOILING_MISSING")
    removed = set(run.removed_soiling_visual_asset_names)
    remaining = set(run.remaining_soiling_visual_asset_names)
    if removed & remaining or removed | remaining != expected:
        raise RuntimeError("M5_REVIEW_SOILING_PROGRESS_INCONSISTENT")
    if not removed:
        raise RuntimeError("M5_REVIEW_NO_CONFIRMED_SOILING_REMOVAL")


def _frame_contact_obstacle_ids(window: WindowGeometry) -> frozenset[str]:
    """Identify M8 window members intentionally reachable during the top-frame pass."""
    frame_prefix = f"{window.frame_id}."
    return (
        frozenset(
            (
                *(member.member_id for member in window.exterior_members),
                *(f"{window.frame_id}.{side}" for side in ("top", "west", "east")),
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
            "contact review. Film tiles debit confirmed normal swept-brush passes; "
            "adhered-spot tiles debit only confirmed localized scrub cycles. This "
            "is an execution-coupled visual proxy and does not prove physical dirt "
            "removal, water transport or real cleaning quality."
        ),
        "seed": run.manifest.seed,
        "profile_id": review.specification.profile_id,
        "generator_revision": GENERATOR_REVISION,
        "genesis_version": version("genesis-world"),
        "renderer_backend": environ.get("PYOPENGL_PLATFORM", "unspecified"),
        "scene_spec_digest": review.scene_spec_digest,
        "target_window_id": review.target.geometry.window_id,
        "target_panel_ids": tuple(
            panel.panel_id for panel in review.target.geometry.panels
        ),
        "target_window_geometry_digest": review.window_geometry_digest,
        "target_window_source_geometry": source_geometry.model_dump(mode="json"),
        "target_soiling": tuple(
            item.model_dump(mode="json") for item in review.target_soiling
        ),
        "additional_cleaning_request": (
            None
            if run.manifest.additional_cleaning_request is None
            else run.manifest.additional_cleaning_request.model_dump(mode="json")
        ),
        "removed_soiling_visual_asset_names": (run.removed_soiling_visual_asset_names),
        "remaining_soiling_visual_asset_names": (
            run.remaining_soiling_visual_asset_names
        ),
        "soiling_visual_cell_count": len(review.soiling_visual_cells),
        "removed_soiling_visual_cell_count": len(
            run.removed_soiling_visual_asset_names
        ),
        "remaining_soiling_visual_cell_count": len(
            run.remaining_soiling_visual_asset_names
        ),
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
    additional_cleaning_request: AdditionalCleaningRequest | None,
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
        "renderer_backend": environ.get("PYOPENGL_PLATFORM", "unspecified"),
        "scene_spec_digest": review.scene_spec_digest,
        "target_window_id": review.target.geometry.window_id,
        "target_panel_ids": tuple(
            panel.panel_id for panel in review.target.geometry.panels
        ),
        "target_window_geometry_digest": review.window_geometry_digest,
        "target_window_source_geometry": source_geometry.model_dump(mode="json"),
        "target_soiling": tuple(
            item.model_dump(mode="json") for item in review.target_soiling
        ),
        "additional_cleaning_request": (
            None
            if additional_cleaning_request is None
            else additional_cleaning_request.model_dump(mode="json")
        ),
        "soiling_visual_cell_count": len(review.soiling_visual_cells),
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
