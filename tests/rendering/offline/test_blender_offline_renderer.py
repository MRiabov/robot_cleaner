from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from shutil import which

import pytest
from PIL import Image, ImageStat
from pxr import Sdf, Usd, UsdGeom, UsdShade

from robot_cleaner.contracts.rendering.offline import (
    ArtifactIdentity,
    OfflineRenderRequest,
    RenderCamera,
    RenderFrameState,
    RenderLighting,
    RenderMaterial,
    RenderPass,
    RenderSampleRequest,
    RenderScenePackage,
)
from robot_cleaner.simulation.rendering.blender import BlenderOfflineRenderer

pytestmark = [
    pytest.mark.rendering,
    pytest.mark.skipif(which("blender") is None, reason="Blender is not installed"),
]


def test_blender_reuses_one_textured_scene_and_emits_aligned_passes(
    tmp_path: Path,
) -> None:
    package = _package(tmp_path)
    repository_root = Path(__file__).resolve().parents[3]
    renderer = BlenderOfflineRenderer(
        blender_executable=Path(which("blender") or "blender"),
        worker_path=repository_root / "scripts/rendering/blender_worker.py",
        cache_dir=tmp_path / "cache",
        timeout_s=180.0,
    )

    prepared = renderer.prepare(package, tmp_path / "prepare")
    cached = renderer.prepare(package, tmp_path / "cached")
    request = _request(tmp_path, prepared.prepared_scene_id, package.package_digest)
    result = renderer.render(cached, request)

    assert prepared.cache_path.is_file()
    assert not prepared.cache_hit
    assert cached.cache_hit
    assert prepared.counts["scene_imports"] == 1
    assert prepared.peak_rss_bytes > 0
    assert prepared.semantic_ids == package.semantic_ids
    assert set(prepared.semantic_bounds_m) == set(package.semantic_bounds_m)
    assert prepared.counts["reused_mesh_instances"] >= 1
    assert prepared.counts["images"] >= 1
    assert result.complete
    assert result.counts["scene_imports"] == 0
    assert result.counts["camera_objects"] == 1
    assert result.counts["successful_samples"] == 1
    success = result.successes[0]
    assert (
        max(
            abs(actual - expected)
            for actual, expected in zip(
                success.camera_matrix_world,
                request.cameras[0].matrix_world,
                strict=True,
            )
        )
        <= 1e-6
    )
    assert any(value is not None for value in success.depth_landmarks_m)
    artifacts = {artifact.pass_id: artifact for artifact in success.artifacts}
    assert set(artifacts) == set(RenderPass)
    assert set(artifacts[RenderPass.SEMANTIC_ID].index.values()) == {
        "fixture.one",
        "fixture.two",
        "terrain.site.heightfield",
    }
    assert artifacts[RenderPass.MATERIAL_ID].index
    assert set(success.semantic_pixel_counts) == {
        "fixture.one",
        "fixture.two",
        "terrain.site.heightfield",
    }
    assert success.material_pixel_counts
    with Image.open(artifacts[RenderPass.RGB].path) as image:
        assert image.size == (96, 64)
        assert max(ImageStat.Stat(image.convert("RGB")).var) > 1.0
    assert all(artifact.path.is_file() for artifact in success.artifacts)
    assert not tuple(tmp_path.rglob("*.tmp"))


def _request(
    root: Path, prepared_scene_id: str, package_digest: str
) -> OfflineRenderRequest:
    camera = RenderCamera.look_at(
        camera_id="fixture",
        position_m=(5.0, -5.0, 4.0),
        look_at_m=(0.0, 0.0, 0.5),
        up=(0.0, 0.0, 1.0),
        resolution_px=(96, 64),
        vertical_fov_deg=50.0,
    )
    return OfflineRenderRequest(
        request_id="fixture-request",
        prepared_scene_id=prepared_scene_id,
        package_digest=package_digest,
        cameras=(camera,),
        frames=(RenderFrameState(frame_id="zero", frame_index=0, time_s=0.0),),
        samples=(
            RenderSampleRequest(
                sample_id="fixture--zero",
                camera_id="fixture",
                frame_id="zero",
            ),
        ),
        passes=tuple(RenderPass),
        samples_per_pixel=1,
        output_dir=root / "render",
    )


