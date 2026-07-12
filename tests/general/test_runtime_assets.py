"""P4 deterministic GLB preparation and derived USD-layer evidence."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false

from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest
import trimesh
from PIL import Image
from pxr import Usd, UsdGeom

from robot_cleaner.domain.procedural_environment import InteractionRole
from robot_cleaner.simulation.openusd.assets import (
    CollisionRepresentation,
    MaterialCatalogEntry,
    RuntimeAssetRequest,
    RuntimeAssetCatalogEntry,
    RuntimeRenderProfile,
    prepare_runtime_asset,
    runtime_profile_manifest,
)


def _source_glb(path: Path) -> str:
    mesh = trimesh.creation.box(extents=(1.0, 0.5, 0.25))
    mesh.visual = trimesh.visual.TextureVisuals(
        uv=np.tile(np.array(((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))), (3, 1))[
            : len(mesh.vertices)
        ],
        image=Image.new("RGB", (2, 2), "#8b5a2b"),
    )
    mesh.export(path, file_type="glb")
    return sha256(path.read_bytes()).hexdigest()


def test_prepared_glb_and_derived_usd_preserve_mesh_bounds_uv_and_material_slot(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.glb"
    request = RuntimeAssetRequest(
        asset_id="fixture.textured-box",
        source_glb=source,
        source_sha256=_source_glb(source),
        license_id="PROJECT-OWNED",
        target_triangles=12,
    )

    first = prepare_runtime_asset(request, tmp_path / "first")
    second = prepare_runtime_asset(request, tmp_path / "second")

    assert first.triangle_count == second.triangle_count == 12
    assert first.has_uv and second.has_uv
    assert first.bounds_min_m == second.bounds_min_m == (-0.5, -0.25, -0.125)
    assert first.bounds_max_m == second.bounds_max_m == (0.5, 0.25, 0.125)
    stage = Usd.Stage.Open(str(first.usd_layer))
    assert stage
    mesh = UsdGeom.Mesh(stage.GetPrimAtPath("/Asset/mesh"))
    assert len(mesh.GetPointsAttr().Get()) == first.vertex_count
    assert UsdGeom.PrimvarsAPI(mesh).GetPrimvar("st").IsDefined()


def test_asset_preparation_rejects_invalid_license_hash_and_missing_uv(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.glb"
    digest = _source_glb(source)
    request = RuntimeAssetRequest(
        asset_id="fixture.textured-box",
        source_glb=source,
        source_sha256=digest,
        license_id="UNKNOWN",
        target_triangles=12,
    )
    with pytest.raises(ValueError, match="ASSET_UNKNOWN_LICENSE"):
        prepare_runtime_asset(request, tmp_path / "output")
    with pytest.raises(ValueError, match="ASSET_SOURCE_HASH_MISMATCH"):
        prepare_runtime_asset(
            request.model_copy(
                update={"license_id": "PROJECT-OWNED", "source_sha256": "0" * 64}
            ),
            tmp_path / "output",
        )
    no_uv = tmp_path / "no-uv.glb"
    trimesh.creation.box().export(no_uv, file_type="glb")
    with pytest.raises(ValueError, match="ASSET_MISSING_UV"):
        prepare_runtime_asset(
            RuntimeAssetRequest(
                asset_id="fixture.no-uv",
                source_glb=no_uv,
                source_sha256=sha256(no_uv.read_bytes()).hexdigest(),
                license_id="PROJECT-OWNED",
                target_triangles=12,
            ),
            tmp_path / "output-no-uv",
        )


def test_asset_catalog_requires_collision_to_follow_the_interaction_role(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.glb"
    prepared = prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="fixture.textured-box",
            source_glb=source,
            source_sha256=_source_glb(source),
            license_id="PROJECT-OWNED",
            target_triangles=12,
        ),
        tmp_path / "prepared",
    )
    material = MaterialCatalogEntry(
        material_id="neutral.fixture",
        family="neutral",
        base_colour=(0.5, 0.5, 0.5),
        texture_max_px=512,
    )
    valid = RuntimeAssetCatalogEntry(
        asset=prepared,
        material=material,
        profile=RuntimeRenderProfile.CI_FAST,
        interaction_role=InteractionRole.STATIC_COLLIDABLE,
        collision_representation=CollisionRepresentation.RUNTIME_MESH,
    )
    assert valid.asset.runtime_glb.is_file()
    with pytest.raises(ValueError, match="ASSET_VISUAL_ONLY_COLLISION_FORBIDDEN"):
        RuntimeAssetCatalogEntry(
            asset=prepared,
            material=material,
            profile=RuntimeRenderProfile.REVIEW,
            interaction_role=InteractionRole.KINEMATIC_VISUAL,
            collision_representation=CollisionRepresentation.RUNTIME_MESH,
        )


def test_profile_manifests_have_all_required_material_families_and_stable_budgets() -> (
    None
):
    manifests = tuple(
        runtime_profile_manifest(profile) for profile in RuntimeRenderProfile
    )

    assert {manifest.profile for manifest in manifests} == set(RuntimeRenderProfile)
    for manifest in manifests:
        assert {material.family for material in manifest.materials} == {
            "facade",
            "roof",
            "glass",
            "hard-ground",
            "soft-ground",
            "neutral",
        }
        assert set(manifest.diagnostics) == {
            "normal",
            "semantic-id",
            "collision",
            "edge",
        }
    assert runtime_profile_manifest(RuntimeRenderProfile.CI_FAST).texture_max_px == 512
    assert runtime_profile_manifest(RuntimeRenderProfile.REVIEW).texture_max_px == 1024
