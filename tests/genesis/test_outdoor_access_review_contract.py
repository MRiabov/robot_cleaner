"""Fail-closed contracts for O5/O6 Genesis visual review entry points."""

from pathlib import Path

import pytest

from robot_cleaner.simulation.genesis.environment.review.backyard_access import (
    O6_RUNTIME_VIEW_IDS,
    render_o6_backyard_access_review,
)
from robot_cleaner.simulation.genesis.environment.review.front_garden_access import (
    O5_RUNTIME_VIEW_IDS,
    render_o5_front_garden_access_review,
)

pytestmark = pytest.mark.genesis


def test_o5_review_rejects_uninspectable_resolution_before_materialization(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="O5_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL"):
        render_o5_front_garden_access_review(
            0,
            "dublin-raised-basement-terrace",
            tmp_path,
            resolution=(63, 64),
        )


def test_o6_review_rejects_uninspectable_resolution_before_materialization(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="O6_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL"):
        render_o6_backyard_access_review(
            2,
            "dublin-raised-basement-terrace",
            tmp_path,
            resolution=(64, 63),
        )


def test_outdoor_review_portfolios_include_dedicated_access_evidence() -> None:
    assert {"front-garden-access-closeup", "side-gate-closeup"} <= set(
        O5_RUNTIME_VIEW_IDS
    )
    assert "bottom" not in O5_RUNTIME_VIEW_IDS
    assert {
        "side-access",
        "backyard-oblique",
        "rear-facade",
        "robot-height",
        "overhead",
    } <= set(O6_RUNTIME_VIEW_IDS)
