"""Fail-closed contracts for O5/O6 Genesis visual review entry points."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from robot_cleaner.simulation.genesis.environment.review.backyard_access import (
    O6_RUNTIME_VIEW_IDS,
    render_o6_backyard_access_review,
)
from robot_cleaner.simulation.genesis.environment.review.backyard_access import (
    _poses as o6_poses,
)
from robot_cleaner.simulation.genesis.environment.review.front_garden_access import (
    O5_RUNTIME_VIEW_IDS,
    render_o5_front_garden_access_review,
)
from robot_cleaner.simulation.genesis.environment.review.front_garden_access import (
    _poses as o5_poses,
)
from robot_cleaner.simulation.genesis.environment.review.outdoor_portfolio import (
    _shaded_surface_colours,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.environment.review.vegetation import (
    O7_RUNTIME_VIEW_IDS,
    _integrated_poses,
    render_o7_vegetation_review,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    _runtime_texture_surface,
)

pytestmark = pytest.mark.genesis


def test_runtime_foliage_surface_discards_resized_alpha_bleed(
    tmp_path: Path,
) -> None:
    texture_path = tmp_path / "foliage.png"
    Image.fromarray(
        np.asarray(
            (
                ((20, 80, 20, 0), (20, 80, 20, 253)),
                ((20, 80, 20, 254), (20, 80, 20, 255)),
            ),
            dtype=np.uint8,
        ),
        mode="RGBA",
    ).save(texture_path)
    gs = SimpleNamespace(
        textures=SimpleNamespace(ImageTexture=lambda **values: values),
        surfaces=SimpleNamespace(Default=lambda **values: values),
    )

    surface = _runtime_texture_surface(gs, texture_path)

    assert np.array_equal(
        surface["opacity_texture"]["image_array"],
        np.asarray(((0, 0), (255, 255)), dtype=np.uint8),
    )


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
    assert {
        "entrance-path-stair-toe-closeup",
        "front-garden-access-closeup",
        "front-gate-closeup",
        "side-gate-closeup",
        "side-gate-secondary-closeup",
    } <= set(O5_RUNTIME_VIEW_IDS)
    assert {
        "bottom",
        "foundation-entrance-path-join-close-up",
        "side-grade-elevation",
    }.isdisjoint(O5_RUNTIME_VIEW_IDS)
    assert {
        "side-access",
        "side-access-west-entry",
        "side-access-east-entry",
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


def test_access_review_poses_follow_zero_one_and_two_access_topology() -> None:
    zero = materialize_o1_runtime_specification(16, "tralee-multi-glazed-bungalow")
    one = materialize_o1_runtime_specification(0, "dublin-raised-basement-terrace")
    two = materialize_o1_runtime_specification(2, "dublin-raised-basement-terrace")

    assert not {view_id for view_id in o6_poses(zero) if view_id.endswith("-entry")}
    assert {view_id for view_id in o6_poses(one) if view_id.endswith("-entry")} == {
        "side-access-east-entry"
    }
    assert {view_id for view_id in o6_poses(two) if view_id.endswith("-entry")} == {
        "side-access-east-entry",
        "side-access-west-entry",
    }
    assert "side-gate-closeup" not in o5_poses(zero)
    assert "side-gate-closeup" in o5_poses(one)
    assert "side-gate-secondary-closeup" in o5_poses(two)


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
    lawn = by_id["garden.lawn.front"].geometry.world_bounds
    entrance_path = by_id["terrain.entrance-path"].geometry.world_bounds

    assert abs(root.world_bounds.minimum.z_m - trunk.world_bounds.minimum.z_m) < 0.01
    assert canopy.world_bounds.minimum.z_m < trunk.world_bounds.maximum.z_m - 0.25
    assert canopy.world_bounds.maximum.z_m > trunk.world_bounds.maximum.z_m + 1.0
    assert lawn.minimum.x_m <= canopy.world_bounds.minimum.x_m
    assert canopy.world_bounds.maximum.x_m <= lawn.maximum.x_m
    assert lawn.minimum.y_m <= canopy.world_bounds.minimum.y_m
    assert canopy.world_bounds.maximum.y_m <= lawn.maximum.y_m
    assert canopy.world_bounds.minimum.x_m - entrance_path.maximum.x_m >= 0.20


def test_o7_neighbour_hedge_closeup_looks_from_the_customer_garden() -> None:
    specification = materialize_o1_runtime_specification(3, "tralee-reference-12")
    neighbour = next(
        item
        for item in specification.objects
        if item.semantic_id == "boundary.east.neighbour-hedge.1"
    )

    camera_position = _integrated_poses(specification)["neighbour-hedge-closeup"][0]

    assert (
        neighbour.geometry.world_bounds.minimum.x_m - 1.6
        < camera_position[0]
        < neighbour.geometry.world_bounds.minimum.x_m
    )


def test_shaded_review_preserves_imported_cutout_materials() -> None:
    colours = _shaded_surface_colours(
        {
            "visual.hedge": "a" * 64,
            "visual.hedge.foliage-core": "c" * 64,
            "wall.procedural": "b" * 64,
        },
        {
            "visual.hedge": "GRASS",
            "wall.procedural": "BRICK",
        },
        {"a" * 64: Path("hedge.runtime.glb")},
    )

    assert "visual.hedge" not in colours
    assert colours["visual.hedge.foliage-core"] == (0.12, 0.31, 0.08)
    assert colours["wall.procedural"] == (0.48, 0.22, 0.14)
