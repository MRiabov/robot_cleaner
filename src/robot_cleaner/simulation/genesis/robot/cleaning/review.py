"""Motion-backed M5 review evidence against an exact M8 window assembly."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from importlib.metadata import version
from json import dumps
from os import environ
from pathlib import Path
from time import perf_counter

from robot_cleaner.domain.cleaning import (
    MastTargetPose,
    PaneGeometry,
    PanePoint,
    PaneTarget,
)
from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    ResidentialSceneSpec,
    SceneObject,
)
from robot_cleaner.domain.surface_material import SurfaceMaterial
from robot_cleaner.policy.cleaning import VerticalPassPlanner
from robot_cleaner.policy.oracle import (
    CartesianPaneMapping,
    DeterministicCartesianPaneProvider,
)
from robot_cleaner.simulation.brush import BrushParameters
from robot_cleaner.simulation.environment.site.residential import (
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
    pane_front_x,
)
from robot_cleaner.simulation.genesis.runtime.adapter import robot_description_path
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisCameraSpec,
    GenesisStaticBoxAsset,
)
from robot_cleaner.simulation.scenarios.single_pane import (
    SinglePaneScenarioRun,
    run_single_pane_genesis_scenario,
)

M5_RESIDENTIAL_REVIEW_REVISION = "m5-residential-motion-review-v2"
_DEFAULT_PANE_ID = "house.window.front.left.pane"
_REVIEW_PANE_FRONT_X_M = 0.60
_REVIEW_PANE_CENTER_Z_M = 2.50


@dataclass(frozen=True)
class M5ResidentialReviewScene:
    """Exact M8 source binding and its task-local Genesis materialization."""

    specification: ResidentialSceneSpec
    target: PaneTarget
    pane_provider: DeterministicCartesianPaneProvider
    assets: tuple[GenesisStaticBoxAsset, ...]
    source_pane: SceneObject
    context_semantic_ids: tuple[str, ...]
    scene_spec_digest: str
    pane_geometry_digest: str


def render_m5_residential_cleaning_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    pane_id: str = _DEFAULT_PANE_ID,
    resolution: tuple[int, int] = (1200, 720),
    frames_per_second: int = 10,
    capture_stride_steps: int = 20,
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
        run = run_single_pane_genesis_scenario(
            seed,
            target_override=review.target,
            static_box_assets=review.assets,
            camera_spec=camera,
            video_path=video_path,
            video_fps=frames_per_second,
            recording_capture_stride_steps=capture_stride_steps,
            pane_provider_override=review.pane_provider,
            planner_override=VerticalPassPlanner(
                brush_width_m=0.3,
                overlap_ratio=0.2,
                include_edge_or_rinse_pass=False,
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


def build_m5_residential_review_scene(
    seed: int, profile_id: str, pane_id: str = _DEFAULT_PANE_ID
) -> M5ResidentialReviewScene:
    """Bind one exact rectangular M8 pane and its authored facade context."""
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
    parameters = BrushParameters(seed=seed)
    geometry = PaneGeometry(
        pane_id=pane_id,
        frame_id=pane_id.split(".pane", maxsplit=1)[0],
        width_m=source_geometry.size_x_m,
        height_m=source_geometry.size_z_m,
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
        pane_center_y_m=0.0,
        pane_center_z_m=_REVIEW_PANE_CENTER_Z_M,
        mast_pivot_m=mast_pivot(),
        minimum_axis_length_m=minimum_brush_axis_length(parameters),
        brush_normal_offset_m=brush_normal_offset(parameters),
        contact_depth_m=contact_depth_m,
    )
    target_center = (
        _REVIEW_PANE_FRONT_X_M + source_geometry.size_y_m / 2.0,
        0.0,
        _REVIEW_PANE_CENTER_Z_M,
    )
    context = tuple(
        item
        for item in specification.objects
        if isinstance(item.geometry, BoxGeometry) and _is_front_house_context(item)
    )
    if source_pane not in context:
        raise RuntimeError("M5_REVIEW_TARGET_NOT_IN_WINDOW_CONTEXT")
    assets = tuple(
        _transformed_asset(
            item,
            source_anchor=source_geometry,
            target_center=target_center,
            collision=item.semantic_id == pane_id,
        )
        for item in context
    )
    target = PaneTarget(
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
        pane_provider=DeterministicCartesianPaneProvider(target, mapping),
        assets=assets,
        source_pane=source_pane,
        context_semantic_ids=tuple(item.semantic_id for item in context),
        scene_spec_digest=_digest_json(specification.model_dump(mode="json")),
        pane_geometry_digest=_digest_json(source_geometry.model_dump(mode="json")),
    )


def _is_front_house_context(item: SceneObject) -> bool:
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
        euler_deg=(geometry.roll_deg, geometry.pitch_deg, geometry.yaw_deg - 90.0),
        name=f"m8-review::{item.semantic_id}",
        colour=_review_colour(item.material),
        collision=collision,
        opacity=0.42 if item.material is SurfaceMaterial.GLASS else None,
    )


def _review_colour(material: SurfaceMaterial | None) -> tuple[float, float, float]:
    if material is SurfaceMaterial.GLASS:
        return (0.16, 0.52, 0.72)
    return house_surface_colour(material)


def _review_manifest(
    review: M5ResidentialReviewScene,
    run: SinglePaneScenarioRun,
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
    source_geometry = review.source_pane.geometry
    if not isinstance(source_geometry, BoxGeometry):
        raise RuntimeError("M5_REVIEW_SOURCE_GEOMETRY_CHANGED")
    return {
        "review_revision": M5_RESIDENTIAL_REVIEW_REVISION,
        "scenario_status": "PASS",
        "review_status": "PENDING_HUMAN_REVIEW",
        "preview_mode": "FULL_PHYSICS_ROBOT_WITH_TIERED_M8_CONTEXT",
        "claim_boundary": (
            "The robot, mast, target pane collider and 76-particle brush use the "
            "runtime full-physics path. Surrounding M8 facade/window/roof objects "
            "are exact transformed visual geometry with collision disabled. The "
            "recording supports visual M5 motion/contact review but does not prove "
            "frame collision, dirt removal, water transport or real cleaning quality."
        ),
        "seed": run.manifest.seed,
        "profile_id": review.specification.profile_id,
        "generator_revision": GENERATOR_REVISION,
        "genesis_version": version("genesis-world"),
        "renderer_backend": environ.get("PYOPENGL_PLATFORM", "unspecified"),
        "scene_spec_digest": review.scene_spec_digest,
        "target_pane_id": review.target.geometry.pane_id,
        "target_pane_geometry_digest": review.pane_geometry_digest,
        "target_pane_source_geometry": source_geometry.model_dump(mode="json"),
        "task_local_transform": _task_local_transform(review, source_geometry),
        "executor": {
            "stroke_waypoint_spacing_m": 0.25,
            "mast_pose_confirmation_tolerance": 0.011,
        },
        "context_semantic_ids": review.context_semantic_ids,
        "context_entity_count": len(review.assets),
        "collision_semantic_ids": (review.target.geometry.pane_id,),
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
            "pane_id": run.result.pane_id,
            "planned_coverage_ratio": run.result.planned_coverage_ratio,
            "measured_executed_coverage_ratio": run.result.coverage_ratio,
            "confirmed_stroke_count": run.result.completed_passes,
            "edge_or_rinse_completed": run.result.edge_or_rinse_completed,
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
    source_geometry = review.source_pane.geometry
    if not isinstance(source_geometry, BoxGeometry):
        raise RuntimeError("M5_REVIEW_SOURCE_GEOMETRY_CHANGED")
    parameters = BrushParameters(seed=review.specification.seed)
    return {
        "review_revision": M5_RESIDENTIAL_REVIEW_REVISION,
        "scenario_status": "FAIL",
        "review_status": "NOT_ACCEPTABLE",
        "failure": failure,
        "preview_mode": "FULL_PHYSICS_ROBOT_WITH_TIERED_M8_CONTEXT",
        "claim_boundary": (
            "This is retained failure evidence from the real M5 runtime path. "
            "The target pane collider uses exact M8 geometry; surrounding M8 "
            "context is visual-only. A recorded failure cannot satisfy M5."
        ),
        "seed": review.specification.seed,
        "profile_id": review.specification.profile_id,
        "generator_revision": GENERATOR_REVISION,
        "genesis_version": version("genesis-world"),
        "renderer_backend": environ.get("PYOPENGL_PLATFORM", "unspecified"),
        "scene_spec_digest": review.scene_spec_digest,
        "target_pane_id": review.target.geometry.pane_id,
        "target_pane_geometry_digest": review.pane_geometry_digest,
        "target_pane_source_geometry": source_geometry.model_dump(mode="json"),
        "task_local_transform": _task_local_transform(review, source_geometry),
        "executor": {
            "stroke_waypoint_spacing_m": 0.25,
            "mast_pose_confirmation_tolerance": 0.011,
        },
        "context_semantic_ids": review.context_semantic_ids,
        "context_entity_count": len(review.assets),
        "collision_semantic_ids": (review.target.geometry.pane_id,),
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
        "source_pane_center_m": (
            source_geometry.center_x_m,
            source_geometry.center_y_m,
            source_geometry.center_z_m,
        ),
        "rotation_about_z_deg": -90.0,
        "target_pane_front_x_m": review.pane_provider.mapping.pane_front_x_m,
        "target_pane_center_z_m": review.pane_provider.mapping.pane_center_z_m,
        "contact_depth_m": review.pane_provider.mapping.contact_depth_m,
    }


def _digest_json(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
