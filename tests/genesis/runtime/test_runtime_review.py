"""P3 proof that review images are camera renders of Genesis runtime geometry."""

from json import loads
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from robot_cleaner.evaluation.evidence.visual_review import ReviewCriterion
from robot_cleaner.simulation.genesis.environment.review.runtime import (
    render_runtime_fixture_review,
)
from robot_cleaner.simulation.genesis.geometry.fixture import (
    p1_fixture_geometry_digest,
    p1_native_terrain_digest,
)

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.mark.genesis_case("p1-review", "p1-review", "p1-review")
def test_runtime_review_writes_real_genesis_passes_and_runtime_mapping(
    tmp_path: Path,
) -> None:
    manifest_path = render_runtime_fixture_review(tmp_path, resolution=(320, 240))

    manifest = loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["scene_id"] == "p1-fixture"
    assert len(manifest["runtime_mapping"]) == 6
    assert set(manifest["passes"]) == {
        "shaded",
        "semantic-id",
        "world-bounds",
        "collision",
        "normal",
        "edge",
    }
    assert manifest["fixture_geometry_digest"] == p1_fixture_geometry_digest()
    assert manifest["native_terrain_digest"] == p1_native_terrain_digest()
    assert manifest["evidence"]["evidence_kind"] == "GENESIS_CAMERA"
    assert len(manifest["evidence_digest"]) == 64
    review_checks = {
        entry["criterion"]: entry for entry in manifest["evidence"]["checks"]
    }
    assert set(review_checks) == {criterion.value for criterion in ReviewCriterion}
    assert review_checks["MATERIAL_UV"]["verdict"] == "NOT_APPLICABLE"
    assert review_checks["NORMALS_TOPOLOGY"]["verdict"] == "NOT_IMPLEMENTED"
    assert review_checks["NORMALS_TOPOLOGY"]["evidence_passes"] == ["normal", "edge"]
    assert set(manifest["world_bounds"]) == set(manifest["runtime_mapping"]) - {
        "fixture.terrain"
    }
    assert all(
        entry["genesis_entity_name"] == semantic_id
        and set(entry["runtime_bounds"]) == {"minimum", "maximum"}
        for semantic_id, entry in manifest["runtime_mapping"].items()
    )
    assert (
        manifest["runtime_mapping"]["fixture.terrain"]["delivery"]
        == "native-genesis-terrain"
    )
    assert "fixed" in manifest["runtime_mode"]
    assert all(
        entry["delivery"] == "openusd-stage"
        and entry["runtime_aabb_max_error_m"] <= 1.0e-6
        for semantic_id, entry in manifest["runtime_mapping"].items()
        if semantic_id != "fixture.terrain"
    )
    assert "NOT_APPLICABLE" in manifest["overlays"]["anchors_support"]
    orthographic_views = {"front", "rear", "left", "right", "top", "bottom"}
    assert set(manifest["camera_calibrations"]) == set(manifest["views"])
    for view_id in orthographic_views:
        calibration = manifest["camera_calibrations"][view_id]
        assert calibration["projection"] == "ORTHOGRAPHIC_EQUIVALENT_PINHOLE"
        assert calibration["orthographic_equivalent_distance_m"] == 2000.0
        assert calibration["maximum_depth_extent_m"] == 12.0
        assert calibration["maximum_scale_distortion"] < 0.007
        assert calibration["far_m"] > calibration["orthographic_equivalent_distance_m"]
    assert (
        manifest["camera_calibrations"]["perspective-north-east"]["projection"]
        == "PERSPECTIVE_PINHOLE"
    )
    shaded = np.asarray(Image.open(tmp_path / "perspective-north-east-shaded.png"))
    normal = np.asarray(Image.open(tmp_path / "perspective-north-east-normal.png"))
    semantic = np.asarray(
        Image.open(tmp_path / "perspective-north-east-semantic-id.png")
    )
    collision = np.asarray(
        Image.open(tmp_path / "perspective-north-east-collision.png")
    )
    bounds = np.asarray(
        Image.open(tmp_path / "perspective-north-east-world-bounds.png")
    )
    assert len(np.unique(shaded.reshape(-1, 3), axis=0)) > 8
    assert len(np.unique(normal.reshape(-1, 3), axis=0)) > 8
    assert not np.array_equal(semantic, collision)
    assert not np.array_equal(shaded, bounds)
    assert all(
        (tmp_path / f"{view_id}-{pass_id}.png").is_file()
        for view_id in manifest["views"]
        for pass_id in manifest["passes"]
    )
    assert "NOT_APPLICABLE" in manifest["eligibility"]["MATERIAL_UV"]


def test_runtime_review_rejects_unknown_scene(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="RUNTIME_REVIEW_UNKNOWN_SCENE"):
        render_runtime_fixture_review(tmp_path, scene_id="schematic")
