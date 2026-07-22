"""Actual Genesis review coverage for O3 doors and base window assemblies."""

from json import loads
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from robot_cleaner.scene.model.residential.openings import PaneSoilingClass
from robot_cleaner.simulation.genesis.environment.review.opening_assemblies import (
    render_o3_doors_windows,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.environment.soiling_texture import (
    FILM_BOTTOM_OPACITY_FRACTION,
    FILM_PATTERN_CONTRAST,
    FILM_TEXTURE_SCALE,
    FILM_TOP_ACCUMULATION_POWER,
    FILM_UNIFORM_FLOOR,
    film_opacity_textures,
    opacity_after_removed_instances,
)

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.mark.genesis_case("o3-review", "o3-review", "o3-review")
def test_o3_runtime_review_has_window_and_door_closeups_with_all_passes(
    tmp_path: Path,
) -> None:
    image_path = render_o3_doors_windows(701, "dublin-zero-setback-bay", tmp_path)
    assert Image.open(image_path).size == (960, 720)
    manifest = loads((tmp_path / "o3-runtime-review-manifest.json").read_text())
    assert manifest["review_status"] == "PENDING_VISUAL_INSPECTION"
    assert {
        "window-closeup",
        "door-closeup",
        "rear-door-closeup",
        "side-door-closeup",
        "integrated-bay-closeup",
        "porch-closeup",
        "soiling-light-film",
        "soiling-moderate-film",
        "soiling-heavy-film",
        "soiling-adhered-spot",
    } <= set(manifest["views"])
    assert set(manifest["passes"]) == {
        "shaded",
        "semantic-id",
        "collision",
        "normal",
        "edge",
    }
    assert manifest["semantic_colours"] == "GENESIS_COLORIZED_SEGMENTATION"
    assert manifest["preview_mode"] == "FAST_KINEMATIC_VISUAL"
    assert (
        manifest["operability_claim"] == "NOT_EVALUATED_O4_SIDE_HUNG_SECTIONS_REQUIRED"
    )
    assert manifest["camera_revision"] == "m8-o3-assembly-cameras-v3"
    assert {item["soiling_class"] for item in manifest["pane_soiling"]} == {
        "LIGHT_FILM",
        "MODERATE_FILM",
        "HEAVY_FILM",
        "ADHERED_SPOT",
    }
    assert manifest["soiling_texture"]["asset_id"] == "ambientcg-fingerprints009"
    assert manifest["soiling_texture"]["license"] == "CC0-1.0"
    assert manifest["soiling_texture"]["vertical_accumulation"] == {
        "top_fraction": 1.0,
        "bottom_fraction": FILM_BOTTOM_OPACITY_FRACTION,
        "falloff_power": FILM_TOP_ACCUMULATION_POWER,
        "direction": "PANE_LOCAL_TOP_TO_BOTTOM",
    }
    assert manifest["soiling_texture"]["texture_instances_per_pane"] == 10
    assert manifest["soiling_texture"]["source_scale_divisor"] == FILM_TEXTURE_SCALE
    assert manifest["soiling_texture"]["uniform_floor"] == FILM_UNIFORM_FLOOR
    assert manifest["soiling_texture"]["pattern_contrast"] == FILM_PATTERN_CONTRAST
    assert manifest["soiling_progress_views"] == {
        "partial_completed_passes": 2,
        "total_passes": 5,
        "partial_removed_instances": 4,
        "instances_per_pane": 10,
        "removal_granularity": "INDIVIDUAL_TEXTURE_INSTANCE",
        "removal_order": "PANE_LOCAL_LEFT_TO_RIGHT_TEXTURE_INSTANCES",
    }
    assert manifest["target_pane_count"] >= 4
    assert len(manifest["approach_window_ids"]) == 2
    assert {
        "house.bay.front.pane",
        "house.porch.canopy",
    } <= set(manifest["required_review_ids"])
    assert len(manifest["artifact_digests"]) == len(manifest["views"]) * 5 + 7
    assert (tmp_path / "soiling-light-film-partial-shaded.png").is_file()
    assert (tmp_path / "soiling-light-film-complete-shaded.png").is_file()
    assert "house.window.front.left.mullion.center" in manifest["runtime_mapping"]


def test_film_opacity_accumulates_toward_pane_top() -> None:
    specification = materialize_o1_runtime_specification(713, "dublin-zero-setback-bay")
    assignment = next(
        item
        for item in specification.pane_soiling
        if item.soiling_class is PaneSoilingClass.MODERATE_FILM
    )
    textures = film_opacity_textures(specification)
    complete_mask = textures[assignment.visual_object_ids[0]][0]
    quarter_height = complete_mask.shape[0] // 4

    assert complete_mask[:quarter_height].mean() > (
        complete_mask[-quarter_height:].mean() * 2.0
    )
    assert complete_mask.min() > 0
    partial_mask = opacity_after_removed_instances(complete_mask, completed_instances=4)
    assert partial_mask.min() > 0
    assert np.allclose(
        partial_mask.astype(np.float32),
        complete_mask.astype(np.float32) * 0.6,
        atol=0.5,
    )
