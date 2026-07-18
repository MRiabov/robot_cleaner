"""Actual Genesis review coverage for O4 complex glazing."""

from json import loads
from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.simulation.genesis.environment.review.complex_glazing import (
    render_o4_complex_glazing_review,
)

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.mark.genesis_case("o4-review", "o4-review", "o4-review")
def test_o4_runtime_review_proves_operable_sections_and_hardware(
    tmp_path: Path,
) -> None:
    manifest_path = render_o4_complex_glazing_review(
        801, "dublin-operable-windows", tmp_path, resolution=(160, 120)
    )

    assert Image.open(tmp_path / "o4-complex-glazing.png").size == (160, 120)
    manifest = loads(manifest_path.read_text())
    assert manifest["review_status"] == "PENDING_VISUAL_INSPECTION"
    assert {
        "side-hung-closeup",
        "top-hung-closeup",
        "vertical-sash-closeup",
        "decorative-grid-closeup",
    } <= set(manifest["views"])
    assert not {
        "gable-closeup",
        "bay-closeup",
        "cleaning-head-closeup",
        "arch-closeup",
        "bow-bay-closeup",
        "conservatory-closeup",
    } & set(manifest["views"])
    assert set(manifest["passes"]) == {
        "shaded",
        "semantic-id",
        "collision",
        "normal",
        "edge",
    }
    assert len(manifest["artifact_digests"]) == len(manifest["views"]) * 5 + 1
    assert manifest["preview_mode"] == "FAST_KINEMATIC_VISUAL"
    assert "do not prove joints" in manifest["claim_boundary"]
    states = manifest["operable_window_states"]
    assert {state["style"] for state in states} == {
        "SIDE_HUNG_CASEMENT",
        "TOP_HUNG_AWNING",
        "VERTICAL_SLIDING_SASH",
    }
    assert all(
        hardware_id in manifest["runtime_mapping"]
        for state in states
        for hardware_id in state["hardware_ids"]
    )
