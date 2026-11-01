"""Observable requirements for M5's exact simulator-geometry seam."""

import pytest

from robot_cleaner.policy.features.cleaning.models import (
    MastTargetPose,
    PaneGeometry,
    PanePoint,
    PaneTarget,
)
from robot_cleaner.policy.features.cleaning.oracle_reference_policy import (
    OracleTruthPaneTargetSource,
)


def target() -> PaneTarget:
    return PaneTarget(
        geometry=PaneGeometry(
            pane_id="pane.front.upstairs.left",
            frame_id="pane.front.upstairs.left.frame",
            width_m=1.2,
            height_m=1.0,
        ),
        cleaning_start_pose=MastTargetPose(
            yaw_rad=0.0, elevation_rad=0.8, extension_m=2.0
        ),
        retracted_pose=MastTargetPose(yaw_rad=0.0, elevation_rad=0.2, extension_m=0.0),
    )


def test_oracle_returns_exact_target_and_deterministic_bounded_path_poses() -> None:
    """The policy consumes pane-local geometry rather than simulator identifiers."""
    prediction_origin = OracleTruthPaneTargetSource(target())

    assert prediction_origin.target_for("pane.front.upstairs.left") == target()
    assert prediction_origin.mast_target_for(target(), PanePoint(x_m=0.6, y_m=0.5)) == (
        target().cleaning_start_pose
    )


def test_oracle_rejects_unknown_panes_and_out_of_bounds_path_points() -> None:
    """The ground-truth provider never invents geometry for an unknown target."""
    prediction_origin = OracleTruthPaneTargetSource(target())

    with pytest.raises(KeyError, match="unknown oracle truth pane"):
        prediction_origin.target_for("pane.unknown")
    with pytest.raises(ValueError, match="outside target geometry"):
        prediction_origin.mast_target_for(target(), PanePoint(x_m=1.3, y_m=0.5))
