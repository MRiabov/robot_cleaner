"""The estimated map becomes the volumes the planner and the guardrail share."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

_REVIEW_ROOT = Path(__file__).resolve().parents[5] / "scripts" / "manual-verification"
if str(_REVIEW_ROOT) not in sys.path:
    sys.path.insert(0, str(_REVIEW_ROOT))

from review.keep_out import scene_keep_out  # noqa: E402

from robot_cleaner.policy.features.cleaning.window.cleaning import (  # noqa: E402
    WindowTargetSet,
    build_window_target,
)
from robot_cleaner.runtime.features.mast_guardrail.models import (  # noqa: E402
    P0_MAST_GUARDRAIL_PARAMETERS,
    MastGuardrailKeepOutSource,
    MastGuardrailKeepOutVolumeSet,
    MastGuardrailVolumeClass,
)
from robot_cleaner.simulation.hardware_definition.brush import (  # noqa: E402
    BrushParameters,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (  # noqa: E402
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec  # noqa: E402


def _keep_out() -> tuple[
    ResidentialSceneSpec, WindowTargetSet, MastGuardrailKeepOutVolumeSet
]:
    scene = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    target = build_window_target(scene, scene.approach_poses[0].window_id)
    return (
        scene,
        target,
        scene_keep_out(
            scene,
            target,
            parameters=P0_MAST_GUARDRAIL_PARAMETERS,
            brush=BrushParameters(),
            observed_at_s=0.0,
        ),
    )


def test_the_target_pane_and_frame_regions_are_the_tips_only_exemption() -> None:
    scene, target, keep_out = _keep_out()
    by_id = {volume.scene_object_id: volume for volume in keep_out.volumes}
    window_id = target.geometry.window_id

    assert keep_out.target_pane_id == f"{window_id}.pane"
    assert by_id[f"{window_id}.pane"].volume_class is MastGuardrailVolumeClass.TARGET
    assert by_id[f"{window_id}.pane"].tips_exempt is True
    for region in target.geometry.frame_regions:
        volume = by_id[region.region_id]
        assert volume.volume_class is MastGuardrailVolumeClass.TARGET
        assert volume.tips_exempt is True


def test_a_window_return_and_a_general_wall_are_never_tips_exempt() -> None:
    scene, target, keep_out = _keep_out()
    by_id = {volume.scene_object_id: volume for volume in keep_out.volumes}
    window_id = target.geometry.window_id

    lintel = by_id[f"{window_id}.lintel"]
    reveal = by_id[f"{window_id}.reveal.west"]
    sill = by_id[f"{window_id}.sill"]
    wall = by_id["house.elevation.front.wall-band.1.pier.3"]

    assert lintel.volume_class is MastGuardrailVolumeClass.LINTEL
    assert reveal.volume_class is MastGuardrailVolumeClass.WINDOW_RETURN
    assert sill.volume_class is MastGuardrailVolumeClass.SILL
    assert wall.volume_class is MastGuardrailVolumeClass.GENERAL_WALL
    assert not any(volume.tips_exempt for volume in (lintel, reveal, sill, wall))
    assert lintel.clearance_m == P0_MAST_GUARDRAIL_PARAMETERS.window_return_clearance_m
    assert wall.clearance_m == P0_MAST_GUARDRAIL_PARAMETERS.general_wall_clearance_m


def test_the_set_holds_only_collidable_objects_with_a_usable_box() -> None:
    scene, target, keep_out = _keep_out()
    by_id = {volume.scene_object_id: volume for volume in keep_out.volumes}

    # A terrain region is the height field, not a solid the mast can hit; a
    # kinematic-visual object has no collision geometry.
    assert "garden.lawn.front" not in by_id
    assert not any(
        volume.scene_object_id.startswith("house.interior.curtain")
        for volume in keep_out.volumes
    )
    for volume in keep_out.volumes:
        assert np.all(volume.half_extents_m > 0.0)
        assert float(volume.orientation_wxyz @ volume.orientation_wxyz) == (
            pytest.approx(1.0, abs=1.0e-9)
        )
    assert keep_out.source is MastGuardrailKeepOutSource.SCENE
    assert keep_out.observed_at_s == 0.0
    assert keep_out.highest_window_top_m is not None
    assert keep_out.highest_window_top_m >= (
        target.frame.origin[2] + target.frame.height_m - 1.0e-9
    )
