"""M8 dirty-window variation and bounded supervision-truth regressions."""

import pytest
from pydantic import ValidationError

from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.openings.models import (
    PaneSoilingClass,
    PaneSoilingRegion,
    ResidentialPaneSoiling,
)
from robot_cleaner.simulation.scene.features.openings.soiling import (
    removed_soiling_instance_ids,
    removed_soiling_visual_ids,
    soiling_instance_ids,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import InteractionRole, SceneObjectType


def test_scene_contains_clean_windows_and_four_distinct_dirty_window_strata() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")

    dirty_windows = {item.window_id for item in scene.pane_soiling}
    all_windows = {item.window_id for item in scene.pane_surfaces}
    classes_by_window = {
        window_id: {
            item.soiling_class
            for item in scene.pane_soiling
            if item.window_id == window_id
        }
        for window_id in dirty_windows
    }

    assert len(dirty_windows) == 4
    assert dirty_windows < all_windows
    pane_by_id = {item.semantic_id: item for item in scene.objects}
    elevated_windows = set(
        sorted(
            all_windows,
            key=lambda window_id: min(
                pane_by_id[surface.pane_id].geometry.world_frame_bounds.minimum.z_m
                for surface in scene.pane_surfaces
                if surface.window_id == window_id
            ),
            reverse=True,
        )[:4]
    )
    assert dirty_windows == elevated_windows
    assert {frozenset(value) for value in classes_by_window.values()} == {
        frozenset({PaneSoilingClass.LIGHT_FILM}),
        frozenset({PaneSoilingClass.MODERATE_FILM}),
        frozenset({PaneSoilingClass.HEAVY_FILM}),
        frozenset({PaneSoilingClass.ADHERED_SPOT}),
    }


def test_soiling_truth_is_seeded_bounded_and_labels_extra_treatment() -> None:
    generator = ResidentialSceneGenerator()
    first = generator.generate(101, "tralee-multi-glazed-bungalow")
    repeated = generator.generate(101, "tralee-multi-glazed-bungalow")
    changed = generator.generate(102, "tralee-multi-glazed-bungalow")

    assert first.pane_soiling == repeated.pane_soiling
    assert first.pane_soiling != changed.pane_soiling
    assert all(item.generation_seed == 101 for item in first.pane_soiling)
    assert all(
        region.area_fraction <= 0.25
        for item in first.pane_soiling
        for region in item.regions
    )
    assert {item.soiling_class: item.severity for item in first.pane_soiling} == {
        PaneSoilingClass.LIGHT_FILM: 0.25,
        PaneSoilingClass.MODERATE_FILM: 0.50,
        PaneSoilingClass.HEAVY_FILM: 0.80,
        PaneSoilingClass.ADHERED_SPOT: 0.95,
    }
    assert {
        item.soiling_class: (item.extra_pass_count, item.extra_scrub_required)
        for item in first.pane_soiling
    } == {
        PaneSoilingClass.LIGHT_FILM: (1, False),
        PaneSoilingClass.MODERATE_FILM: (1, False),
        PaneSoilingClass.HEAVY_FILM: (2, False),
        PaneSoilingClass.ADHERED_SPOT: (2, True),
    }


def test_soiling_visuals_are_non_colliding_pane_children_outside_the_glass() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}

    for assignment in scene.pane_soiling:
        pane = by_id[assignment.pane_id]
        assert isinstance(pane.geometry, BoxGeometry)
        if assignment.soiling_class is PaneSoilingClass.ADHERED_SPOT:
            assert len(assignment.visual_scene_object_ids) == len(assignment.regions)
        else:
            assert len(assignment.visual_scene_object_ids) == 1
        for visual_id in assignment.visual_scene_object_ids:
            visual = by_id[visual_id]
            assert visual.scene_object_type is SceneObjectType.PANE_SOILING
            assert visual.interaction_role is InteractionRole.KINEMATIC_VISUAL
            assert visual.parent_id == pane.semantic_id
            assert visual.protected and visual.reachable is False
            assert isinstance(visual.geometry, (BoxGeometry, PolygonPaneGeometry))
            if assignment.soiling_class is PaneSoilingClass.ADHERED_SPOT:
                assert isinstance(visual.geometry, PolygonPaneGeometry)
            else:
                assert isinstance(visual.geometry, BoxGeometry)
                assert "pane-soiling-textured-film" in visual.tags
                assert "texture-ambientcg-fingerprints009" in visual.tags
            elevation = assignment.window_id.split(".")[2]
            if elevation == "front":
                assert visual.geometry.world_frame_bounds.maximum.y_m < (
                    pane.geometry.world_frame_bounds.minimum.y_m
                )
            elif elevation == "rear":
                assert visual.geometry.world_frame_bounds.minimum.y_m > (
                    pane.geometry.world_frame_bounds.maximum.y_m
                )
            elif elevation == "side":
                side = assignment.window_id.split(".")[3]
                if side == "east":
                    assert visual.geometry.world_frame_bounds.minimum.x_m > (
                        pane.geometry.world_frame_bounds.maximum.x_m
                    )
                else:
                    assert visual.geometry.world_frame_bounds.maximum.x_m < (
                        pane.geometry.world_frame_bounds.minimum.x_m
                    )


def test_film_soiling_is_removed_progressively_by_completed_vertical_passes() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    assignment = next(
        item
        for item in scene.pane_soiling
        if item.soiling_class is PaneSoilingClass.MODERATE_FILM
    )

    assert (
        removed_soiling_visual_ids(assignment, completed_passes=0, total_passes=5)
        == frozenset()
    )
    assert removed_soiling_visual_ids(
        assignment, completed_passes=2, total_passes=5
    ) == frozenset(soiling_instance_ids(assignment)[:4])
    assert removed_soiling_visual_ids(
        assignment, completed_passes=5, total_passes=5
    ) == frozenset(soiling_instance_ids(assignment))

    with pytest.raises(ValueError, match="PANE_SOILING_COMPLETED_PASSES_INVALID"):
        removed_soiling_visual_ids(assignment, completed_passes=6, total_passes=5)

    assert removed_soiling_instance_ids(assignment, completed_instances=1) == frozenset(
        soiling_instance_ids(assignment)[:1]
    )
    with pytest.raises(ValueError, match="PANE_SOILING_COMPLETED_INSTANCES_INVALID"):
        removed_soiling_instance_ids(assignment, completed_instances=11)


def test_soiling_contract_rejects_oversized_region_and_invalid_scrub_label() -> None:
    with pytest.raises(ValidationError, match="PANE_SOILING_REGION_AREA_EXCEEDED"):
        PaneSoilingRegion(u_min=0.1, v_min=0.1, u_max=0.8, v_max=0.8)

    with pytest.raises(ValidationError, match="PANE_SOILING_SCRUB_LABEL_MISMATCH"):
        ResidentialPaneSoiling(
            generation_seed=1,
            pane_id="pane",
            window_id="window",
            soiling_class=PaneSoilingClass.HEAVY_FILM,
            severity=0.8,
            regions=(PaneSoilingRegion(u_min=0.1, v_min=0.1, u_max=0.3, v_max=0.3),),
            extra_pass_count=2,
            extra_scrub_required=True,
            visual_scene_object_ids=("pane.soiling",),
        )
