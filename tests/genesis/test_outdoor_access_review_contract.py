"""Fail-closed contracts for O5/O6 Genesis visual review entry points."""

from pathlib import Path

import pytest

from robot_cleaner.domain.surface_material import SurfaceMaterial
from robot_cleaner.domain.visual_rendering import RuntimeRenderProfile
from robot_cleaner.simulation.environment.residential_texture_catalog import (
    PreparedResidentialTextureCatalog,
    PreparedTextureChannel,
    PreparedTextureSet,
    TextureChannel,
)
from robot_cleaner.simulation.genesis.environment.review.backyard_access import (
    O6_RUNTIME_VIEW_IDS,
    render_o6_backyard_access_review,
)
from robot_cleaner.simulation.genesis.environment.review.front_garden_access import (
    O5_RUNTIME_VIEW_IDS,
    _grass_texture_record,
    render_o5_front_garden_access_review,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.environment.review.vegetation import (
    O7_RUNTIME_VIEW_IDS,
    render_o7_vegetation_review,
)

pytestmark = pytest.mark.genesis


def test_o5_review_rejects_uninspectable_resolution_before_materialization(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="O5_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL"):
        render_o5_front_garden_access_review(
            0,
            "dublin-raised-basement-terrace",
            tmp_path,
            resolution=(63, 64),
        )


def test_o6_review_rejects_uninspectable_resolution_before_materialization(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="O6_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL"):
        render_o6_backyard_access_review(
            2,
            "dublin-raised-basement-terrace",
            tmp_path,
            resolution=(64, 63),
        )


def test_outdoor_review_portfolios_include_dedicated_access_evidence() -> None:
    assert {"front-garden-access-closeup", "side-gate-closeup"} <= set(
        O5_RUNTIME_VIEW_IDS
    )
    assert "bottom" not in O5_RUNTIME_VIEW_IDS
    assert {
        "side-access",
        "backyard-oblique",
        "rear-facade",
        "robot-height",
        "overhead",
    } <= set(O6_RUNTIME_VIEW_IDS)
    assert {
        "front",
        "rear",
        "left",
        "right",
        "top",
        "bottom",
        "three-quarter-west",
        "three-quarter-east",
        "rear-garden",
    } <= set(O7_RUNTIME_VIEW_IDS)


def test_o5_grass_texture_record_keeps_lawn_physics_unchanged(
    tmp_path: Path,
) -> None:
    specification = materialize_o1_runtime_specification(
        0, "dublin-raised-basement-terrace"
    )
    catalog = _grass_only_catalog(tmp_path)

    record = _grass_texture_record(specification, catalog)

    assert record is not None
    assert record["texture_set_id"] == "polyhaven.leafy-grass"
    assert record["license_id"] == "CC0-1.0"
    assert record["lawn_interaction_role"] == "STATIC_COLLIDABLE"
    assert record["geometry_displacement"] is False
    assert record["height_effect"] == "VISUAL_NORMAL_ONLY"
    assert record["additional_collision_geometry"] is False
    assert record["physical_material_and_collision_changed"] is False


def test_o7_review_rejects_uninspectable_resolution_before_materialization(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="O7_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL"):
        render_o7_vegetation_review(
            3,
            "tralee-reference-12",
            tmp_path,
            resolution=(63, 64),
        )


def test_o7_materialized_tree_preserves_assembled_crown_height() -> None:
    specification = materialize_o1_runtime_specification(3, "tralee-reference-12")
    by_id = {item.semantic_id: item for item in specification.objects}
    root = by_id["tree.front.root"].geometry
    trunk = by_id["tree.front.trunk"].geometry
    canopy = by_id["tree.front.canopy"].geometry

    assert abs(root.world_bounds.minimum.z_m - trunk.world_bounds.minimum.z_m) < 0.01
    assert canopy.center_z_m > trunk.center_z_m + 2.5


def _grass_only_catalog(tmp_path: Path) -> PreparedResidentialTextureCatalog:
    channels = tuple(
        PreparedTextureChannel(
            channel=channel,
            path=tmp_path / f"{channel.value}.png",
            sha256=f"{index + 1:064x}",
            source_md5=f"{index + 1:032x}",
            source_url=(
                "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/"
                f"leafy_grass/{channel.value}.jpg"
            ),
            width_px=16,
            height_px=16,
            encoding="srgb" if channel is TextureChannel.DIFFUSE else "linear",
        )
        for index, channel in enumerate(TextureChannel)
    )
    grass = PreparedTextureSet(
        surface_material=SurfaceMaterial.GRASS,
        texture_set_id="polyhaven.leafy-grass",
        polyhaven_id="leafy_grass",
        source_page="https://polyhaven.com/a/leafy_grass",
        authors=("Charlotte Baglioni",),
        license_id="CC0-1.0",
        physical_size_m=(2.0, 2.0),
        height_scale_m=0.03,
        channels=channels,
    )
    return PreparedResidentialTextureCatalog.model_construct(
        schema_version=1,
        catalog_revision="m8-residential-polyhaven-textures-v2",
        renderer_profile=RuntimeRenderProfile.REVIEW,
        texture_max_px=1024,
        source_resolution="1k",
        source_bundles_retained=False,
        textures=(grass,),
    )
