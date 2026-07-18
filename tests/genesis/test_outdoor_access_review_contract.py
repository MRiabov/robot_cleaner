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
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.environment.review.vegetation import (
    O7_RUNTIME_VIEW_IDS,
    render_o7_vegetation_review,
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
    assert {
        "front",
        "rear",
        "left",
        "right",
        "top",
        "bottom",
        "three-quarter-west",
        "three-quarter-east",
        "rear-garden",
    } <= set(O7_RUNTIME_VIEW_IDS)


def test_o7_review_rejects_uninspectable_resolution_before_materialization(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="O7_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL"):
        render_o7_vegetation_review(
            3,
            "tralee-reference-12",
            tmp_path,
            resolution=(63, 64),
        )


def test_o7_materialized_tree_preserves_assembled_crown_height() -> None:
    specification = materialize_o1_runtime_specification(3, "tralee-reference-12")
    by_id = {item.semantic_id: item for item in specification.objects}
    root = by_id["tree.front.root"].geometry
    trunk = by_id["tree.front.trunk"].geometry
    canopy = by_id["tree.front.canopy"].geometry

    assert abs(root.world_bounds.minimum.z_m - trunk.world_bounds.minimum.z_m) < 0.01
    assert canopy.center_z_m > trunk.center_z_m + 2.5
