"""Real Genesis smoke evidence for the M8 P1 shared geometry fixture."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.simulation.genesis.geometry.fixture import render_p1_fixture

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.mark.genesis_case("p1-fixture")
def test_p1_fixture_materializes_nested_pitched_polygon_and_imported_geometry(
    tmp_path: Path,
) -> None:
    manifest_path = render_p1_fixture(tmp_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    image_path = manifest_path.parent / "p1-fixture.png"

    with Image.open(image_path) as image:
        assert image.size == (960, 720)
        assert image.getbbox() is not None
    assert set(manifest["semantic_ids"]) == {
        "fixture.terrain",
        "fixture.nested-parent",
        "fixture.nested-child",
        "fixture.pitched-member",
        "fixture.extruded-gable",
        "fixture.imported-mesh",
    }
    assert set(manifest["bounds"]) == set(manifest["semantic_ids"]) - {
        "fixture.terrain"
    }
    assert set(manifest["runtime_bounds"]) == set(manifest["semantic_ids"])
    assert max(manifest["runtime_aabb_max_error_m"].values()) <= 1.0e-6
    assert len(manifest["fixture_geometry_digest"]) == 64
    assert manifest["collision_enabled"] is False
    assert manifest["visible_entity_count"] == len(manifest["semantic_ids"])
    assert 1 <= manifest["render_attempts"] <= 8
