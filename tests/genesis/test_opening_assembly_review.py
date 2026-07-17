"""Actual Genesis review coverage for O3 doors and base window assemblies."""

from json import loads
from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.simulation.genesis.environment.review.opening_assemblies import (
    render_o3_doors_windows,
)

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.mark.genesis_case("o3-review", "o3-review", "o3-review")
def test_o3_runtime_review_has_window_and_door_closeups_with_all_passes(
    tmp_path: Path,
) -> None:
    image_path = render_o3_doors_windows(
        202, "dublin-raised-basement-terrace", tmp_path
    )
    assert Image.open(image_path).size == (960, 720)
    manifest = loads((tmp_path / "o3-runtime-review-manifest.json").read_text())
    assert manifest["review_status"] == "PENDING_VISUAL_INSPECTION"
    assert {
        "window-closeup",
        "door-closeup",
        "rear-door-closeup",
        "side-door-closeup",
    } <= set(manifest["views"])
    assert set(manifest["passes"]) == {
        "shaded",
        "semantic-id",
        "collision",
        "normal",
        "edge",
    }
    assert manifest["semantic_colours"] == "GENESIS_COLORIZED_SEGMENTATION"
    assert len(manifest["artifact_digests"]) == len(manifest["views"]) * 5 + 1
    assert "house.window.front.left.mullion.center" in manifest["runtime_mapping"]