def _package(root: Path) -> RenderScenePackage:
    stage_path = root / "fixture.usda"
    _write_stage(stage_path)
    sidecar_path = root / "fixture.sidecar.json"
    sidecar_path.write_text("{}\n", encoding="utf-8")
    sky_path = root / "sky.png"
    _write_sky(sky_path)
    semantic_ids = (
        "fixture.one",
        "fixture.two",
        "terrain.site.heightfield",
    )
    prim_paths = {
        semantic_id: f"/Render/{_escape(semantic_id)}" for semantic_id in semantic_ids
    }
    lighting = RenderLighting(
        lighting_id="fixture-overcast",
        environment_map=_identity("fixture.sky", sky_path),
        environment_strength=0.7,
        environment_rotation_deg=0.0,
        sun_rotation_deg=(28.0, -20.0, -35.0),
        sun_energy=2.0,
        sun_angle_deg=8.0,
        area_position_m=(0.0, -5.0, 8.0),
        area_energy=500.0,
        area_size_m=6.0,
    )
    data = {
        "package_revision": "fixture-v1",
        "stage": _identity("fixture.stage", stage_path),
        "sidecar": _identity("fixture.sidecar", sidecar_path),
        "asset_closure": None,
        "source_artifacts": (),
        "presentation_layers": (),
        "semantic_ids": semantic_ids,
        "semantic_prim_paths": prim_paths,
        "semantic_bounds_m": {
            "fixture.one": ((-1.5, -0.5, 0.0), (-0.5, 0.5, 1.0)),
            "fixture.two": ((0.5, -0.5, 0.0), (1.5, 0.5, 1.0)),
            "terrain.site.heightfield": ((-3.0, -3.0, -0.1), (3.0, 3.0, 0.0)),
        },
        "materials": (
            RenderMaterial(
                material_id="fixture",
                surface_material="FIXTURE",
                base_colour=(0.72, 0.23, 0.12),
                opacity=1.0,
                roughness=0.45,
                metallic=0.0,
                emission_strength=0.0,
                visual_size_m=(1.0, 1.0),
            ),
            RenderMaterial(
                material_id="glass",
                surface_material="GLASS",
                base_colour=(0.78, 0.9, 0.96),
                opacity=1.0,
                roughness=0.12,
                metallic=0.0,
                emission_strength=0.0,
                visual_size_m=(1.0, 1.0),
            ),
        ),
        "semantic_materials": {
            "fixture.one": "fixture",
            "fixture.two": "glass",
            "terrain.site.heightfield": "fixture",
        },
        "render_profile": "ci_fast",
        "lighting": lighting,
        "include_robot": False,
        "claim_boundary": "fixture presentation only",
    }
    draft = RenderScenePackage.model_construct(**data, package_digest="0" * 64)
    return RenderScenePackage(**data, package_digest=draft.expected_digest)


def _write_stage(path: Path) -> None:
    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    root = UsdGeom.Xform.Define(stage, "/Render")
    stage.SetDefaultPrim(root.GetPrim())
    material = UsdShade.Material.Define(stage, "/Render/Materials/fixture")
    shader = UsdShade.Shader.Define(stage, "/Render/Materials/fixture/preview")
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(
        (0.72, 0.23, 0.12)
    )
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.45)
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
    for semantic_id, x_m in (("fixture.one", -1.0), ("fixture.two", 1.0)):
        owner = UsdGeom.Xform.Define(stage, f"/Render/{_escape(semantic_id)}")
        owner.GetPrim().SetCustomDataByKey("renderer:semantic_id", semantic_id)
        owner.AddTranslateOp().Set((x_m, 0.0, 0.5))
        cube = UsdGeom.Cube.Define(stage, f"{owner.GetPath()}/geometry")
        cube.GetSizeAttr().Set(1.0)
        UsdShade.MaterialBindingAPI.Apply(cube.GetPrim()).Bind(material)
    terrain_id = "terrain.site.heightfield"
    terrain = UsdGeom.Xform.Define(stage, f"/Render/{_escape(terrain_id)}")
    terrain.GetPrim().SetCustomDataByKey("renderer:semantic_id", terrain_id)
    terrain.AddTranslateOp().Set((0.0, 0.0, -0.05))
    ground = UsdGeom.Cube.Define(stage, f"{terrain.GetPath()}/geometry")
    ground.GetSizeAttr().Set(2.0)
    ground.AddScaleOp().Set((3.0, 3.0, 0.05))
    UsdShade.MaterialBindingAPI.Apply(ground.GetPrim()).Bind(material)
    stage.GetRootLayer().Save()


def _write_sky(path: Path) -> None:
    image = Image.new("RGB", (64, 32))
    for y in range(image.height):
        colour = (90 + y, 120 + y, 155 + y)
        for x in range(image.width):
            image.putpixel((x, y), colour)
    image.save(path)


def _identity(artifact_id: str, path: Path) -> ArtifactIdentity:
    return ArtifactIdentity(
        artifact_id=artifact_id,
        path=path.resolve(),
        sha256=sha256(path.read_bytes()).hexdigest(),
    )


def _escape(semantic_id: str) -> str:
    return "s_" + semantic_id.encode("utf-8").hex()
