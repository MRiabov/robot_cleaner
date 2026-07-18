"""P4 deterministic GLB preparation and derived USD-layer evidence."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false

from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest
import trimesh
from PIL import Image
from pxr import Usd, UsdGeom, UsdShade

from robot_cleaner.domain.procedural_environment import InteractionRole
from robot_cleaner.simulation.openusd.assets import (
    BoundedCollisionProxy,
    CollisionRepresentation,
    MaterialCatalogEntry,
    RuntimeAssetCatalogEntry,
    RuntimeAssetRequest,
    RuntimeRenderProfile,
    _decimation_distortion_exceeds_limit,
    _project_vertex_uv,
    compose_catalog_asset_reference,
    prepare_runtime_asset,
    runtime_profile_manifest,
    write_runtime_asset_closure,
    write_tiny_project_owned_runtime_fixture,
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


def test_runtime_asset_preparation_preserves_foliage_cutout_alpha(
    tmp_path: Path,
) -> None:
    source = tmp_path / "foliage.glb"
    mesh = trimesh.creation.box(extents=(1.0, 0.5, 0.25))
    uv = np.tile(np.array(((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))), (3, 1))[
        : len(mesh.vertices)
    ]
    texture = Image.new("RGBA", (2, 2), (42, 96, 31, 255))
    texture.putpixel((0, 0), (0, 0, 0, 0))
    mesh.visual = trimesh.visual.TextureVisuals(
        uv=uv,
        material=trimesh.visual.material.PBRMaterial(
            baseColorTexture=texture,
            alphaMode="MASK",
            alphaCutoff=0.32,
            doubleSided=True,
        ),
    )
    mesh.export(source, file_type="glb")

    prepared = prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="fixture.foliage-cutout",
            source_glb=source,
            source_sha256=sha256(source.read_bytes()).hexdigest(),
            license_id="PROJECT-OWNED",
            source_uri="project://m8/fixtures/foliage-cutout",
            source_revision="fixture-v1",
            target_triangles=len(mesh.faces),
            texture_max_px=256,
        ),
        tmp_path / "prepared",
    )
    runtime = trimesh.load(prepared.runtime_glb, force="scene", process=False)
    assert isinstance(runtime, trimesh.Scene)
    materials = tuple(item.visual.material for item in runtime.geometry.values())

    assert materials
    assert all(item.alphaMode == "MASK" for item in materials)
    assert all(item.alphaCutoff == pytest.approx(0.32) for item in materials)
    assert all(item.doubleSided for item in materials)
    assert Image.open(prepared.base_colour_texture.texture_path).mode == "RGBA"


def test_decimation_fidelity_rejects_candidate_that_drops_source_region() -> None:
    primary = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
    offset = trimesh.transformations.translation_matrix((2.0, 0.0, 0.0))
    secondary = trimesh.creation.box(extents=(0.4, 0.4, 0.4), transform=offset)
    source = trimesh.util.concatenate((primary, secondary))

    assert _decimation_distortion_exceeds_limit(
        source,
        np.asarray(primary.vertices, dtype=np.float64),
        np.asarray(primary.faces, dtype=np.int64),
    )


def test_runtime_uv_projection_interpolates_authored_triangle_surface() -> None:
    source = trimesh.Trimesh(
        vertices=((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
        faces=((0, 1, 2),),
        process=False,
    )
    source_uv = np.asarray(((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)))

    projected = _project_vertex_uv(source, source_uv, np.asarray(((0.25, 0.5, 0.1),)))

    assert np.allclose(projected, ((0.25, 0.5),))


def test_prepared_glb_and_derived_usd_preserve_mesh_bounds_uv_and_material_slot(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.glb"
    request = RuntimeAssetRequest(
        asset_id="fixture.textured-box",
        source_glb=source,
        source_sha256=_source_glb(source),
        license_id="PROJECT-OWNED",
        source_uri="project://m8/fixtures/textured-box",
        source_revision="fixture-v1",
        target_triangles=12,
        texture_max_px=1024,
    )

    first = prepare_runtime_asset(request, tmp_path / "first")
    second = prepare_runtime_asset(request, tmp_path / "second")

    assert first.triangle_count == second.triangle_count == 12
    assert first.has_uv and second.has_uv
    assert first.source_triangle_count == second.source_triangle_count == 12
    assert first.base_colour_texture.sha256 == second.base_colour_texture.sha256
    assert (
        first.base_colour_texture.width_px == first.base_colour_texture.height_px == 2
    )
    assert first.source_uri == "project://m8/fixtures/textured-box"
    assert first.source_revision == "fixture-v1"
    assert first.units == "m" and first.up_axis == "Z"
    assert first.bounds_min_m == second.bounds_min_m == (-0.5, -0.25, -0.125)
    assert first.bounds_max_m == second.bounds_max_m == (0.5, 0.25, 0.125)
    stage = Usd.Stage.Open(str(first.usd_layer))
    assert stage
    mesh = UsdGeom.Mesh(stage.GetPrimAtPath("/Asset/mesh"))
    assert len(mesh.GetPointsAttr().Get()) == first.vertex_count
    assert UsdGeom.PrimvarsAPI(mesh).GetPrimvar("st").IsDefined()
    material = UsdShade.Material.Get(stage, "/Asset/Materials/default")
    assert material.GetSurfaceOutput().HasConnectedSource()
    texture = UsdShade.Shader.Get(stage, "/Asset/Materials/default/base_colour")
    assert (
        texture.GetInput("file").Get().path
        == first.base_colour_texture.texture_path.name
    )
    assert (
        stage.GetPrimAtPath("/Asset").GetCustomDataByKey("m8:runtime_glb_sha256")
        == first.runtime_glb_sha256
    )


def test_prepared_p4_fixture_writes_a_verified_complete_runtime_asset_closure(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.glb"
    prepared = prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="fixture.textured-box",
            source_glb=source,
            source_sha256=_source_glb(source),
            license_id="PROJECT-OWNED",
            source_uri="project://m8/fixtures/textured-box",
            source_revision="fixture-v1",
            target_triangles=12,
            texture_max_px=1024,
        ),
        tmp_path / "prepared",
    )

    closure = write_runtime_asset_closure(prepared, tmp_path / "asset-closure.json")

    assert {entry.authored_reference for entry in closure.entries} == {
        f"runtime:{prepared.runtime_glb.name}",
        f"usd:{prepared.usd_layer.name}",
        *(
            f"usd-texture:{component.base_colour_texture.texture_path.name}"
            for component in prepared.components
        ),
    }
    assert all(
        sha256(Path(entry.resolved_location).read_bytes()).hexdigest() == entry.sha256
        for entry in closure.entries
    )


def test_asset_preparation_rejects_invalid_license_hash_and_missing_asset_facts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source.glb"
    digest = _source_glb(source)
    request = RuntimeAssetRequest(
        asset_id="fixture.textured-box",
        source_glb=source,
        source_sha256=digest,
        license_id="UNKNOWN",
        source_uri="project://m8/fixtures/textured-box",
        source_revision="fixture-v1",
        target_triangles=12,
        texture_max_px=1024,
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
    with pytest.raises(ValueError, match="ASSET_UNSUPPORTED_UNITS_OR_ORIENTATION"):
        prepare_runtime_asset(
            request.model_copy(update={"license_id": "PROJECT-OWNED", "units": "cm"}),
            tmp_path / "output-centimetres",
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
                source_uri="project://m8/fixtures/no-uv",
                source_revision="fixture-v1",
                target_triangles=12,
                texture_max_px=1024,
            ),
            tmp_path / "output-no-uv",
        )
    no_material = trimesh.creation.box()
    no_material.visual = trimesh.visual.TextureVisuals(
        uv=np.zeros((len(no_material.vertices), 2))
    )
    no_material.visual.material = None

    def load_without_material(*_args: object, **_kwargs: object) -> trimesh.Trimesh:
        return no_material

    monkeypatch.setattr(
        "robot_cleaner.simulation.openusd.assets.trimesh.load",
        load_without_material,
    )
    with pytest.raises(ValueError, match="ASSET_MISSING_MATERIAL"):
        prepare_runtime_asset(
            request.model_copy(update={"license_id": "PROJECT-OWNED"}),
            tmp_path / "output-no-material",
        )


def test_y_up_source_preserves_runtime_glb_and_normalises_usd_site_mesh(
    tmp_path: Path,
) -> None:
    source = tmp_path / "y-up-source.glb"
    mesh = trimesh.creation.box(extents=(0.5, 2.0, 0.25))
    mesh.visual = trimesh.visual.TextureVisuals(
        uv=np.tile(np.array(((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))), (3, 1))[
            : len(mesh.vertices)
        ],
        image=Image.new("RGB", (2, 2), "#386b2d"),
    )
    mesh.export(source, file_type="glb")
    prepared = prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="fixture.y-up-tree",
            source_glb=source,
            source_sha256=sha256(source.read_bytes()).hexdigest(),
            license_id="PROJECT-OWNED",
            source_uri="project://m8/fixtures/y-up-tree",
            source_revision="fixture-v1",
            target_triangles=12,
            texture_max_px=1024,
            up_axis="Y",
        ),
        tmp_path / "prepared",
    )

    runtime_mesh = trimesh.load(prepared.runtime_glb, force="mesh", process=False)
    assert isinstance(runtime_mesh, trimesh.Trimesh)
    assert np.ptp(runtime_mesh.vertices[:, 1]) == pytest.approx(2.0)
    assert np.ptp(runtime_mesh.vertices[:, 2]) == pytest.approx(0.25)
    assert prepared.bounds_max_m[2] - prepared.bounds_min_m[2] == pytest.approx(2.0)
    assert prepared.bounds_max_m[1] - prepared.bounds_min_m[1] == pytest.approx(0.25)
    stage = Usd.Stage.Open(str(prepared.usd_layer))
    assert stage
    points = np.asarray(
        UsdGeom.Mesh(stage.GetPrimAtPath("/Asset/mesh")).GetPointsAttr().Get()
    )
    assert np.ptp(points[:, 2]) == pytest.approx(2.0)
    assert np.ptp(points[:, 1]) == pytest.approx(0.25)


def test_multi_material_source_preserves_each_component_in_runtime_glb_and_usd(
    tmp_path: Path,
) -> None:
    source = tmp_path / "multi-material-source.glb"
    scene = trimesh.Scene()
    for index, colour in enumerate(("#5c381d", "#3f7f34")):
        mesh = trimesh.creation.box(extents=(0.5, 0.5, 0.5))
        mesh.visual = trimesh.visual.TextureVisuals(
            uv=np.tile(np.array(((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))), (3, 1))[
                : len(mesh.vertices)
            ],
            image=Image.new("RGB", (2, 2), colour),
        )
        scene.add_geometry(mesh, geom_name=f"part-{index}", node_name=f"part-{index}")
    scene.export(source, file_type="glb")

    prepared = prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="fixture.multi-material",
            source_glb=source,
            source_sha256=sha256(source.read_bytes()).hexdigest(),
            license_id="PROJECT-OWNED",
            source_uri="project://m8/fixtures/multi-material",
            source_revision="fixture-v1",
            target_triangles=24,
            texture_max_px=1024,
        ),
        tmp_path / "prepared",
    )

    assert prepared.material_slots == 2
    assert len(prepared.components) == 2
    assert sum(component.triangle_count for component in prepared.components) == 24
    runtime = trimesh.load(prepared.runtime_glb, force=None, process=False)
    assert isinstance(runtime, trimesh.Scene)
    assert len(runtime.geometry) == 2
    stage = Usd.Stage.Open(str(prepared.usd_layer))
    assert stage
    assert stage.GetPrimAtPath("/Asset/mesh_000").IsValid()
    assert stage.GetPrimAtPath("/Asset/mesh_001").IsValid()
    assert (
        UsdShade.Material.Get(stage, "/Asset/Materials/mesh_000")
        .GetSurfaceOutput()
        .HasConnectedSource()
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
            source_uri="project://m8/fixtures/textured-box",
            source_revision="fixture-v1",
            target_triangles=12,
            texture_max_px=1024,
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


def test_project_owned_fixture_decimates_with_uv_and_requires_bounded_proxy_definition(
    tmp_path: Path,
) -> None:
    source = tmp_path / "fixture-source.glb"
    source_sha256 = write_tiny_project_owned_runtime_fixture(source)
    prepared = prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="fixture.textured-lod",
            source_glb=source,
            source_sha256=source_sha256,
            license_id="PROJECT-OWNED",
            source_uri="project://m8/fixtures/textured-lod",
            source_revision="fixture-v1",
            target_triangles=100,
            texture_max_px=1024,
        ),
        tmp_path / "prepared",
    )
    assert prepared.source_triangle_count == 192
    assert prepared.triangle_count == 100
    assert prepared.has_uv
    assert prepared.base_colour_texture.texture_path.is_file()

    material = MaterialCatalogEntry(
        material_id="neutral.fixture",
        family="neutral",
        base_colour=(0.5, 0.5, 0.5),
        texture_max_px=512,
    )
    with pytest.raises(ValueError, match="ASSET_BOUNDED_PROXY_DEFINITION_MISSING"):
        RuntimeAssetCatalogEntry(
            asset=prepared,
            material=material,
            profile=RuntimeRenderProfile.CI_FAST,
            interaction_role=InteractionRole.STATIC_COLLIDABLE,
            collision_representation=CollisionRepresentation.BOUNDED_PROXY,
        )
    catalog_entry = RuntimeAssetCatalogEntry(
        asset=prepared,
        material=material,
        profile=RuntimeRenderProfile.REVIEW,
        asset_variant="brick-colourway-a",
        lod_id="lod0",
        interaction_role=InteractionRole.STATIC_COLLIDABLE,
        collision_representation=CollisionRepresentation.BOUNDED_PROXY,
        collision_proxy=BoundedCollisionProxy(
            proxy_id="fixture.textured-lod.proxy",
            shape="box",
            offset_m=(0.0, 0.0, 0.0),
            size_m=(1.0, 1.0, 1.0),
            geometry_sha256="a" * 64,
        ),
    )
    assert catalog_entry.collision_proxy is not None
    first_stage = compose_catalog_asset_reference(
        catalog_entry, tmp_path / "first-composed.usda", "fixture"
    )
    second_stage = compose_catalog_asset_reference(
        catalog_entry, tmp_path / "second-composed.usda", "fixture"
    )
    assert (
        sha256(first_stage.read_bytes()).hexdigest()
        == sha256(second_stage.read_bytes()).hexdigest()
    )
    stage = Usd.Stage.Open(str(first_stage))
    assert stage
    instance = stage.GetPrimAtPath("/M8/fixture")
    assert instance.GetCustomDataByKey("m8:asset_variant") == "brick-colourway-a"
    assert instance.GetCustomDataByKey("m8:lod_id") == "lod0"
    assert instance.GetCustomDataByKey("m8:material_id") == "neutral.fixture"
    assert instance.GetCustomDataByKey("m8:collision_proxy_sha256") == "a" * 64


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
