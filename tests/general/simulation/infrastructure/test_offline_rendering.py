from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from robot_cleaner.simulation.infrastructure.rendering.offline import (
    ArtifactReferenceIdentity,
    OfflineRenderRequest,
    OfflineRenderResult,
    RenderCamera,
    RenderFrameSnapshot,
    RenderLighting,
    RenderMaterial,
    RenderPass,
    RenderPassOutput,
    RenderSampleRequest,
    RenderSampleSuccess,
    RenderScenePackage,
)


def test_render_camera_look_at_is_affine_and_deterministic() -> None:
    first = RenderCamera.look_at(
        camera_id="overview",
        position_m=(5.0, -5.0, 4.0),
        look_at_m=(0.0, 0.0, 1.0),
        up=(0.0, 0.0, 1.0),
        resolution_px=(1280, 720),
        vertical_fov_deg=46.0,
    )
    second = RenderCamera.look_at(
        camera_id="overview",
        position_m=(5.0, -5.0, 4.0),
        look_at_m=(0.0, 0.0, 1.0),
        up=(0.0, 0.0, 1.0),
        resolution_px=(1280, 720),
        vertical_fov_deg=46.0,
    )

    assert first == second
    assert first.world_frame_matrix[12:] == (0.0, 0.0, 0.0, 1.0)


def test_render_request_rejects_dangling_sample_references(tmp_path: Path) -> None:
    camera = _camera()
    with pytest.raises(ValidationError, match="SAMPLE_REFERENCE_UNKNOWN"):
        OfflineRenderRequest(
            request_id="request",
            prepared_scene_id="a" * 64,
            package_digest="b" * 64,
            cameras=(camera,),
            frames=(RenderFrameSnapshot(frame_id="zero", frame_index=0, time_s=0.0),),
            samples=(
                RenderSampleRequest(
                    sample_id="unknown", camera_id="missing", frame_id="zero"
                ),
            ),
            passes=(RenderPass.RGB,),
            samples_per_pixel=1,
            output_dir=tmp_path,
        )


def test_render_result_requires_every_sample_and_pass_exactly_once(
    tmp_path: Path,
) -> None:
    rgb = RenderPassOutput(
        pass_id=RenderPass.RGB,
        path=tmp_path / "rgb.png",
        sha256="c" * 64,
        media_type="image/png",
        dtype="uint8",
        shape=(64, 96, 3),
    )
    success = RenderSampleSuccess(
        sample_id="one",
        camera_id="camera",
        frame_id="zero",
        camera_world_frame_matrix=_camera().world_frame_matrix,
        artifacts=(rgb,),
        timings_s={},
        depth_landmarks_m=(),
    )

    with pytest.raises(ValidationError, match="PASS_ACCOUNTING_MISMATCH"):
        OfflineRenderResult(
            request_id="request",
            package_digest="a" * 64,
            prepared_scene_id="b" * 64,
            backend_id="fixture",
            backend_version="fixture",
            worker_revision="fixture",
            requested_sample_ids=("one",),
            requested_passes=(RenderPass.RGB, RenderPass.DEPTH),
            successes=(success,),
            failures=(),
            timings_s={},
            counts={},
            peak_rss_bytes=0,
        )


def test_indexed_pass_requires_a_canonical_identity_map(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="INDEX_MAPPING_INVALID"):
        RenderPassOutput(
            pass_id=RenderPass.SEMANTIC_ID,
            path=tmp_path / "semantic.exr",
            sha256="d" * 64,
            media_type="image/x-exr",
            dtype="float32",
            shape=(64, 96),
        )


def test_indexed_pass_requires_visible_mapped_pixels(tmp_path: Path) -> None:
    semantic = RenderPassOutput(
        pass_id=RenderPass.SEMANTIC_ID,
        path=tmp_path / "semantic.exr",
        sha256="d" * 64,
        media_type="image/x-exr",
        dtype="float32",
        shape=(64, 96),
        index={1: "fixture"},
    )

    with pytest.raises(ValidationError, match="INDEX_PASS_BLANK"):
        RenderSampleSuccess(
            sample_id="one",
            camera_id="camera",
            frame_id="zero",
            camera_world_frame_matrix=_camera().world_frame_matrix,
            artifacts=(semantic,),
            timings_s={},
            depth_landmarks_m=(),
        )


def test_render_package_digest_ignores_local_locations(tmp_path: Path) -> None:
    first = _package(tmp_path / "first")
    second = _package(tmp_path / "second")

    assert first.package_digest == second.package_digest


def _camera() -> RenderCamera:
    return RenderCamera.look_at(
        camera_id="camera",
        position_m=(5.0, -5.0, 4.0),
        look_at_m=(0.0, 0.0, 0.5),
        up=(0.0, 0.0, 1.0),
        resolution_px=(96, 64),
        vertical_fov_deg=50.0,
    )


def _package(root: Path) -> RenderScenePackage:
    scene_artifact = ArtifactReferenceIdentity(
        artifact_reference_id="openusd-stage", path=root / "stage.usda", sha256="a" * 64
    )
    sidecar = ArtifactReferenceIdentity(
        artifact_reference_id="sidecar", path=root / "sidecar.json", sha256="b" * 64
    )
    simulator_backend = ArtifactReferenceIdentity(
        artifact_reference_id="sky", path=root / "sky.png", sha256="c" * 64
    )
    lighting = RenderLighting(
        lighting_id="lighting",
        sky_map=simulator_backend,
        sky_strength=1.0,
        sky_rotation_deg=0.0,
        sun_rotation_deg=(0.0, 0.0, 0.0),
        sun_energy=1.0,
        sun_angle_deg=1.0,
        area_position_m=(0.0, 0.0, 1.0),
        area_energy=1.0,
        area_size_m=1.0,
    )
    data = {
        "package_revision": "test",
        "openusd_stage": scene_artifact,
        "sidecar": sidecar,
        "source_artifacts": (),
        "presentation_layers": (),
        "semantic_ids": ("fixture",),
        "semantic_prim_paths": {"fixture": "/Render/fixture"},
        "semantic_bounds_m": {"fixture": ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))},
        "materials": (_material(),),
        "semantic_materials": {"fixture": "fixture"},
        "render_profile": "ci_fast",
        "lighting": lighting,
        "claim_limits": "test only",
    }
    draft = RenderScenePackage.model_construct(
        **data, asset_closure=None, include_robot=False, package_digest="0" * 64
    )
    return RenderScenePackage(
        **data,
        asset_closure=None,
        include_robot=False,
        package_digest=draft.expected_digest,
    )


def _material() -> RenderMaterial:
    return RenderMaterial(
        material_id="fixture",
        mounting_surface_material="FIXTURE",
        base_colour=(0.5, 0.4, 0.3),
        opacity=1.0,
        roughness=0.5,
        metallic=0.0,
        emission_strength=0.0,
        visual_size_m=(1.0, 1.0),
    )
