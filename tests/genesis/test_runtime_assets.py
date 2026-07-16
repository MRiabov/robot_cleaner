"""Genesis proof for the prepared GLB runtime asset path."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false

from hashlib import sha256
from json import loads
from pathlib import Path

import numpy as np
import pytest
import trimesh
from PIL import Image
from pxr import Usd

from robot_cleaner.simulation.genesis.environment.assets.review import (
    render_composed_runtime_asset_reference,
    render_prepared_runtime_asset,
    render_prepared_runtime_asset_review,
    runtime_asset_review_camera_poses,
)
from robot_cleaner.simulation.openusd.assets import (
    PreparedRuntimeAsset,
    RuntimeAssetRequest,
    compose_asset_reference,
    prepare_runtime_asset,
)

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


def _prepared(tmp_path: Path) -> PreparedRuntimeAsset:
    source = tmp_path / "source.glb"
    mesh = trimesh.creation.box(extents=(1.0, 0.5, 0.25))
    mesh.unmerge_vertices()
    texture = Image.new("RGB", (2, 2))
    texture.putdata(((210, 80, 30), (35, 125, 210), (35, 125, 210), (210, 80, 30)))
    mesh.visual = trimesh.visual.TextureVisuals(
        uv=np.tile(
            np.array(
                ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 0.0), (1.0, 1.0), (0.0, 1.0))
            ),
            (6, 1),
        ),
        image=texture,
    )
    mesh.export(source, file_type="glb")
    return prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="fixture.textured-box",
            source_glb=source,
            source_sha256=sha256(source.read_bytes()).hexdigest(),
            license_id="PROJECT-OWNED",
            source_uri="project://m8/fixtures/textured-box",
            source_revision="fixture-v1",
            target_triangles=12,
            texture_max_px=1024,
        ),
        tmp_path / "prepared",
    )


def test_asset_review_cameras_frame_the_prepared_mesh_bounds(tmp_path: Path) -> None:
    prepared = _prepared(tmp_path)

    poses = runtime_asset_review_camera_poses(prepared)

    minimum = np.asarray(prepared.bounds_min_m)
    maximum = np.asarray(prepared.bounds_max_m)
    centre = (minimum + maximum) / 2.0 + np.asarray((0.0, 0.0, 0.5))
    assert set(poses) == {"front", "side", "perspective-north-east"}
    assert poses["front"][0][1] < minimum[1]
    assert poses["side"][0][0] > maximum[0]
    assert np.allclose(poses["front"][1], centre)


@pytest.mark.genesis_case("runtime-asset-direct", "runtime-asset-composed")
def test_genesis_renders_the_exact_prepared_glb_and_composed_stage_references_usd_layer(
    tmp_path: Path,
) -> None:
    prepared = _prepared(tmp_path)
    manifest_path = render_prepared_runtime_asset(prepared, tmp_path / "render")
    manifest = loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["runtime_glb_sha256"] == prepared.runtime_glb_sha256
    assert manifest["collision_representation"] == "runtime_mesh"
    direct_image = tmp_path / "render" / "fixture.textured-box-runtime.png"
    assert direct_image.is_file()
    composed = compose_asset_reference(prepared, tmp_path / "composed.usda", "fixture")
    stage = Usd.Stage.Open(str(composed))
    assert stage
    references = stage.GetPrimAtPath("/M8/fixture").GetMetadata("references")
    assert str(prepared.usd_layer) in str(references)
    usd_manifest_path = render_composed_runtime_asset_reference(
        prepared, tmp_path / "usd-render"
    )
    usd_manifest = loads(usd_manifest_path.read_text(encoding="utf-8"))
    assert usd_manifest["derived_usd_layer_sha256"] == prepared.usd_layer_sha256
    assert usd_manifest["collision_representation"] == "runtime_mesh"
    assert usd_manifest["genesis_binding"] == "validated-usd-reference-runtime-glb"
    referenced_image = tmp_path / "usd-render" / "fixture.textured-box-usd-runtime.png"
    assert referenced_image.is_file()
    assert np.array_equal(
        np.asarray(Image.open(direct_image)), np.asarray(Image.open(referenced_image))
    )


def test_genesis_rejects_tampered_or_over_budget_prepared_runtime_mesh(
    tmp_path: Path,
) -> None:
    prepared = _prepared(tmp_path)
    with pytest.raises(ValueError, match="ASSET_RUNTIME_TRIANGLE_BUDGET_EXCEEDED"):
        render_prepared_runtime_asset(
            prepared.model_copy(update={"target_triangles": 11}),
            tmp_path / "over-budget",
        )
    prepared.runtime_glb.write_bytes(prepared.runtime_glb.read_bytes() + b"tampered")
    with pytest.raises(ValueError, match="ASSET_RUNTIME_HASH_MISMATCH"):
        render_prepared_runtime_asset(prepared, tmp_path / "tampered")


@pytest.mark.genesis_case("runtime-asset-review")
def test_genesis_runtime_asset_review_writes_hash_bound_actual_render_passes(
    tmp_path: Path,
) -> None:
    prepared = _prepared(tmp_path)

    manifest_path = render_prepared_runtime_asset_review(
        prepared, tmp_path / "review", resolution=(160, 120)
    )

    manifest = loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["review_status"] == "PENDING_VISUAL_INSPECTION"
    assert manifest["runtime_glb_sha256"] == prepared.runtime_glb_sha256
    assert manifest["usd_layer_sha256"] == prepared.usd_layer_sha256
    assert manifest["render_materialization"] == {
        "entity_kind": "KINEMATIC_VISUAL",
        "collision_enabled": False,
        "claim_boundary": "visual geometry review only",
    }
    assert set(manifest["views"]) == {"front", "side", "perspective-north-east"}
    assert set(manifest["passes"]) == {
        "shaded",
        "semantic-id",
        "collision",
        "normal",
        "edge",
        "world-bounds",
    }
    assert len(manifest["artifact_digests"]) == 18
    for filename, digest in manifest["artifact_digests"].items():
        artifact = manifest_path.parent / filename
        assert artifact.is_file()
        assert sha256(artifact.read_bytes()).hexdigest() == digest
    assert np.any(
        np.asarray(Image.open(manifest_path.parent / "front-shaded.png")) != 0
    )
