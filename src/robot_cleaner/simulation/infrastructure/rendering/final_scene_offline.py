"""Blender-backed offline M8 O1--O9 static render entry.

This is the offline (dataset/review) counterpart to the Genesis
``render_m8_final_scene`` path. Genesis remains authoritative for online
robotics evaluation (reset/step/contact/sensor channel state); this entry exists to
produce the same calibrated static RGB/depth/semantic/normal dataset far faster
by routing through the shared offline renderer instead of building a Genesis
review scene.

It composes an OpenUSD presentation package from the exact O1--O9 source
layer, renders the canonical M8 camera portfolio once through a content-addressed
prepared scene, and writes the established per-view dataset tree and manifest.
No ``bpy`` or Genesis simulation run state is touched here.
"""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from time import perf_counter

from robot_cleaner.evaluation.features.policy_qualification.visual_review import (
    M8_FINAL_VIEW_IDS,
    m8_final_camera_fov,
    m8_final_camera_poses,
)
from robot_cleaner.evaluation.infrastructure.corpus.static_dataset import (
    write_static_dataset_frame,
)
from robot_cleaner.simulation.infrastructure.openusd.neighbourhood_context import (
    export_o9_neighbourhood_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8CatalogProfile,
)
from robot_cleaner.simulation.infrastructure.openusd.presentation import (
    compose_offline_render_package,
)
from robot_cleaner.simulation.infrastructure.rendering.offline import (
    OfflineRenderer,
    OfflineRenderRequest,
    RenderCamera,
    RenderFrameSnapshot,
    RenderPass,
    RenderSampleRequest,
)
from robot_cleaner.simulation.scene.features.imported_assets.textures import (
    PreparedResidentialTextureCatalog,
    prepared_catalog_digest,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

M8_FINAL_OFFLINE_RENDER_REVISION = "m8-final-o1-o9-blender-offline-v1"
DEFAULT_RESOLUTION = (1280, 720)
NEAR_PLANE_M = 0.05
FAR_PLANE_M = 220.0
STATIC_FRAME_ID = "static"


def render_m8_final_scene_offline(
    seed: int,
    profile_id: str,
    frontage_grade_deg: float,
    output_dir: Path,
    *,
    renderer: OfflineRenderer,
    texture_catalog: PreparedResidentialTextureCatalog,
    o7_asset_root: Path,
    o8_asset_root: Path,
    sky_texture_path: Path,
    o8_catalog_profile: O8CatalogProfile = O8CatalogProfile.M8_REVIEW,
    resolution: tuple[int, int] = DEFAULT_RESOLUTION,
    samples_per_pixel: int = 32,
    specification: ResidentialSceneSpec | None = None,
    view_ids: tuple[str, ...] | None = None,
) -> Path:
    """Render one O1--O9 scene through Blender and write the dataset manifest."""
    if frontage_grade_deg == 0.0:
        raise ValueError("M8_OFFLINE_RENDER_REQUIRES_NON_FLAT_FRONTAGE_GRADE")
    if resolution[0] < 320 or resolution[1] < 240:
        raise ValueError("M8_OFFLINE_RENDER_RESOLUTION_TOO_SMALL")
    selected_view_ids = view_ids or M8_FINAL_VIEW_IDS
    if len(selected_view_ids) != len(set(selected_view_ids)):
        raise ValueError("M8_OFFLINE_RENDER_VIEW_DUPLICATE")
    started = perf_counter()
    specification = _resolve_specification(
        specification, seed, profile_id, frontage_grade_deg
    )
    all_poses = m8_final_camera_poses(specification)
    unknown = set(selected_view_ids) - set(all_poses)
    if unknown:
        raise ValueError("M8_OFFLINE_RENDER_VIEW_UNKNOWN:" + ",".join(sorted(unknown)))

    output_dir.mkdir(parents=True, exist_ok=True)
    source_dir = output_dir / "source"
    export_o9_neighbourhood_openusd_stage(
        specification,
        source_dir,
        o8_asset_root=o8_asset_root,
        o7_asset_root=o7_asset_root,
        catalog_profile=o8_catalog_profile,
    )
    package = compose_offline_render_package(
        specification,
        source_openusd_stage_path=source_dir / "o9-neighbourhood.usda",
        source_sidecar_path=source_dir / "o9-neighbourhood.sidecar.json",
        texture_catalog=texture_catalog,
        sky_texture_path=sky_texture_path,
        output_dir=output_dir / "presentation",
        include_robot=False,
    )
    prepared = renderer.prepare(package, output_dir / "prepare")

    cameras = tuple(
        RenderCamera.look_at(
            camera_id=view_id,
            position_m=all_poses[view_id][0],
            look_at_m=all_poses[view_id][1],
            up=all_poses[view_id][2],
            resolution_px=resolution,
            vertical_fov_deg=m8_final_camera_fov(view_id),
            near_plane_m=NEAR_PLANE_M,
            far_plane_m=FAR_PLANE_M,
        )
        for view_id in selected_view_ids
    )
    frame = RenderFrameSnapshot(frame_id=STATIC_FRAME_ID, frame_index=0, time_s=0.0)
    request = OfflineRenderRequest(
        request_id=f"{seed}-{profile_id}-m8-offline",
        prepared_scene_id=prepared.prepared_scene_id,
        package_digest=prepared.package_digest,
        cameras=cameras,
        frames=(frame,),
        samples=tuple(
            RenderSampleRequest(
                sample_id=camera.camera_id,
                camera_id=camera.camera_id,
                frame_id=frame.frame_id,
            )
            for camera in cameras
        ),
        passes=(
            RenderPass.RGB,
            RenderPass.DEPTH,
            RenderPass.NORMAL,
            RenderPass.SEMANTIC_ID,
            RenderPass.MATERIAL_ID,
        ),
        samples_per_pixel=samples_per_pixel,
        output_dir=output_dir / "passes",
    )
    result = renderer.render(prepared, request)
    if not result.complete:
        raise RuntimeError(
            "M8_OFFLINE_RENDER_INCOMPLETE:"
            + ",".join(sorted(item.sample_id for item in result.failures))
        )

    success_by_view = {sample.camera_id: sample for sample in result.successes}
    dataset_frames = [
        write_static_dataset_frame(
            output_dir,
            success_by_view[view_id],
            view_id=view_id,
            resolution_px=resolution,
            pose=all_poses[view_id],
            vertical_fov_deg=m8_final_camera_fov(view_id),
            near_plane_m=NEAR_PLANE_M,
            far_plane_m=FAR_PLANE_M,
        )
        for view_id in selected_view_ids
    ]

    manifest = {
        "review_revision": M8_FINAL_OFFLINE_RENDER_REVISION,
        "renderer_backend_id": result.backend_id,
        "renderer_backend_version": result.backend_version,
        "renderer_worker_revision": result.worker_revision,
        "seed": seed,
        "profile_id": profile_id,
        "scene_spec_digest": _digest_json(specification.model_dump(mode="json")),
        "package_digest": package.package_digest,
        "prepared_scene_id": prepared.prepared_scene_id,
        "views": selected_view_ids,
        "passes": tuple(item.value for item in request.passes),
        "camera_poses": {view_id: all_poses[view_id] for view_id in selected_view_ids},
        "dataset_frames": dataset_frames,
        "materials": {
            "prepared_texture_catalog_digest": prepared_catalog_digest(texture_catalog),
            "catalog_revision": texture_catalog.catalog_revision,
        },
        "semantic_ids": package.semantic_ids,
        "timings_s": {
            "total": perf_counter() - started,
            "sample_workload": result.timings_s.get("sample_workload_s", 0.0),
            "cached_blend_load": result.timings_s.get("cached_blend_load_s", 0.0),
        },
        "peak_rss_bytes": result.peak_rss_bytes,
        "claim_limits": (
            "Offline Blender presentation dataset: calibrated static RGB/depth and "
            "separated semantic/normal truth. Physics, contact, job specification, motion, "
            "and policy behavior are not evaluated and remain Genesis-authoritative."
        ),
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    manifest_path = output_dir / "m8-final-review-manifest.json"
    manifest_path.write_text(
        dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest_path


def _resolve_specification(
    specification: ResidentialSceneSpec | None,
    seed: int,
    profile_id: str,
    frontage_grade_deg: float,
) -> ResidentialSceneSpec:
    if specification is None:
        return ResidentialSceneGenerator().generate(
            seed,
            profile_id,
            frontage_grade_deg=frontage_grade_deg,
        )
    if (
        specification.seed != seed
        or specification.profile_id != profile_id
        or specification.terrain_profile.frontage_grade_deg != frontage_grade_deg
    ):
        raise ValueError("M8_OFFLINE_RENDER_SPECIFICATION_IDENTITY_MISMATCH")
    return specification


def _digest_json(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
