"""The whole-window executor never aims a waypoint behind the window."""

from __future__ import annotations

import numpy as np

from robot_cleaner.orchestration.windows.window_cleaning import lateral_correction
from robot_cleaner.policy.features.cleaning.window_models import (
    CleaningStrokeSurface,
    SurfaceContactDepths,
)


def test_a_normal_miss_is_never_folded_into_the_waypoint_command() -> None:
    """A boom that has not arrived is a lag, not a target 0.4 m behind glass."""
    error = np.array([0.020, -0.420, 0.110])
    correction = lateral_correction(error, (0.0, -1.0, 0.0), maximum_m=0.5)
    assert correction[1] == 0.0
    assert np.allclose(correction, [0.020, 0.0, 0.110])


def test_a_pure_normal_miss_produces_no_correction_at_all() -> None:
    correction = lateral_correction(
        np.array([0.0, 0.360, 0.0]), (0.0, -1.0, 0.0), maximum_m=0.5
    )
    assert np.allclose(correction, np.zeros(3))


def test_the_in_plane_correction_is_bounded_so_one_waypoint_cannot_sweep_the_boom() -> (
    None
):
    correction = lateral_correction(
        np.array([0.600, 0.0, -0.800]), (0.0, -1.0, 0.0), maximum_m=0.5
    )
    assert float(np.linalg.norm(correction)) == 0.5


def test_a_frame_stroke_targets_the_frame_face_not_the_glass_plane() -> None:
    """The top frame stands 95 mm proud of the glass on the generated window."""
    depths = SurfaceContactDepths(
        glass_compression_m=0.010,
        frame_compression_m=0.010,
        proud_of_glass_m={CleaningStrokeSurface.FRAME_TOP: 0.0955},
    )
    assert depths.for_surface(CleaningStrokeSurface.GLASS) == 0.010
    assert depths.for_surface(CleaningStrokeSurface.FRAME_TOP) == 0.010 - 0.0955
