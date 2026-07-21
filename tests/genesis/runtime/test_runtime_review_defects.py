"""P3 adversarial review cases must be real Genesis rasters with failed verdicts."""

from hashlib import sha256
from json import loads
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from robot_cleaner.evaluation.evidence.visual_review import ReviewCriterion
from robot_cleaner.simulation.genesis.environment.review.defects import (
    RuntimeReviewDefectId,
    render_runtime_review_defect_portfolio,
)

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.mark.genesis_case(
    "runtime-defect-inverted-normals",
    "runtime-defect-floating-geometry",
    "runtime-defect-intersecting-geometry",
    "runtime-defect-wrong-scale",
    "runtime-defect-bad-collision-fit",
)
def test_runtime_review_defects_render_real_genesis_failure_evidence(
    tmp_path: Path,
) -> None:
    manifest_path = render_runtime_review_defect_portfolio(
        tmp_path, resolution=(320, 240)
    )

    manifest = loads(manifest_path.read_text(encoding="utf-8"))
    results = {entry["defect_id"]: entry for entry in manifest["results"]}
    assert manifest["evidence_kind"] == "GENESIS_CAMERA"
    assert set(results) == {item.value for item in RuntimeReviewDefectId}
    assert {
        results["inverted-normals"]["criterion"],
        results["floating-geometry"]["criterion"],
        results["intersecting-geometry"]["criterion"],
        results["wrong-scale"]["criterion"],
        results["bad-collision-fit"]["criterion"],
    } == {
        ReviewCriterion.NORMALS_TOPOLOGY.value,
        ReviewCriterion.INTERSECTIONS_FLOATING.value,
        ReviewCriterion.PROPORTIONS_SCALE.value,
        ReviewCriterion.COLLISION_PROXY_FIT.value,
    }
    assert results["inverted-normals"]["pass_id"] == "normal"
    assert results["bad-collision-fit"]["pass_id"] == "collision"
    for result in results.values():
        image_path = tmp_path / result["image_name"]
        pixels = np.asarray(Image.open(image_path).convert("RGB"))
        assert Image.open(image_path).size == (320, 240)
        assert result["verdict"] == "FAIL"
        assert result["evidence_kind"] == "GENESIS_CAMERA"
        assert sha256(image_path.read_bytes()).hexdigest() == result["image_sha256"]
        assert len(np.unique(pixels.reshape(-1, 3), axis=0)) > 8
