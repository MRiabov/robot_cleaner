"""O8 catalog provenance, coverage and generic composition contracts."""

from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest
from pxr import Usd, UsdGeom

from robot_cleaner.scene.model.residential.environment import SceneValidationReason
from robot_cleaner.simulation.environment.residential.generation.site import (
    ResidentialSceneGenerator,
    SceneValidator,
)
from robot_cleaner.simulation.openusd.imported_assets import (
    O8_DYNAMIC_SPAWN_CLEARANCE_HEIGHT_RATIO,
    O8_DYNAMIC_SPAWN_CLEARANCE_MINIMUM_M,
    export_o8_catalog_stage,
    export_o8_imported_assets_stage,
    load_o8_runtime_meshes,
)
from robot_cleaner.simulation.openusd.neighbourhood_context import (
    O9_NEIGHBOURHOOD_STAGE_REVISION,
    export_o9_neighbourhood_stage,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    O8_ACCEPTANCE_ASSET_FAMILIES,
    O8_ASSET_SPECS,
    O8_OPTIONAL_ASSET_FAMILIES,
    O8_PROJECT_ASSET_REVISION,
    O8AssetFamily,
    O8AssetOrigin,
    O8CatalogProfile,
    load_o8_asset_catalog,
    o8_acceptance_status,
    prepare_o8_imported_asset_catalog,
    prepare_o8_local_fixture_catalog,
)
from robot_cleaner.simulation.openusd.stage import stage_geometry_bounds


