"""Actual Genesis review coverage for O4 complex glazing."""

from json import loads
from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.simulation.genesis.o4 import render_o4_complex_glazing


pytestmark = [pytest.mark.genesis, pytest.mark.xdist_group(name="genesis")]


def test_o4_runtime_review_has_complex_glazing_closeups_with_all_passes(
    tmp_path: Path,
) -> None:
    image_path = render_o4_complex_glazing(
        101, "tralee-multi-glazed-bungalow", tmp_path
    )

    assert Image.open(image_path).size == (960, 720)
    manifest = loads((tmp_path / "o4-runtime-review-manifest.json").read_text())
    assert manifest["review_status"] == "PENDING_VISUAL_INSPECTION"
    assert {
        "gable-closeup",
        "bay-closeup",
        "conservatory-closeup",
        "cleaning-head-closeup",
        "arch-closeup",
        "circle-closeup",
        "ellipse-closeup",
        "trapezoid-closeup",
        "bow-bay-closeup",
        "oriel-closeup",
        "dormer-closeup",
        "clerestory-closeup",
    } <= set(manifest["views"])
    assert set(manifest["passes"]) == {
        "shaded",
        "semantic-id",
        "collision",
        "normal",
        "edge",
    }
    assert len(manifest["artifact_digests"]) == 101
    assert "house.conservatory.rear.mullion.1" in manifest["runtime_mapping"]
