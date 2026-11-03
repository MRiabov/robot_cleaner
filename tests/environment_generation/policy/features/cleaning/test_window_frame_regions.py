"""The window target derives a region for every plastic member on the glass."""

from __future__ import annotations

import pytest

from robot_cleaner.policy.features.cleaning.window.cleaning import (
    WindowTargetSet,
    build_window_target,
)
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStrokePhase,
    CleaningStrokeRegion,
)
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)

_WINDOW_ID = "house.window.front.centre-east"


def _target() -> WindowTargetSet:
    scene = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    return build_window_target(scene, _WINDOW_ID)


def test_every_plastic_member_is_a_required_frame_region() -> None:
    target = _target()
    regions = {
        region.region_id.removeprefix(f"{_WINDOW_ID}."): region
        for region in target.geometry.frame_regions
    }

    assert set(regions) == {
        "frame.top",
        "frame.bottom",
        "frame.west",
        "frame.east",
        "mullion.center",
        "mullion.variant.0",
    }
    classes = {region.contact_region for region in target.geometry.frame_regions}
    assert classes == {
        CleaningStrokeRegion.FRAME_TOP,
        CleaningStrokeRegion.FRAME_BOTTOM,
        CleaningStrokeRegion.FRAME_STILE,
        CleaningStrokeRegion.FRAME_MULLION,
    }
    for region in target.geometry.frame_regions:
        assert region.proud_of_glass_m == pytest.approx(0.0225, abs=0.002)


def test_the_wall_returns_and_the_sill_are_not_frame_regions() -> None:
    target = _target()
    region_ids = {region.region_id for region in target.geometry.frame_regions}

    assert f"{_WINDOW_ID}.lintel" not in region_ids
    assert f"{_WINDOW_ID}.reveal.west" not in region_ids
    assert f"{_WINDOW_ID}.reveal.east" not in region_ids
    assert f"{_WINDOW_ID}.sill" not in region_ids


def test_between_glass_georgian_bars_are_not_frame_regions() -> None:
    """The gridded window's visual-only bars neither classify nor become regions."""
    scene = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    gridded = "house.window.front.centre-west"
    assert any(".decorative-grid." in item.semantic_id for item in scene.objects)

    target = build_window_target(scene, gridded)

    region_ids = {region.region_id for region in target.geometry.frame_regions}
    assert f"{gridded}.frame.top" in region_ids
    assert not any(".decorative-grid." in region_id for region_id in region_ids)


def test_the_plan_sweeps_every_frame_region_at_its_own_depth() -> None:
    target = _target()
    planner = TopFirstWindowPlanner(
        brush_width_m=0.38,
        brush_height_m=0.12,
        overlap_ratio=0.20,
        pane_coverage_width_fraction=0.90,
    )
    plan = planner.plan(target.geometry)

    frame_strokes = [
        stroke
        for stroke in plan.strokes
        if stroke.phase is CleaningStrokePhase.FRAME_PASS
    ]
    swept = {stroke.contact_region_id for stroke in frame_strokes}
    above_floor = {
        region.region_id
        for region in target.geometry.frame_regions
        if region.contact_region is not CleaningStrokeRegion.FRAME_TOP
        and region.upper_y_m > 0.0
    }
    assert swept == above_floor
    # The bottom rail is entirely below the glass bottom at this working
    # position, so the reach floor records it best-effort with no stroke.
    assert f"{_WINDOW_ID}.frame.bottom" not in swept

    for stroke in frame_strokes:
        region = next(
            region
            for region in target.geometry.frame_regions
            if region.region_id == stroke.contact_region_id
        )
        assert stroke.proud_of_glass_m == pytest.approx(
            region.proud_of_glass_m, abs=1.0e-9
        )
        assert region.lower_x_m <= min(stroke.start.x_m, stroke.end.x_m)
        assert max(stroke.start.x_m, stroke.end.x_m) <= region.upper_x_m
        assert region.lower_y_m <= min(stroke.start.y_m, stroke.end.y_m)
        assert max(stroke.start.y_m, stroke.end.y_m) <= region.upper_y_m

    top = [
        stroke
        for stroke in plan.strokes
        if stroke.contact_region is CleaningStrokeRegion.FRAME_TOP
    ]
    assert top
    assert {stroke.contact_region_id for stroke in top} == {f"{_WINDOW_ID}.frame.top"}
    assert plan.path_within_window
