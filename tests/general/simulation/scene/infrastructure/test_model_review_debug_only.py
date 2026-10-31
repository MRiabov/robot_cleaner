"""Regression coverage for the retired bounds-diagram acceptance path."""

from pathlib import Path

import pytest

from robot_cleaner.simulation.scene.infrastructure.review.data_model_review import (
    render_m8_model_review,
    write_fixture_review_record,
)


def test_bounds_diagram_cannot_write_qualifying_review_record(tmp_path: Path) -> None:
    """A projected-bounds PNG remains a debug artifact regardless of inspection."""
    unit = render_m8_model_review("box", tmp_path / "debug")

    with pytest.raises(
        RuntimeError, match="M8_DEBUG_DIAGRAM_CANNOT_WRITE_REVIEW_RECORD"
    ):
        write_fixture_review_record(
            unit,
            tmp_path / "debug",
            tmp_path / "record.json",
            "reviewer",
        )
