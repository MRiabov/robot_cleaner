"""Pinned O7 imported foliage, proxy, and provenance integration coverage."""

from pathlib import Path

from pxr import Usd, UsdGeom

from robot_cleaner.simulation.infrastructure.openusd.assets import (
    RuntimeAssetRequest,
    prepare_runtime_asset,
    write_tiny_project_owned_runtime_fixture,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.vegetation import (
    export_o7_vegetation_openusd_stage,
    load_o7_runtime_textures,
    o7_occluded_foliage_visual_ids,
    o7_proxy_semantic_ids,
    o7_visual_semantic_ids,
)
from robot_cleaner.simulation.infrastructure.openusd.vegetation_assets import (
    O7_VEGETATION_CATALOG_FILENAME,
    O7VegetationAssetFamily,
    O7VegetationCatalog,
    O7VegetationCatalogAsset,
    O7VegetationSourceManifest,
    _catalog_member_path,
    foliage_placements,
)
from robot_cleaner.simulation.scene.features.vegetation.models import (
    VegetationGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import InteractionRole

_SOURCE_MANIFEST = Path(
    "config/procedural-environments/m8-o7-imported-vegetation-v2.json"
)


def test_o7_catalog_members_rebase_to_a_relocated_catalog_root(tmp_path: Path) -> None:
    relocated = tmp_path / "relocated"
    member = relocated / "prepared" / "hedge.1" / "hedge.runtime.glb"
    member.parent.mkdir(parents=True)
    member.write_bytes(b"portable-runtime-mesh")

    resolved = _catalog_member_path(
        relocated,
        Path("artifacts/original/catalog/prepared/hedge.1/hedge.runtime.glb"),
    )

    assert resolved == member


def test_o7_source_manifest_pins_dense_bush_hedge_and_vine_variants() -> None:
    manifest = O7VegetationSourceManifest.model_validate_json(
        _SOURCE_MANIFEST.read_text(encoding="utf-8")
    )
    by_family = {asset.family: asset for asset in manifest.assets}

    bushes = by_family[O7VegetationAssetFamily.BUSH]
    hedges = by_family[O7VegetationAssetFamily.HEDGE]
    vines = by_family[O7VegetationAssetFamily.VINE]
    assert bushes.upstream_source == hedges.upstream_source == "OPENGAMEART"
    assert bushes.source_id == hedges.source_id == "free-hedges"
    assert len(bushes.archive_members) == len(hedges.archive_members) == 2
    assert bushes.archive_sha256 == hedges.archive_sha256
    assert vines.upstream_source == "POLYHAVEN"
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
                upstream_source="POLYHAVEN",
                source_id="test-foliage",
                source_uri="https://polyhaven.com/a/test-foliage",
                source_node_name="fixture",
                prepared=prepared,
            ),
            O7VegetationCatalogAsset(
                family=O7VegetationAssetFamily.HEDGE,
                variant_id="hedge.1",
                upstream_source="POLYHAVEN",
                source_id="test-foliage",
                source_uri="https://polyhaven.com/a/test-foliage",
                source_node_name="fixture",
                prepared=prepared,
            ),
            O7VegetationCatalogAsset(
                family=O7VegetationAssetFamily.VINE,
                variant_id="vine.1",
                upstream_source="POLYHAVEN",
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

    hedge = next(
        item
        for item in scene.objects
        if item.semantic_id == "reference.vegetation.hedge.front"
    )
    hedge_geometry = hedge.geometry
    assert isinstance(hedge_geometry, VegetationGeometry)
    placements = foliage_placements(
        hedge_geometry,
        (catalog.assets[1],),
        hedge=True,
        variation_seed=hedge_geometry.variation_seed,
    )
    assert len(placements) == 6
    assert len({placement.center_m[0] for placement in placements}) == 3
    assert len({placement.center_m[1] for placement in placements}) == 2
    shrub = next(
        item
        for item in scene.objects
        if item.semantic_id.startswith("reference.vegetation.shrub.")
    )
    shrub_geometry = shrub.geometry
    assert isinstance(shrub_geometry, VegetationGeometry)
    shrub_placements = foliage_placements(
        shrub_geometry,
        (catalog.assets[0],),
        hedge=False,
        variation_seed=shrub_geometry.variation_seed,
    )
    assert len(shrub_placements) == 3
    assert len({placement.yaw_deg % 180 for placement in shrub_placements}) == 3

    sidecar = export_o7_vegetation_openusd_stage(
        scene, tmp_path / "openusd-stage", asset_root=asset_root
    )

    openusd_stage_path = tmp_path / "openusd-stage" / "o7-vegetation.usda"
    validate_fixture_openusd_stage(openusd_stage_path, sidecar)
    entries = {entry.semantic_id: entry for entry in sidecar.entries}
    proxy_id = "reference.vegetation.hedge.front"
    proxy = entries[proxy_id]
    assert proxy_id in o7_proxy_semantic_ids(scene)
    assert proxy.interaction_role is InteractionRole.STATIC_COLLIDABLE
    assert proxy.collision_enabled
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    assert openusd_stage is not None
    assert UsdGeom.Cube(openusd_stage.GetPrimAtPath(proxy.geometry_prim_path))
    visual_ids = o7_visual_semantic_ids(sidecar)
    occluded_ids = o7_occluded_foliage_visual_ids(sidecar)
    hedge_leaf_ids = tuple(
        identifier
        for identifier in visual_ids
        if identifier.startswith(f"visual.{proxy_id}.")
        and ".foliage-core" not in identifier
    )
    hedge_core_ids = tuple(
        identifier
        for identifier in visual_ids
        if identifier == f"visual.{proxy_id}.foliage-core"
    )
    assert len(hedge_leaf_ids) == 6
    assert len(hedge_core_ids) == 1
    assert occluded_ids.issuperset(hedge_leaf_ids)
    assert occluded_ids.isdisjoint(hedge_core_ids)
    assert "visual.job_site_edge.east.wall.vine.1" not in occluded_ids
    assert len(hedge_leaf_ids) * prepared.triangle_count <= 8000
    assert "visual.job_site_edge.east.wall.vine.1" in visual_ids
    assert all(
        entries[identifier].interaction_role is InteractionRole.KINEMATIC_VISUAL
        and not entries[identifier].collision_enabled
        for identifier in visual_ids
    )
    for identifier in hedge_core_ids:
        core_mesh = UsdGeom.Mesh(
            openusd_stage.GetPrimAtPath(entries[identifier].geometry_prim_path)
        )
        assert core_mesh
        assert len(core_mesh.GetPointsAttr().Get()) > 8
        core_root = openusd_stage.GetPrimAtPath(entries[identifier].prim_path)
        assert core_root.GetCustomDataByKey("m8:collision_representation") == "none"
    visual_root = openusd_stage.GetPrimAtPath(
        entries["visual.job_site_edge.east.wall.vine.1"].prim_path
    )
    assert visual_root.GetCustomDataByKey("m8:source_uri") == (
        "https://polyhaven.com/a/test-foliage"
    )
    assert visual_root.GetCustomDataByKey("m8:collision_representation") == "none"
    runtime_textures = load_o7_runtime_textures(asset_root)
    assert runtime_textures[prepared.runtime_glb_sha256] == (
        prepared.base_colour_texture.texture_path
    )
