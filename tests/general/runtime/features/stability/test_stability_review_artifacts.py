"""Acceptance tests for checked-in Milestone 4 review evidence."""

import csv
import json
from pathlib import Path

from PIL import Image

from robot_cleaner.runtime.features.stability.evaluator import load_stability_parameters
from robot_cleaner.runtime.features.stability.review import (
    load_review_manifest,
    write_stability_review_artifacts,
)


def test_fixed_seed_review_bundle_contains_safe_and_rejected_evidence(
    tmp_path: Path,
) -> None:
    """Every review scenario emits a valid inspectable image and tabular outcome."""
    root = Path(__file__).parents[5]
    artifacts = write_stability_review_artifacts(
        load_stability_parameters(root / "config/stability/p0-feasibility-v1.json"),
        load_review_manifest(root / "config/stability/p0-review-scenarios-v1.json"),
        tmp_path,
    )

    assert [path.stem for path in artifacts.scenario_images] == [
        "nominal-safe",
        "unsafe-wind",
        "stale-insufficient-support",
    ]
    for path in (*artifacts.scenario_images, artifacts.margin_plot):
        with Image.open(path) as image:
            assert image.format == "PNG"
            assert image.width >= 1000
            assert image.height >= 500

    with artifacts.summary_csv.open(newline="") as file:
        rows = list(csv.DictReader(file))
    summary = json.loads(artifacts.summary_json.read_text())
    by_id = {row["scenario_id"]: row for row in rows}

    assert len(rows) == len(summary) == 3
    assert by_id["nominal-safe"]["safe_to_clean"] == "True"
    assert by_id["unsafe-wind"]["reason_codes"] == "NEGATIVE_MARGIN"
    assert "STALE_SUPPORT_LOAD" in by_id["stale-insufficient-support"]["reason_codes"]
