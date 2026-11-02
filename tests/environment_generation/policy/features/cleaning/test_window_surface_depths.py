"""The window target measures where each member's face actually is."""

from __future__ import annotations

import pytest

from robot_cleaner.policy.features.cleaning.window.cleaning import (
    WindowTargetSet,
    build_window_target,
)
from robot_cleaner.policy.features.cleaning.window.models import CleaningStrokeRegion
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


def _window_target() -> tuple[ResidentialSceneSpec, WindowTargetSet]:
    scene = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    return scene, build_window_target(scene, scene.approach_poses[0].window_id)


def test_a_frame_stroke_is_measured_from_the_frame_face_not_the_glass() -> None:
    """One glass depth for every surface is what drove the brush through a frame.

    The glass is seated inside the frame's depth, so the plastic face stands
    22.5 mm in front of it. A stroke on a plastic member aimed at the glass
    plane is aimed inside the member it is meant to touch. The reveal is behind
    the frame and the lintel and sill are wall returns, so none is a region.
    """
    _, target = _window_target()
    proud = target.region_proud_of_glass_m
    assert proud[CleaningStrokeRegion.GLASS] == 0.0
    assert proud[CleaningStrokeRegion.FRAME_TOP] == pytest.approx(0.0225, abs=0.002)
    assert proud[CleaningStrokeRegion.FRAME_BOTTOM] == pytest.approx(0.0225, abs=0.002)
    assert proud[CleaningStrokeRegion.FRAME_STILE] == pytest.approx(0.0225, abs=0.002)
    assert proud[CleaningStrokeRegion.FRAME_MULLION] == pytest.approx(0.0225, abs=0.002)
    assert CleaningStrokeRegion.REVEAL not in proud
    assert CleaningStrokeRegion.LINTEL not in proud


def test_the_projecting_sill_and_lintel_are_recorded_as_approach_obstacles() -> None:
    _, target = _window_target()
    obstacles = {item.obstacle_id: item for item in target.approach_obstacles}
    sill = obstacles[f"{target.frame.window_id}.sill"]
    lintel = obstacles[f"{target.frame.window_id}.lintel"]
    assert sill.exterior_depth_m == pytest.approx(0.2900, abs=0.002)
    assert lintel.exterior_depth_m == pytest.approx(0.2500, abs=0.002)
    # The sill starts below the window origin and ends below the glass bottom.
    assert sill.upper_y_m < 0.0
    _scene, _target = _window_target()


def test_the_sill_top_sits_only_85_mm_below_the_lowest_glass() -> None:
    """This ratio is why a straight boom cannot serve the bottom pane coverage band.

    A boom that must reach glass 85 mm above a sill lip that projects 272.5 mm
    crosses the lip's height while it is still almost at the glass plane, so no
    stand-off clears it; the limit is the brush's reach past the boom tip.
    """
    scene, target = _window_target()
    objects = {item.semantic_id: item for item in scene.objects}
    sill = objects[f"{target.frame.window_id}.sill"]
    assert isinstance(sill.geometry, BoxGeometry)
    sill_top_m = sill.geometry.center_z_m + sill.geometry.size_z_m / 2.0
    sill_front_m = sill.geometry.center_y_m - sill.geometry.size_y_m / 2.0
    glass_front_m = target.frame.origin[1] - target.frame.glass_depth_m
    assert target.frame.origin[2] - sill_top_m == pytest.approx(0.085, abs=0.010)
    assert glass_front_m - sill_front_m == pytest.approx(0.2725, abs=0.010)
