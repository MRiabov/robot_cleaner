"""Reference-derived decorative glazing grids remain visual scene detail."""

from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import InteractionRole, SceneObjectType


def test_o4_georgian_grids_are_between_glass_visual_members() -> None:
    scene = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    by_id = {item.semantic_id: item for item in scene.objects}
    bars = tuple(item for item in scene.objects if "between-glass-grid" in item.tags)

    assert bars
    assert all(
        item.semantic_id.startswith("house.window.front.centre-west.pane")
        and item.scene_object_type is SceneObjectType.WINDOW_FRAME
        and item.interaction_role is InteractionRole.KINEMATIC_VISUAL
        and not item.protected
        and item.parent_id is not None
        and item.semantic_id.startswith(f"{item.parent_id}.decorative-grid.")
        for item in bars
    )
    assert all(
        item.geometry.world_frame_bounds.maximum.y_m
        < by_id[item.parent_id].geometry.world_frame_bounds.minimum.y_m
        for item in bars
        if item.parent_id is not None
    )


def test_o4_review_frontage_exercises_every_reference_derived_vertical_group() -> None:
    scene = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    tags = {tag for item in scene.objects for tag in item.tags}

    assert {
        "four-light",
        "three-light",
        "picture-with-sidelights",
        "unequal-vertical-narrow-east",
        "unequal-vertical-narrow-west",
        "sash-two-part",
    } <= tags


def test_o4_georgian_grids_do_not_split_cleanable_pane_truth() -> None:
    scene = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    bars = tuple(item for item in scene.objects if "between-glass-grid" in item.tags)
    structural_panes = tuple(
        item
        for item in scene.objects
        if item.scene_object_type is SceneObjectType.PANE
        and item.semantic_id.startswith("house.window.front.centre-west.pane")
    )

    assert len(structural_panes) == 3
    assert {item.semantic_id for item in structural_panes} <= {
        surface.pane_id for surface in scene.pane_surfaces
    }
    assert not {item.semantic_id for item in bars} & {
        surface.pane_id for surface in scene.pane_surfaces
    }
    assert not {item.semantic_id for item in bars} & set(
        scene.job_specification.target_pane_ids
    )


def test_o4_reference_seven_carries_observed_decorative_grid() -> None:
    scene = ResidentialSceneGenerator().generate(7, "tralee-reference-07")

    assert any("georgian-grid" in item.tags for item in scene.objects)
