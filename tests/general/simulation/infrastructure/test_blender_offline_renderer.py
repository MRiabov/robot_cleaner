from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from subprocess import CalledProcessError

import pytest

from robot_cleaner.simulation.infrastructure.rendering.blender import (
    BLENDER_BACKEND_ID,
    BlenderOfflineRenderer,
    BlenderPrepareError,
)
from robot_cleaner.simulation.infrastructure.rendering.offline import (
    ArtifactReferenceIdentity,
    OfflineRenderRequest,
    PreparedRenderScene,
    RenderCamera,
    RenderFailureCode,
    RenderFrameSnapshot,
    RenderLighting,
    RenderMaterial,
    RenderPass,
    RenderSampleRequest,
    RenderScenePackage,
    canonical_digest,
)


def test_prepare_reuses_the_content_addressed_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = _package(tmp_path)
    worker = _write(tmp_path / "worker.py", "worker")
    renderer = BlenderOfflineRenderer(
        blender_executable=Path("blender"),
        worker_path=worker,
        cache_dir=tmp_path / "cache",
    )

    def fixed_blender_version(_self: BlenderOfflineRenderer) -> str:
        return "Blender 5.2.0"

    monkeypatch.setattr(
        BlenderOfflineRenderer, "_blender_version", fixed_blender_version
    )
    key = canonical_digest(
        {
            "backend_id": BLENDER_BACKEND_ID,
            "blender_version": "Blender 5.2.0",
            "worker_sha256": _digest(worker),
            "package_digest": package.package_digest,
        }
    )
    cache = _write(tmp_path / "cache" / f"{key}.blend", "cached")
    metadata = PreparedRenderScene(
        prepared_scene_id=key,
        package_digest=package.package_digest,
        cache_key=key,
        cache_path=cache.resolve(),
        cache_sha256=_digest(cache),
        cache_hit=False,
        backend_id=BLENDER_BACKEND_ID,
        backend_version="Blender 5.2.0",
        worker_revision=_digest(worker),
        semantic_ids=("fixture",),
        semantic_bounds_m={"fixture": ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))},
        timings_s={"cold_usd_import_s": 1.0},
        counts={"scene_imports": 1},
        peak_rss_bytes=1024,
    )
    cache.with_suffix(".json").write_text(
        metadata.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    prepared = renderer.prepare(package, tmp_path / "work")

    assert prepared.cache_hit
    assert prepared.cache_path == cache.resolve()
    assert prepared.prepared_scene_id == key


def test_prepare_rejects_a_changed_source_artifact(tmp_path: Path) -> None:
    package = _package(tmp_path)
    package.openusd_stage.path.write_text("changed", encoding="utf-8")
    renderer = BlenderOfflineRenderer(
        blender_executable=Path("blender"),
        worker_path=_write(tmp_path / "worker.py", "worker"),
        cache_dir=tmp_path / "cache",
    )

    with pytest.raises(BlenderPrepareError, match="RENDER_PASS_MISMATCH"):
        renderer.prepare(package, tmp_path / "work")


def test_missing_cache_fails_every_requested_sample(tmp_path: Path) -> None:
    prepared = _prepared(tmp_path / "missing.blend")
    request = _request(tmp_path)
    renderer = BlenderOfflineRenderer(
        blender_executable=Path("blender"),
        worker_path=_write(tmp_path / "worker.py", "worker"),
        cache_dir=tmp_path / "cache",
    )

    result = renderer.render(prepared, request)

    assert not result.complete
    assert tuple(item.sample_id for item in result.failures) == ("one", "two")
    assert {item.code for item in result.failures} == {RenderFailureCode.CACHE_MISSING}


def test_failed_worker_execution_preserves_complete_accounting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = _write(tmp_path / "scene.blend", "cache")
    prepared = _prepared(cache)
    request = _request(tmp_path)
    renderer = BlenderOfflineRenderer(
        blender_executable=Path("blender"),
        worker_path=_write(tmp_path / "worker.py", "worker"),
        cache_dir=tmp_path / "cache",
    )

    def fail(_self: BlenderOfflineRenderer, _config_path: Path) -> None:
        raise CalledProcessError(
            17, ("blender",), output="worker stdout", stderr="worker boom"
        )

    monkeypatch.setattr(BlenderOfflineRenderer, "_invoke", fail)
    result = renderer.render(prepared, request)

    assert len(result.failures) == 2
    assert all("worker boom" in item.detail for item in result.failures)
    assert {item.code for item in result.failures} == {
        RenderFailureCode.BACKEND_EXECUTION_FAILED
    }


def _request(tmp_path: Path) -> OfflineRenderRequest:
    camera = RenderCamera.look_at(
        camera_id="camera",
        position_m=(5.0, -5.0, 4.0),
        look_at_m=(0.0, 0.0, 0.5),
        up=(0.0, 0.0, 1.0),
        resolution_px=(96, 64),
        vertical_fov_deg=50.0,
    )
    frames = (
        RenderFrameSnapshot(frame_id="zero", frame_index=0, time_s=0.0),
        RenderFrameSnapshot(frame_id="one", frame_index=1, time_s=1.0 / 30.0),
    )
    return OfflineRenderRequest(
        request_id="request",
        prepared_scene_id="a" * 64,
        package_digest="b" * 64,
        cameras=(camera,),
        frames=frames,
        samples=(
            RenderSampleRequest(sample_id="one", camera_id="camera", frame_id="zero"),
            RenderSampleRequest(sample_id="two", camera_id="camera", frame_id="one"),
        ),
        passes=(RenderPass.RGB,),
        samples_per_pixel=1,
        output_dir=tmp_path / "output",
    )


def _prepared(cache_path: Path) -> PreparedRenderScene:
    return PreparedRenderScene(
        prepared_scene_id="a" * 64,
        package_digest="b" * 64,
        cache_key="a" * 64,
        cache_path=cache_path,
        cache_sha256="c" * 64,
        cache_hit=True,
        backend_id=BLENDER_BACKEND_ID,
        backend_version="Blender 5.2.0",
        worker_revision="worker",
        semantic_ids=(),
        semantic_bounds_m={},
        timings_s={},
        counts={},
        peak_rss_bytes=0,
    )


def _package(tmp_path: Path) -> RenderScenePackage:
    openusd_stage = _identity(
        "openusd-stage", _write(tmp_path / "stage.usda", "openusd-stage")
    )
    sidecar = _identity("sidecar", _write(tmp_path / "sidecar.json", "{}"))
    sky = _identity("sky", _write(tmp_path / "sky.png", "sky"))
    lighting = RenderLighting(
        lighting_id="lighting",
        sky_map=sky,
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
        "openusd_stage": openusd_stage,
        "sidecar": sidecar,
        "source_artifacts": (),
        "presentation_layers": (),
        "semantic_ids": ("fixture",),
        "semantic_prim_paths": {"fixture": "/Render/fixture"},
        "semantic_bounds_m": {"fixture": ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))},
        "materials": (
            RenderMaterial(
                material_id="fixture",
                mounting_surface_material="FIXTURE",
                base_colour=(0.5, 0.4, 0.3),
                opacity=1.0,
                roughness=0.5,
                metallic=0.0,
                emission_strength=0.0,
                visual_size_m=(1.0, 1.0),
            ),
        ),
        "semantic_materials": {"fixture": "fixture"},
        "render_profile": "ci_fast",
        "lighting": lighting,
        "claim_limits": "test",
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


def _identity(artifact_reference_id: str, path: Path) -> ArtifactReferenceIdentity:
    return ArtifactReferenceIdentity(
        artifact_reference_id=artifact_reference_id,
        path=path.resolve(),
        sha256=_digest(path),
    )


def _write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
