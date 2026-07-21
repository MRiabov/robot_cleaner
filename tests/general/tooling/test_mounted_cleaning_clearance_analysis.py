"""Cheap full-trajectory regression for the exact M8 cleaning review."""

import pytest

from robot_cleaner.contracts.control.observations import (
    MeasuredMastGeometry,
    MeasuredToolPose,
)
from robot_cleaner.orchestration.qualification.residential_cleaning import (
    M5_EXACT_SCENE_CLEARANCE_PARAMETERS,
    _mounted_obstacles,
    build_m5_residential_review_scene,
)
from robot_cleaner.policy.cleaning.mounted_clearance import (
    PredictiveMountedClearanceGate,
)
from scripts.robot.analyze_mounted_cleaning_clearance import run_preflight


def test_exact_m8_window_trajectory_has_no_analytic_clearance_blocker() -> None:
    report = run_preflight(701, "dublin-zero-setback-bay")

    assert report["brush_width_m"] == 0.35
    assert report["narrowest_panel_width_m"] == pytest.approx(0.38176)
    assert report["planned_coverage_ratio"] == pytest.approx(0.80)
    assert report["interpolated_step_count"] > report["logical_target_count"]
    assert report["first_failure"] is None
    assert report["status"] == "PASS"


def test_top_contact_carrier_clears_frame_for_recorded_flex_correction() -> None:
    """Replay the second remote failure without compiling Genesis."""
    review = build_m5_residential_review_scene(701, "dublin-zero-setback-bay")
    pivot = review.window_provider.mapping.mast_pivot_m
    measured = (0.6507819294929504, 0.5561447143554688, 3.174492597579956)
    correction = (0.739939285387553, 0.6734917132995815, 3.154083046000884)
    desired = (0.6953606074402517, 0.6148182138275251, 3.1642878217904196)
    centerline = tuple(
        tuple(
            origin + (destination - origin) * index / 5
            for origin, destination in zip(pivot, measured, strict=True)
        )
        for index in range(6)
    )
    pose = MeasuredToolPose(
        reference_frame="simulation.world",
        observed_at_s=0.0,
        position_m=measured,
        quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        linear_velocity_m_s=(0.0, 0.0, 0.0),
        angular_velocity_rad_s=(0.0, 0.0, 0.0),
        position_error_bound_m=0.001,
        orientation_error_bound_rad=0.001,
        state_valid=True,
    )
    mast = MeasuredMastGeometry(
        reference_frame="simulation.world",
        observed_at_s=0.0,
        centerline_positions_m=centerline,
        position_error_bound_m=0.001,
        state_valid=True,
    )
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: pose,
        mast_geometry_provider=lambda: mast,
        mast_pivot_m=pivot,
        obstacles=_mounted_obstacles(review),
        parameters=M5_EXACT_SCENE_CLEARANCE_PARAMETERS,
    )

    assessment = gate.authorize_correction(correction, desired, at_s=0.0)

    assert assessment.safe
    assert assessment.tracking_error_m == pytest.approx(0.0743906950951617)