def test_o8_visual_review_propagates_acceptance_profile(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from robot_cleaner.simulation.genesis.environment.review import ordinary_assets

    seen: dict[str, object] = {}
    catalog = {
        family: SimpleNamespace(origin=O8AssetOrigin.IMPORTED_CC0)
        for family in O8_ACCEPTANCE_ASSET_FAMILIES
    }

    def load_catalog(_root: Path, *, profile: O8CatalogProfile) -> object:
        seen["loaded_profile"] = profile
        return catalog

    def render_portfolio(*args: object, **kwargs: object) -> Path:
        del args
        seen.update(kwargs)
        return tmp_path / "o8-runtime-review-manifest.json"

    monkeypatch.setattr(ordinary_assets, "load_o8_asset_catalog", load_catalog)
    monkeypatch.setattr(
        ordinary_assets,
        "materialize_o1_runtime_specification",
        lambda *_args: object(),
    )
    monkeypatch.setattr(ordinary_assets, "_render_o8_portfolio", render_portfolio)

    result = ordinary_assets.render_o8_imported_development_assets(
        202,
        "rear-family-clutter",
        tmp_path,
        asset_root=tmp_path / "catalog",
        catalog_profile=O8CatalogProfile.M8_REVIEW,
    )

    assert result.name == "o8-runtime-review-manifest.json"
    assert seen["loaded_profile"] is O8CatalogProfile.M8_REVIEW
    assert seen["catalog_profile"] is O8CatalogProfile.M8_REVIEW
    assert seen["review_revision"] == (
        ordinary_assets.O8_IMPORTED_ACCEPTANCE_REVIEW_REVISION
    )
    assert "13 imported CC0 families and 0 local fixtures" in str(
        seen["claim_boundary"]
    )


def test_o8_visual_review_rejects_non_review_catalog_profile(tmp_path: Path) -> None:
    from robot_cleaner.simulation.genesis.environment.review.ordinary_assets import (
        render_o8_imported_development_assets,
    )

    with pytest.raises(ValueError, match="O8_VISUAL_REVIEW_PROFILE_UNSUPPORTED"):
        render_o8_imported_development_assets(
            202,
            "rear-family-clutter",
            tmp_path,
            asset_root=tmp_path / "catalog",
            catalog_profile=O8CatalogProfile.M8_RUNTIME,
        )


def test_o8_dense_clutter_camera_targets_the_rear_cluster() -> None:
    from robot_cleaner.simulation.genesis.environment.review.ordinary_assets import (
        _integrated_poses,
    )

    def item(semantic_id: str, x_m: float, y_m: float) -> SimpleNamespace:
        bounds = SimpleNamespace(
            minimum=SimpleNamespace(x_m=x_m - 0.5, y_m=y_m - 0.5),
            maximum=SimpleNamespace(x_m=x_m + 0.5, y_m=y_m + 0.5),
        )
        return SimpleNamespace(
            semantic_id=semantic_id,
            geometry=SimpleNamespace(world_bounds=bounds),
        )

    specification = SimpleNamespace(
        objects=(
            item("clutter.1", 4.0, 15.0),
            item("clutter.2", 8.0, 15.0),
            item("front.clutter.bicycle", 10.0, 1.0),
        )
    )

    position, target, _up = _integrated_poses(specification)["dense-clutter"]

    assert target == (6.0, 15.0, 0.8)
    assert position[1] > target[1]


def test_only_m8_review_catalog_profile_is_acceptance_eligible() -> None:
    assert o8_acceptance_status(O8CatalogProfile.M8_REVIEW) == (
        "M8_ACCEPTANCE_ELIGIBLE"
    )
    assert o8_acceptance_status(O8CatalogProfile.QUICK_PIPELINE_REVIEW).startswith(
        "BLOCKED_BY_O8_"
    )


def test_o8_acceptance_excludes_optional_van_and_wheelie_bin_fixtures() -> None:
    assert O8_OPTIONAL_ASSET_FAMILIES == {
        O8AssetFamily.VAN,
        O8AssetFamily.WHEELIE_BIN,
    }
    assert set(O8_ACCEPTANCE_ASSET_FAMILIES) == set(O8AssetFamily) - set(
        O8_OPTIONAL_ASSET_FAMILIES
    )


def test_o8_local_fixture_catalog_covers_required_real_scale_families(
    tmp_path: Path,
) -> None:
    catalog = prepare_o8_local_fixture_catalog(tmp_path / "catalog")

    assert set(catalog) == set(O8AssetFamily)
    assert len(catalog) == 15
    assert not (tmp_path / "catalog" / "source").exists()
    for family, asset in catalog.items():
        prepared = asset.prepared
        assert asset.origin is O8AssetOrigin.PROJECT_AUTHORED_FIXTURE
        assert prepared.license_id == "PROJECT-OWNED"
        assert prepared.source_uri == f"project://m8/o8/{family.value}"
        assert prepared.source_revision == O8_PROJECT_ASSET_REVISION
        assert prepared.units == "m"
        assert prepared.up_axis == "Y"
        assert prepared.triangle_count <= asset.specification.triangle_ceiling
        assert (
            max(
                component.base_colour_texture.width_px
                for component in prepared.components
            )
            <= asset.specification.texture_max_px
        )
        assert sha256(prepared.runtime_glb.read_bytes()).hexdigest() == (
            prepared.runtime_glb_sha256
        )
        assert sha256(prepared.usd_layer.read_bytes()).hexdigest() == (
            prepared.usd_layer_sha256
        )
        assert not {"kenney", "quaternius"} & set(
            prepared.source_uri.lower().split("/")
        )


def test_o8_complex_mesh_exception_is_bounded_below_twenty_percent() -> None:
    exceptions = [
        specification
        for specification in O8_ASSET_SPECS.values()
        if specification.triangle_ceiling > 900
    ]

    assert len(exceptions) <= 2
    assert all(specification.triangle_ceiling <= 1_500 for specification in exceptions)


def test_o8_integrated_stage_replaces_boxes_with_exact_catalog_glbs(
    tmp_path: Path,
) -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    stage_dir = tmp_path / "stage"

    sidecar = export_o8_imported_assets_stage(
        scene, stage_dir, catalog_profile=O8CatalogProfile.CI_FIXTURE
    )
    runtime_meshes = load_o8_runtime_meshes(
        stage_dir / "catalog", catalog_profile=O8CatalogProfile.CI_FIXTURE
    )
    entries = {
        entry.semantic_id: entry
        for entry in sidecar.entries
        if entry.semantic_id.startswith("asset.")
    }

    assert set(entries) == {"asset.vehicle.customer"} | {
        f"asset.clutter.{index}" for index in range(1, 9)
    } | {
        "asset.front.clutter.bicycle",
        "asset.front.clutter.planter-pot",
        "asset.front.clutter.toy-ball",
        "asset.front.clutter.watering-can",
        "asset.front.clutter.patio-chair",
    }
    assert {
        entries[f"asset.clutter.{index}"].interaction_role.value
        for index in range(5, 9)
    } == {"DYNAMIC_RIGID"}
    stage = Usd.Stage.Open(str(stage_dir / "o8-imported-assets.usda"))
    assert stage is not None
    for entry in entries.values():
        assert UsdGeom.Mesh(stage.GetPrimAtPath(entry.geometry_prim_path))
        assert entry.geometry_digest in runtime_meshes
        root = stage.GetPrimAtPath(entry.prim_path)
        assert root.GetCustomDataByKey("m8:runtime_glb_sha256") == entry.geometry_digest
        assert root.GetCustomDataByKey("m8:license_id") == "PROJECT-OWNED"
        assert root.GetCustomDataByKey("m8:asset_origin") == (
            O8AssetOrigin.PROJECT_AUTHORED_FIXTURE.value
        )
        assert root.GetCustomDataByKey("m8:catalog_profile") == (
            O8CatalogProfile.CI_FIXTURE.value
        )


def test_o8_dynamic_assets_start_clear_of_support_while_static_assets_stay_grounded(
    tmp_path: Path,
) -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    stage_dir = tmp_path / "stage"
    sidecar = export_o8_imported_assets_stage(
        scene, stage_dir, catalog_profile=O8CatalogProfile.CI_FIXTURE
    )
    stage_path = stage_dir / "o8-imported-assets.usda"
    stage = Usd.Stage.Open(str(stage_path))
    assert stage is not None
    bounds_by_id = stage_geometry_bounds(stage_path, sidecar)
    objects_by_id = {item.semantic_id: item for item in scene.objects}

    checked_roles: set[str] = set()
    for entry in sidecar.entries:
        if not entry.semantic_id.startswith("asset."):
            continue
        root = stage.GetPrimAtPath(entry.prim_path)
        source_id = root.GetCustomDataByKey("m8:source_semantic_id")
        source = objects_by_id[source_id]
        minimum, maximum = bounds_by_id[entry.semantic_id]
        height_m = maximum[2] - minimum[2]
        expected_clearance_m = (
            max(
                O8_DYNAMIC_SPAWN_CLEARANCE_MINIMUM_M,
                height_m * O8_DYNAMIC_SPAWN_CLEARANCE_HEIGHT_RATIO,
            )
            if entry.interaction_role.value == "DYNAMIC_RIGID"
            else 0.0
        )

        assert root.GetCustomDataByKey("m8:dynamic_spawn_clearance_m") == pytest.approx(
            expected_clearance_m
        )
        assert minimum[2] == pytest.approx(
            source.geometry.world_bounds.minimum.z_m + expected_clearance_m
        )
        checked_roles.add(entry.interaction_role.value)

    assert checked_roles >= {"DYNAMIC_RIGID", "STATIC_COLLIDABLE"}


def test_o9_stage_layers_neighbourhood_over_o1_through_o8_assets(
    tmp_path: Path,
) -> None:
    scene = ResidentialSceneGenerator().generate(
        811, "dublin-street-close", frontage_grade_deg=3.0
    )
    asset_root = tmp_path / "assets"
    prepare_o8_local_fixture_catalog(asset_root)

    sidecar = export_o9_neighbourhood_stage(
        scene,
        tmp_path / "stage",
        o8_asset_root=asset_root,
        catalog_profile=O8CatalogProfile.CI_FIXTURE,
    )
    identifiers = {entry.semantic_id for entry in sidecar.entries}

    assert sidecar.export_revision == O9_NEIGHBOURHOOD_STAGE_REVISION
    assert "house.main" in identifiers
    assert "tree.front.trunk" in identifiers
    assert "asset.vehicle.customer" in identifiers
    assert any(identifier.startswith("context.property.") for identifier in identifiers)
    assert any(identifier.startswith("asset.context.") for identifier in identifiers)
    assert not any(
        identifier.startswith("context.") and f"asset.{identifier}" in identifiers
        for identifier in identifiers
    )
    assert scene.terrain_profile.frontage_grade_deg == pytest.approx(3.0)
    assert max(map(max, scene.terrain.height_samples)) != min(
        map(min, scene.terrain.height_samples)
    )


def test_o8_unknown_family_fails_before_stage_materialization(tmp_path: Path) -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    index = next(
        index
        for index, item in enumerate(scene.objects)
        if item.semantic_id == "clutter.1"
    )
    item = scene.objects[index]
    invalid = scene.model_copy(
        update={
            "objects": (
                *scene.objects[:index],
                item.model_copy(update={"tags": ("asset-family:unknown",)}),
                *scene.objects[index + 1 :],
            )
        }
    )

    with pytest.raises(ValueError, match="O8_ASSET_FAMILY_UNKNOWN:clutter.1"):
        export_o8_imported_assets_stage(
            invalid,
            tmp_path / "stage",
            catalog_profile=O8CatalogProfile.CI_FIXTURE,
        )


def test_o8_accepted_runtime_selector_rejects_local_fixture_catalog(
    tmp_path: Path,
) -> None:
    root = tmp_path / "catalog"
    prepare_o8_local_fixture_catalog(root)

    with pytest.raises(ValueError, match="O8_IMPORTED_CATALOG_REQUIRED:M8_RUNTIME"):
        load_o8_asset_catalog(root, profile=O8CatalogProfile.M8_RUNTIME)


def test_o8_review_ignores_optional_local_van_and_wheelie_bin(
    tmp_path: Path,
) -> None:
    root = tmp_path / "catalog"
    catalog = prepare_o8_local_fixture_catalog(root)
    for family in O8_ACCEPTANCE_ASSET_FAMILIES:
        asset = catalog[family]
        imported = asset.model_copy(
            update={
                "origin": O8AssetOrigin.IMPORTED_CC0,
                "prepared": asset.prepared.model_copy(
                    update={
                        "license_id": "CC0-1.0",
                        "source_uri": f"https://example.test/{family.value}",
                    }
                ),
            }
        )
        (root / f"{family.value}.catalog.json").write_text(
            imported.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )

    accepted = load_o8_asset_catalog(root, profile=O8CatalogProfile.M8_REVIEW)
    runtime = load_o8_runtime_meshes(root, catalog_profile=O8CatalogProfile.M8_REVIEW)
    sidecar = export_o8_catalog_stage(
        tmp_path / "review",
        asset_root=root,
        catalog_profile=O8CatalogProfile.M8_REVIEW,
    )

    assert set(accepted) == set(O8_ACCEPTANCE_ASSET_FAMILIES)
    assert not set(accepted) & set(O8_OPTIONAL_ASSET_FAMILIES)
    assert len(runtime) == len(O8_ACCEPTANCE_ASSET_FAMILIES)
    assert len(sidecar.entries) == len(O8_ACCEPTANCE_ASSET_FAMILIES)


def test_o8_imported_catalog_requires_every_acceptance_family_before_preparation(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="O8_IMPORTED_SOURCE_FAMILY_MISSING"):
        prepare_o8_imported_asset_catalog((), tmp_path / "catalog")


def test_o8_accepted_review_never_auto_generates_local_fixtures(tmp_path: Path) -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")

    with pytest.raises(ValueError, match="O8_IMPORTED_CATALOG_REQUIRED:M8_REVIEW"):
        export_o8_imported_assets_stage(
            scene,
            tmp_path / "stage",
            catalog_profile=O8CatalogProfile.M8_REVIEW,
        )


def test_o8_dense_clutter_changes_obstacles_without_blocking_nominal_access() -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    by_id = {item.semantic_id: item for item in scene.objects}

    assert by_id["clutter.1"].tags == (
        "hose",
        "asset-family:hose-reel",
        "adjacent-support:rear.extension",
    )
    assert by_id["clutter.2"].kind.value == "CLUTTER"
    assert by_id["clutter.2"].interaction_role.value == "DYNAMIC_RIGID"
    assert by_id["clutter.3"].kind.value == "BICYCLE"
    assert by_id["clutter.3"].interaction_role.value == "DYNAMIC_RIGID"
    assert all(
        by_id[f"clutter.{index}"].interaction_role.value == "DYNAMIC_RIGID"
        for index in range(5, 9)
    )
    rear_route = next(
        route
        for route in scene.access_plan.routes
        if route.route_id == "route.rear.access"
    )
    assert rear_route.executable
    assert rear_route.minimum_clearance_m <= 0.10


def test_o8_front_lawn_has_movable_imported_obstacles_outside_access_paths() -> None:
    for seed, profile_id in (
        (0, "dublin-raised-basement-terrace"),
        (3, "dublin-mixed-lawn-drive-row"),
        (4, "dublin-mixed-lawn-drive-row"),
    ):
        scene = ResidentialSceneGenerator().generate(seed, profile_id)
        by_id = {item.semantic_id: item for item in scene.objects}
        front_objects = tuple(
            item
            for item in scene.objects
            if item.semantic_id.startswith("front.clutter.")
        )

        assert {
            "front.clutter.bicycle",
            "front.clutter.planter-pot",
            "front.clutter.patio-chair",
        } <= {item.semantic_id for item in front_objects}
        assert all(
            item.interaction_role.value == "DYNAMIC_RIGID" for item in front_objects
        )
        assert all(
            any(tag.startswith("asset-family:") for tag in item.tags)
            for item in front_objects
        )
        lawn = by_id["garden.lawn.front"].geometry.world_bounds
        access_surfaces = tuple(
            item
            for semantic_id in (
                "terrain.driveway",
                "terrain.front-gate-path",
                "terrain.entrance-path",
            )
            if (item := by_id.get(semantic_id)) is not None
        )
        bicycle = by_id["front.clutter.bicycle"]
        front_boundary = by_id["boundary.front-wall"].geometry.world_bounds
        assert "adjacent-support:boundary.front-wall" in bicycle.tags
        assert bicycle.geometry.yaw_deg == pytest.approx(90.0)
        assert (
            bicycle.geometry.world_bounds.minimum.y_m - front_boundary.maximum.y_m
            <= 0.20
        )
        for item in front_objects:
            bounds = item.geometry.world_bounds
            assert (
                lawn.minimum.x_m
                <= bounds.minimum.x_m
                <= bounds.maximum.x_m
                <= lawn.maximum.x_m
            )
            assert (
                lawn.minimum.y_m
                <= bounds.minimum.y_m
                <= bounds.maximum.y_m
                <= lawn.maximum.y_m
            )
            assert all(
                not item.geometry.overlaps_xy(surface.geometry)
                for surface in access_surfaces
            )


def test_o8_wall_dependent_objects_require_their_named_adjacent_support() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    assert scene.composition is not None
    expectations = {
        item.object_id: item for item in scene.composition.adjacency_expectations
    }
    assert expectations["front.clutter.bicycle"].support_object_id == (
        "boundary.front-wall"
    )
    assert expectations["front.clutter.patio-chair"].support_object_id == (
        "boundary.front-wall"
    )
    assert expectations["clutter.1"].support_object_id == "rear.extension"
    assert expectations["clutter.2"].support_object_id == "rear.extension"

    displaced = tuple(
        item.model_copy(
            update={
                "geometry": item.geometry.model_copy(
                    update={"center_y_m": item.geometry.center_y_m + 1.0}
                )
            }
        )
        if item.semantic_id == "front.clutter.bicycle"
        else item
        for item in scene.objects
    )
    report = SceneValidator().validate(scene.model_copy(update={"objects": displaced}))

    assert SceneValidationReason.INVALID_OBJECT_ADJACENCY in report.reasons


def test_o8_loose_catalog_families_are_not_fixed(tmp_path: Path) -> None:
    sidecar = export_o8_catalog_stage(
        tmp_path / "review", catalog_profile=O8CatalogProfile.CI_FIXTURE
    )
    roles = {
        entry.semantic_id.removeprefix("catalog."): entry.interaction_role.value
        for entry in sidecar.entries
    }

    for family in (
        O8AssetFamily.BICYCLE,
        O8AssetFamily.WHEELIE_BIN,
        O8AssetFamily.SHOVEL,
        O8AssetFamily.TYRE,
        O8AssetFamily.PATIO_CHAIR,
        O8AssetFamily.TOY_BALL,
        O8AssetFamily.STORAGE_CRATE,
        O8AssetFamily.WATERING_CAN,
        O8AssetFamily.PLANTER_POT,
        O8AssetFamily.GARDEN_GLOVES,
    ):
        assert roles[family.value] == "DYNAMIC_RIGID"
