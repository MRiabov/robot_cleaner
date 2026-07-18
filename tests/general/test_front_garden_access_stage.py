"""O5 front-garden/access stage selection coverage."""

from pathlib import Path

from robot_cleaner.domain.procedural_environment import InteractionRole
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.openusd.assets import (
    RuntimeAssetRequest,
    prepare_runtime_asset,
    write_tiny_project_owned_runtime_fixture,
)
from robot_cleaner.simulation.openusd.front_garden_access import (
    export_o5_front_garden_access_stage,
)
from robot_cleaner.simulation.openusd.grass_model import (
    GRASS_MODEL_CATALOG_REVISION,
    GRASS_MODEL_TAG,
    PreparedGrassModel,
)
from robot_cleaner.simulation.openusd.imported_assets import (
    export_o8_imported_assets_stage,
    without_modeled_grass,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import O8CatalogProfile
from robot_cleaner.simulation.openusd.stage import validate_fixture_stage


def test_o5_stage_keeps_front_access_in_its_actual_house_and_street_context(
    tmp_path: Path,
) -> None:
    """A gate or boundary never becomes an isolated box-review stage."""
    specification = ResidentialSceneGenerator().generate(
        3012, "dublin-raised-basement-terrace"
    )

    sidecar = export_o5_front_garden_access_stage(specification, tmp_path)

    validate_fixture_stage(tmp_path / "o5-front-garden-access.usda", sidecar)
    identifiers = {entry.semantic_id for entry in sidecar.entries}
    assert {
        "site.road",
        "house.main",
        "house.door.front.threshold",
        "terrain.driveway",
        "terrain.entrance-path",
        "access.side-gate",
        "boundary.front-wall",
        "boundary.west.front-wall",
        "boundary.east.wall",
        "garden.bed",
        "garden.retaining-edge",
    } <= identifiers
    assert (
        not {
            "rear.shed",
            "tree.front.trunk",
            "vehicle.customer",
            "clutter.1",
        }
        & identifiers
    )


def test_no_drive_variant_removes_driveway_and_restores_public_surfaces(
    tmp_path: Path,
) -> None:
    """No-drive is physical absence, never a narrow hardstanding with a new tag."""
    specification = ResidentialSceneGenerator().generate(
        4, "dublin-mixed-lawn-drive-row"
    )

    assert specification.topology.drive_variant == "NONE"
    identifiers = {item.semantic_id for item in specification.objects}
    assert "terrain.driveway" not in identifiers
    assert "site.driveway.crossing" not in identifiers
    for prefix in ("site.kerb", "site.footpath", "site.verge"):
        members = [
            item
            for item in specification.objects
            if item.semantic_id.startswith(prefix)
        ]
        assert members
        assert all(item.geometry.size_x_m > 0.0 for item in members)

    sidecar = export_o5_front_garden_access_stage(specification, tmp_path)
    assert "terrain.driveway" not in {entry.semantic_id for entry in sidecar.entries}


def test_o5_stage_references_imported_grass_meshes_as_visual_only(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.glb"
    source_sha256 = write_tiny_project_owned_runtime_fixture(source)
    asset = prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="m8.grass-test",
            source_glb=source,
            source_sha256=source_sha256,
            license_id="CC0-1.0",
            source_uri="https://polyhaven.com/a/grass_medium_01",
            source_revision="test-fixture",
            target_triangles=24,
            texture_max_px=256,
        ),
        tmp_path / "prepared",
    )
    grass_model = PreparedGrassModel(
        catalog_revision=GRASS_MODEL_CATALOG_REVISION,
        polyhaven_id="grass_medium_01",
        source_page="https://polyhaven.com/a/grass_medium_01",
        authors=("Rico Cilliers", "Rob Tuytel"),
        license_id="CC0-1.0",
        alpha_url="https://dl.polyhaven.org/grass-medium-alpha.png",
        alpha_md5="6b5b251ef1ca9a69ab9f49def66d758a",
        source_node_names=("grass_medium_01_small_a_LOD0",),
        tile_size_m=1.15,
        tile_tuft_count=121,
        instance_scale_min=1.0,
        instance_scale_max=1.0,
        scatter_seed=20260718,
        asset=asset,
    )
    specification = ResidentialSceneGenerator().generate(
        0, "dublin-raised-basement-terrace"
    )

    sidecar = export_o5_front_garden_access_stage(
        specification, tmp_path / "stage", grass_model=grass_model
    )
    grass_entries = tuple(
        entry for entry in sidecar.entries if ".grass-model." in entry.semantic_id
    )

    assert grass_entries
    assert all(entry.geometry_form == "mesh" for entry in grass_entries)
    assert all(
        entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
        for entry in grass_entries
    )
    assert all(not entry.collision_enabled for entry in grass_entries)
    validate_fixture_stage(tmp_path / "stage" / "o5-front-garden-access.usda", sidecar)

    integrated = export_o8_imported_assets_stage(
        specification,
        tmp_path / "integrated",
        catalog_profile=O8CatalogProfile.CI_FIXTURE,
        grass_model=grass_model,
        complete_property_context=True,
    )
    integrated_ids = {entry.semantic_id for entry in integrated.entries}
    expected_ids = {
        (
            f"asset.{item.semantic_id}"
            if item.kind.value in {"VEHICLE", "BICYCLE", "BIN", "CLUTTER"}
            else item.semantic_id
        )
        for item in specification.objects
    }
    assert integrated_ids == expected_ids
    assert {entry.semantic_id for entry in grass_entries} <= integrated_ids


def test_complete_context_can_omit_only_modeled_grass() -> None:
    specification = ResidentialSceneGenerator().generate(
        0, "dublin-raised-basement-terrace"
    )
    grass_ids = {
        item.semantic_id
        for item in specification.objects
        if GRASS_MODEL_TAG in item.tags
    }

    filtered = without_modeled_grass(specification)

    assert grass_ids
    assert len(filtered.objects) == len(specification.objects) - len(grass_ids)
    assert grass_ids.isdisjoint(item.semantic_id for item in filtered.objects)
