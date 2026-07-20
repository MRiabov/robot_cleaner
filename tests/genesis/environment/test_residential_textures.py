"""Offline contracts for professional materials on existing review geometry."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import trimesh
from PIL import Image
from pxr import Usd, UsdGeom

from robot_cleaner.scene.model.materials import SurfaceMaterial
from robot_cleaner.simulation.environment.residential.generation.site.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.environment.residential.textures import (
    PreparedResidentialTextureCatalog,
    _enhance_normal_map,
)
from robot_cleaner.simulation.genesis.environment.residential_textures import (
    _joined_facade_uv_mapping,
    _seeded_parameter_colour,
    _seeded_uv_transform,
    genesis_surface_for_material,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    ReviewUvMapping,
    _review_uv_box_path,
    _review_uv_mesh_path,
)


def test_review_uv_box_preserves_dimensions_and_metric_face_scales() -> None:
    mapping = ReviewUvMapping(
        physical_size_m=(1.0, 1.0),
        rotation_quadrants=0,
        offset_u=0.25,
        offset_v=0.5,
    )
    path = _review_uv_box_path((2.0, 3.0, 4.0), mapping)
    mesh = trimesh.load_mesh(path, process=False)

    assert np.allclose(mesh.extents, (2.0, 3.0, 4.0))
    uv = np.asarray(mesh.visual.uv)
    assert len(uv) == 24
    assert np.isclose(uv[:, 0].min(), 0.25)
    assert np.isclose(uv[:, 0].max(), 3.25)
    assert np.isclose(uv[:, 1].min(), 0.5)
    assert np.isclose(uv[:, 1].max(), 4.5)
    # The front face is authored vertical-first; U must still run along world X
    # and V along world Z rather than rotating directional materials 90 degrees.
    assert np.allclose(uv[8:12], ((0.25, 0.5), (2.25, 0.5), (2.25, 4.5), (0.25, 4.5)))
    centres = np.asarray(mesh.triangles_center)
    assert np.all(np.einsum("ij,ij->i", centres, mesh.face_normals) > 0.0)


def test_narrow_front_pier_keeps_facade_world_x_texture_phase() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    pier = next(
        item
        for item in scene.objects
        if item.semantic_id == "house.facade.front.band.4.pier.final"
    )
    bounds = pier.geometry.world_bounds
    assert bounds.maximum.x_m - bounds.minimum.x_m < (
        bounds.maximum.y_m - bounds.minimum.y_m
    )

    mapping = _joined_facade_uv_mapping(
        scene.seed,
        pier,
        SimpleNamespace(visual_size_m=(3.0, 3.0)),  # type: ignore[arg-type]
    )
    phase = _seeded_uv_transform(
        scene.seed, f"joined-facade:{pier.material}", half_turn_only=True
    )

    assert np.isclose(mapping.offset_u, bounds.minimum.x_m / 3.0 + phase[1])


def test_displacement_strengthens_prepared_normal_without_geometry(
    tmp_path: Path,
) -> None:
    normal_path = tmp_path / "normal.png"
    displacement_path = tmp_path / "displacement.png"
    authored = np.dstack(
        (
            np.full((96, 96), 128, dtype=np.uint8),
            np.full((96, 96), 128, dtype=np.uint8),
            np.full((96, 96), 255, dtype=np.uint8),
        )
    )
    height = np.broadcast_to(np.arange(96, dtype=np.uint8), (96, 96))
    Image.fromarray(authored).save(normal_path)
    Image.fromarray(height).save(displacement_path)

    _enhance_normal_map(normal_path, displacement_path, (1.0, 1.0), 0.04)

    enhanced = np.asarray(Image.open(normal_path).convert("RGB"))
    assert enhanced.shape == authored.shape
    assert not np.array_equal(enhanced, authored)
    assert np.mean(np.abs(enhanced[..., 0].astype(float) - 128.0)) > 1.0


def test_directional_material_variation_never_selects_a_quarter_turn() -> None:
    rotations = {
        _seeded_uv_transform(202, f"wall.{index}", half_turn_only=True)[0]
        for index in range(64)
    }

    assert rotations == {0, 2}


def test_curtain_colourways_match_within_an_opening_and_vary_across_house() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    curtains = tuple(
        item
        for item in scene.objects
        if item.material is SurfaceMaterial.TEXTILE and "interior-curtain" in item.tags
    )
    colours = {
        item.semantic_id: _seeded_parameter_colour(scene.seed, item)
        for item in curtains
    }

    assert (
        colours["house.interior.curtain.house.window.front.left.panel.east"]
        == colours["house.interior.curtain.house.window.front.left.panel.west"]
    )
    assert len(set(colours.values())) >= 3


def test_generated_gable_mesh_receives_vertical_planar_uvs() -> None:
    stage = Usd.Stage.CreateInMemory()
    mesh = UsdGeom.Mesh.Define(stage, "/gable")
    mesh.GetPointsAttr().Set(((-2.0, 0.0, 0.0), (2.0, 0.0, 0.0), (0.0, 0.0, 2.0)))
    mesh.GetFaceVertexCountsAttr().Set([3])
    mesh.GetFaceVertexIndicesAttr().Set([0, 1, 2])
    mapping = ReviewUvMapping((1.0, 1.0), 0, 0.0, 0.0)

    path = _review_uv_mesh_path(mesh, mapping)
    rendered = trimesh.load_mesh(path, process=False)
    uv = np.asarray(rendered.visual.uv)

    assert np.isclose(uv[:, 0].max() - uv[:, 0].min(), 4.0)
    assert np.isclose(uv[:, 1].max() - uv[:, 1].min(), 2.0)


def test_review_glass_keeps_raster_transparency() -> None:
    import genesis as gs

    surface = genesis_surface_for_material(
        gs,
        SurfaceMaterial.GLASS,
        PreparedResidentialTextureCatalog.model_construct(textures=()),
    )

    assert isinstance(surface, gs.surfaces.Smooth)
    assert surface.get_rgba().color == (0.72, 0.86, 0.94, 0.28)


def test_review_glass_respects_explicit_zero_opacity() -> None:
    import genesis as gs

    surface = genesis_surface_for_material(
        gs,
        SurfaceMaterial.GLASS,
        PreparedResidentialTextureCatalog.model_construct(textures=()),
        opacity=0.0,
    )

    assert surface.get_rgba().color[-1] == 0.0


def test_review_privacy_glass_is_milky_but_still_translucent() -> None:
    import genesis as gs

    surface = genesis_surface_for_material(
        gs,
        SurfaceMaterial.GLASS,
        PreparedResidentialTextureCatalog.model_construct(textures=()),
        privacy_glazing=True,
    )

    assert isinstance(surface, gs.surfaces.Smooth)
    assert surface.get_rgba().color == (0.80, 0.88, 0.90, 0.58)
    assert 0.0 < surface.get_rgba().color[-1] < 1.0
