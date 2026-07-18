"""Contracts for binding M5 review evidence to exact M8 window geometry."""

import pytest

from robot_cleaner.domain.procedural_environment import BoxGeometry
from robot_cleaner.simulation.brush import BrushParameters
from robot_cleaner.simulation.genesis.robot.cleaning.geometry import pane_front_x
from robot_cleaner.simulation.genesis.robot.cleaning.review import (
    build_m5_residential_review_scene,
)


def test_review_scene_reuses_exact_m8_pane_and_window_assembly() -> None:
    review = build_m5_residential_review_scene(
        701, "dublin-zero-setback-bay", "house.window.front.left.pane"
    )
    source = review.source_pane.geometry

    assert isinstance(source, BoxGeometry)
    assert review.target.geometry.width_m == source.size_x_m
    assert review.target.geometry.height_m == source.size_z_m
    assert "house.window.front.left.frame.west" in review.context_semantic_ids
    assert "house.window.front.left.mullion.center" in review.context_semantic_ids
    assert "house.facade.front.band.1.pier.0" in review.context_semantic_ids

    colliders = tuple(asset for asset in review.assets if asset.collision)
    assert len(colliders) == 1
    assert colliders[0].name.endswith("house.window.front.left.pane")
    assert colliders[0].center_m[0] - source.size_y_m / 2.0 == pytest.approx(
        pane_front_x(BrushParameters(seed=701))
    )


def test_review_scene_fails_when_requested_pane_is_not_cleanable() -> None:
    with pytest.raises(ValueError, match="M5_REVIEW_PANE_NOT_CLEANABLE"):
        build_m5_residential_review_scene(
            701, "dublin-zero-setback-bay", "house.bay.front.pane"
        )


def test_review_scene_fails_when_requested_pane_does_not_exist() -> None:
    with pytest.raises(ValueError, match="M5_REVIEW_PANE_NOT_FOUND"):
        build_m5_residential_review_scene(
            701, "dublin-zero-setback-bay", "house.window.missing.pane"
        )
