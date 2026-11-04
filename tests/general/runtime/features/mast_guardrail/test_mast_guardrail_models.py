"""The keep-out volume set and the mechanism values hold their invariants."""

from __future__ import annotations

import numpy as np
import pytest
from pydantic import ValidationError

from robot_cleaner.runtime.features.mast_guardrail.models import (
    MastGuardrailKeepOutSource,
    MastGuardrailKeepOutVolume,
    MastGuardrailKeepOutVolumeSet,
    MastGuardrailParameters,
    MastGuardrailVolumeClass,
)


def _volume(**overrides: object) -> MastGuardrailKeepOutVolume:
    values: dict[str, object] = {
        "scene_object_id": "house.window.front.centre-east.lintel",
        "volume_class": MastGuardrailVolumeClass.LINTEL,
        "center_m": np.array([7.0, 8.1, 4.3]),
        "orientation_wxyz": np.array([1.0, 0.0, 0.0, 0.0]),
        "half_extents_m": np.array([0.6, 0.05, 0.02]),
        "clearance_m": 0.010,
        "tips_exempt": False,
    }
    values.update(overrides)
    return MastGuardrailKeepOutVolume(**values)  # type: ignore[arg-type]


def _parameters(**overrides: object) -> MastGuardrailParameters:
    values: dict[str, object] = {
        "soft_press_n": 10.0,
        "hard_press_n": 20.0,
        "soft_compression_m": 0.006,
        "hard_compression_m": 0.012,
        "general_wall_clearance_m": 0.10,
        "window_return_clearance_m": 0.010,
        "boom_clearance_m": 0.06,
        "press_hysteresis_n": 2.0,
        "compression_hysteresis_m": 0.001,
        "maximum_channel_age_s": 0.05,
        "height_ceiling_margin_m": 0.30,
    }
    values.update(overrides)
    return MastGuardrailParameters(**values)  # type: ignore[arg-type]


def test_a_volume_without_extent_is_refused() -> None:
    with pytest.raises(ValidationError, match="NO_EXTENT"):
        _volume(half_extents_m=np.array([0.6, 0.0, 0.02]))


def test_an_unnormalised_orientation_is_refused() -> None:
    with pytest.raises(ValidationError, match="NOT_UNIT"):
        _volume(orientation_wxyz=np.array([1.0, 1.0, 0.0, 0.0]))


def test_a_frame_region_without_a_pane_is_refused() -> None:
    with pytest.raises(ValidationError, match="FRAME_WITHOUT_PANE"):
        MastGuardrailKeepOutVolumeSet(
            volumes=(_volume(),),
            target_pane_id=None,
            target_frame_ids=("house.window.front.centre-east.frame.top",),
            source=MastGuardrailKeepOutSource.SCENE,
            observed_at_s=0.0,
            highest_window_top_m=4.53,
        )


def test_a_hard_press_below_the_soft_press_is_refused() -> None:
    with pytest.raises(ValidationError, match="HARD_PRESS_NOT_ABOVE_SOFT"):
        _parameters(soft_press_n=20.0, hard_press_n=10.0)


def test_the_confirmed_values_build() -> None:
    parameters = _parameters()
    assert parameters.hard_press_n > parameters.soft_press_n
    assert parameters.height_ceiling_margin_m == pytest.approx(0.30)


def test_a_volume_stores_arrays_not_tuples() -> None:
    volume = _volume(center_m=np.array([7.0, 8.1, 4.3]))
    assert isinstance(volume.center_m, np.ndarray)
    assert volume.center_m.shape == (3,)
    assert volume.orientation_wxyz.shape == (4,)


def test_the_set_converts_to_arrays_once() -> None:
    volume_set = MastGuardrailKeepOutVolumeSet(
        volumes=(_volume(), _volume(scene_object_id="house.wall.front")),
        source=MastGuardrailKeepOutSource.SCENE,
        observed_at_s=0.0,
        highest_window_top_m=4.53,
    )
    arrays = volume_set.as_arrays()
    assert arrays.count == 2
    assert arrays.centers_m.shape == (2, 3)
    assert arrays.orientations_wxyz.shape == (2, 4)
    assert arrays.half_extents_m.shape == (2, 3)
    assert arrays.clearances_m.shape == (2,)


def test_an_empty_set_converts_to_empty_arrays() -> None:
    arrays = MastGuardrailKeepOutVolumeSet(
        source=MastGuardrailKeepOutSource.SCENE,
        observed_at_s=0.0,
    ).as_arrays()
    assert arrays.count == 0
    assert arrays.centers_m.shape == (0, 3)
    assert arrays.tips_exempt.shape == (0,)
