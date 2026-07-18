"""Pinned O7 imported foliage, proxy, and provenance integration coverage."""

from pathlib import Path

from pxr import Usd, UsdGeom

from robot_cleaner.domain.procedural_environment import InteractionRole
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.openusd.assets import (
    RuntimeAssetRequest,
    prepare_runtime_asset,
    write_tiny_project_owned_runtime_fixture,
)
from robot_cleaner.simulation.openusd.stage import validate_fixture_stage
from robot_cleaner.simulation.openusd.vegetation import (
    export_o7_vegetation_stage,
    o7_proxy_semantic_ids,
    o7_visual_semantic_ids,
)
from robot_cleaner.simulation.openusd.vegetation_assets import (
    O7_VEGETATION_CATALOG_FILENAME,
    O7VegetationAssetFamily,
    O7VegetationCatalog,
    O7VegetationCatalogAsset,
    O7VegetationSourceManifest,
)

_SOURCE_MANIFEST = Path(
    "config/procedural-environments/m8-o7-imported-vegetation-v2.json"
)


def test_o7_source_manifest_pins_dense_bush_hedge_and_vine_variants() -> None:
    manifest = O7VegetationSourceManifest.model_validate_json(
        _SOURCE_MANIFEST.read_text(encoding="utf-8")
    )
    by_family = {asset.family: asset for asset in manifest.assets}

    bushes = by_family[O7VegetationAssetFamily.BUSH]
    hedges = by_family[O7VegetationAssetFamily.HEDGE]
    vines = by_family[O7VegetationAssetFamily.VINE]
    assert bushes.provider == hedges.provider == "OPENGAMEART"
    assert bushes.source_id == hedges.source_id == "free-hedges"
    assert len(bushes.archive_members) == len(hedges.archive_members) == 2
    assert bushes.archive_sha256 == hedges.archive_sha256
    assert vines.provider == "POLYHAVEN"
    assert vines.source_id == "shrub_04"
    assert vines.target_triangles_per_variant == 1200
    assert all(asset.texture_max_px == 512 for asset in manifest.assets)


def test_o7_imported_foliage_keeps_visual_meshes_separate_from_box_proxies(
    tmp_path: Path,
) -> None:
    source = tmp_path / "fixture-source.glb"
    source_digest = write_tiny_project_owned_runtime_fixture(source)
    prepared = prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="o7.test-foliage",
            source_glb=source,
            source_sha256=source_digest,
            license_id="CC0-1.0",
            source_uri="https://polyhaven.com/a/test-foliage",
            source_revision="test-fixture-v1",
            target_triangles=100,
            texture_max_px=64,
            units="m",
            up_axis="Z",
        ),
        tmp_path / "prepared",
    )
    asset_root = tmp_path / "catalog"
    asset_root.mkdir()
    catalog = O7VegetationCatalog(
        catalog_revision="test-o7-imported-foliage-v1",
        assets=(
            O7VegetationCatalogAsset(
                family=O7VegetationAssetFamily.BUSH,
                variant_id="bush.1",
                provider="POLYHAVEN",
                source_id="test-foliage",
                source_uri="https://polyhaven.com/a/test-foliage",
                source_node_name="fixture",
                prepared=prepared,
            ),
            O7VegetationCatalogAsset(
                family=O7VegetationAssetFamily.HEDGE,
                variant_id="hedge.1",
                provider="POLYHAVEN",
                source_id="test-foliage",
                source_uri="https://polyhaven.com/a/test-foliage",
                source_node_name="fixture",
                prepared=prepared,
            ),
            O7VegetationCatalogAsset(
                family=O7VegetationAssetFamily.VINE,
                variant_id="vine.1",
                provider="POLYHAVEN",
                source_id="test-foliage",
                source_uri="https://polyhaven.com/a/test-foliage",
                source_node_name="fixture",
                prepared=prepared,
            ),
        ),
    )
    (asset_root / O7_VEGETATION_CATALOG_FILENAME).write_text(
        catalog.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    scene = ResidentialSceneGenerator().generate(3, "tralee-reference-12")

    sidecar = export_o7_vegetation_stage(
        scene, tmp_path / "stage", asset_root=asset_root
    )

    stage_path = tmp_path / "stage" / "o7-vegetation.usda"
    validate_fixture_stage(stage_path, sidecar)
    entries = {entry.semantic_id: entry for entry in sidecar.entries}
    proxy_id = "reference.vegetation.hedge.front"
    proxy = entries[proxy_id]
    assert proxy_id in o7_proxy_semantic_ids(scene)
    assert proxy.interaction_role is InteractionRole.STATIC_COLLIDABLE
    assert proxy.collision_enabled
    stage = Usd.Stage.Open(str(stage_path))
    assert stage is not None
    assert UsdGeom.Cube(stage.GetPrimAtPath(proxy.geometry_prim_path))
    visual_ids = o7_visual_semantic_ids(sidecar)
    hedge_visual_ids = tuple(
        identifier
        for identifier in visual_ids
        if identifier.startswith(f"visual.{proxy_id}.")
    )
    assert 2 <= len(hedge_visual_ids) <= 6
    assert len(hedge_visual_ids) * prepared.triangle_count <= 8000
    assert "visual.boundary.east.wall.vine.1" in visual_ids
    assert all(
        entries[identifier].interaction_role is InteractionRole.KINEMATIC_VISUAL
        and not entries[identifier].collision_enabled
        for identifier in visual_ids
    )
    visual_root = stage.GetPrimAtPath(
        entries["visual.boundary.east.wall.vine.1"].prim_path
    )
    assert visual_root.GetCustomDataByKey("m8:source_uri") == (
        "https://polyhaven.com/a/test-foliage"
    )
    assert visual_root.GetCustomDataByKey("m8:collision_representation") == "none"
