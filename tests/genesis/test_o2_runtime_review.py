"""Actual Genesis render coverage for O2 structural mesh assembly."""

from json import loads
from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.simulation.genesis.o2 import render_o2_house_structural


pytestmark = [pytest.mark.genesis, pytest.mark.xdist_group(name="genesis")]


def test_o2_runtime_render_contains_compiled_structural_house(tmp_path: Path) -> None:
    image_path = render_o2_house_structural(
        202, "dublin-raised-basement-terrace", tmp_path
    )
    assert Image.open(image_path).size == (960, 720)
    mapping = loads((tmp_path / "o2-house-structural-mapping.json").read_text())
    assert "house.roof.west" in mapping
    manifest = loads((tmp_path / "o2-runtime-review-manifest.json").read_text())
    assert manifest["review_status"] == "PENDING_VISUAL_INSPECTION"
    assert set(manifest["passes"]) == {
        "shaded",
        "semantic-id",
        "collision",
        "normal",
        "edge",
    }
    assert len(manifest["artifact_digests"]) == 41
    for view_id in manifest["views"]:
        for pass_id in manifest["passes"]:
            assert (tmp_path / f"{view_id}-{pass_id}.png").is_file()
