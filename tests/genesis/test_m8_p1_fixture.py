"""Real Genesis smoke evidence for the M8 P1 shared geometry fixture."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from robot_cleaner.simulation.genesis.p1_fixture import render_p1_fixture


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
