"""Fail-closed Cartesian clearance for facade, uncertainty, and vegetation."""

import pytest

from robot_cleaner.contracts.control.observations import (
    MeasuredMastGeometry,
    MeasuredToolPose,
)
from robot_cleaner.policy.cleaning.mounted_clearance import (
    MountedBlockingComponent,
    MountedClearanceParameters,
    MountedClearanceReason,
    MountedObstacle,
    PredictiveMountedClearanceGate,
    _oriented_box_intersects_axis_aligned_box,
    _mast_radii_for_paths,
    _segment_intersects_inflated_bounds,
)
from robot_cleaner.scene.model.geometry import Bounds3D, Vec3


def _pose(
    position: tuple[float, float, float] = (0.0, 0.0, 2.0),
    *,
    observed_at_s: float = 1.0,
    error_m: float = 0.01,
) -> MeasuredToolPose:
    return MeasuredToolPose(
        reference_frame="simulation.world",
        observed_at_s=observed_at_s,
        position_m=position,
        quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        linear_velocity_m_s=(0.0, 0.0, 0.0),
        angular_velocity_rad_s=(0.0, 0.0, 0.0),
        position_error_bound_m=error_m,
        orientation_error_bound_rad=0.01,
        state_valid=True,
    )


def _obstacle(
    geometry_id: str,
    minimum: tuple[float, float, float],
    maximum: tuple[float, float, float],
    *,
    compliant_tool_contact_permitted: bool = False,
    permitted_contact_region_ids: tuple[str, ...] = (),
) -> MountedObstacle:
    return MountedObstacle(
        geometry_id=geometry_id,
        bounds=Bounds3D(
            minimum=Vec3(x_m=minimum[0], y_m=minimum[1], z_m=minimum[2]),
            maximum=Vec3(x_m=maximum[0], y_m=maximum[1], z_m=maximum[2]),
        ),
        compliant_tool_contact_permitted=compliant_tool_contact_permitted,
        permitted_contact_region_ids=permitted_contact_region_ids,
    )


def _mast(
    head: tuple[float, float, float] = (0.0, 0.0, 2.0),
    *,
    observed_at_s: float = 1.0,
    valid: bool = True,
    centerline: tuple[tuple[float, float, float], ...] | None = None,
) -> MeasuredMastGeometry:
    return MeasuredMastGeometry(
        reference_frame="simulation.world",
        observed_at_s=observed_at_s,
        centerline_positions_m=centerline or ((-1.0, 0.0, 0.5), head),
        position_error_bound_m=0.01,
        state_valid=valid,
    )


def _parameters(**updates: float) -> MountedClearanceParameters:
    values: dict[str, object] = {
        "mast_radius_m": 0.03,
        "tool_back_extent_m": 0.05,
        "tool_front_extent_m": 0.05,
        "tool_lateral_half_extent_m": 0.05,
        "tool_axial_half_extent_m": 0.05,
        "rigid_tool_back_extent_m": 0.04,
        "rigid_tool_front_extent_m": 0.04,
        "rigid_tool_lateral_half_extent_m": 0.04,
        "rigid_tool_axial_half_extent_m": 0.04,
        "rigid_tool_axial_center_offset_m": 0.0,
        "hose_allowance_m": 0.02,
        "safety_margin_m": 0.01,
        "base_pose_error_bound_m": 0.0,
        "target_error_bound_m": 0.0,
        "geometry_error_bound_m": 0.0,
        "future_flex_error_bound_m": 0.0,
        "maximum_head_step_m": 2.0,
    }
    values.update(updates)
    return MountedClearanceParameters(**values)  # type: ignore[arg-type]


def test_clear_approach_and_measured_arrival_are_authorized() -> None:
    current = [_pose()]
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: current[0],
        mast_geometry_provider=lambda: _mast(current[0].position_m or (0.0, 0.0, 0.0)),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(_obstacle("wall.far", (2.0, 2.0, 0.0), (2.2, 2.2, 3.0)),),
        parameters=_parameters(),
    )

    assert gate.authorize((0.5, 0.0, 2.0), at_s=1.0).safe
    current[0] = _pose((0.5, 0.0, 2.0))
    assert gate.confirm_arrival((0.5, 0.0, 2.0), at_s=1.0).safe


def test_oriented_tool_envelope_does_not_use_a_spherical_lintel_clearance() -> None:
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: _mast(),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(_obstacle("window.lintel", (-0.1, -0.1, 2.15), (0.2, 0.1, 2.25)),),
        parameters=_parameters(),
    )

    result = gate.authorize((0.1, 0.0, 2.0), at_s=1.0)

    assert result.safe


def test_mast_clearance_uses_a_flat_head_end_instead_of_a_capsule_endcap() -> None:
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: _mast(),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(
            _obstacle("window.wall.above.head", (-0.1, -0.1, 2.10), (0.1, 0.1, 2.2)),
        ),
        parameters=_parameters(mast_radius_m=0.05, hose_allowance_m=0.05),
    )

    result = gate.authorize((0.0, 0.0, 2.0), at_s=1.0)

    assert result.safe


def test_mast_capsule_uses_euclidean_clearance_at_box_corners() -> None:
    bounds = Bounds3D(
        minimum=Vec3(x_m=0.0, y_m=0.0, z_m=0.0),
        maximum=Vec3(x_m=1.0, y_m=1.0, z_m=1.0),
    )
    diagonal = ((-1.0, -1.0, 0.5), (-0.1, -0.1, 0.5))

    assert not _segment_intersects_inflated_bounds(*diagonal, bounds, inflation_m=0.14)
    assert _segment_intersects_inflated_bounds(*diagonal, bounds, inflation_m=0.142)


def test_oriented_tool_box_does_not_reintroduce_aabb_corner_collisions() -> None:
    diagonal = 2.0**-0.5
    axes = (
        (diagonal, diagonal, 0.0),
        (-diagonal, diagonal, 0.0),
        (0.0, 0.0, 1.0),
    )

    assert not _oriented_box_intersects_axis_aligned_box(
        (0.0, 0.0, 0.0),
        axes,
        (1.0, 0.10, 0.10),
        (0.75, -0.75, 0.0),
        (0.05, 0.05, 0.05),
    )
    assert _oriented_box_intersects_axis_aligned_box(
        (0.0, 0.0, 0.0),
        axes,
        (1.0, 0.10, 0.10),
        (0.60, 0.60, 0.0),
        (0.05, 0.05, 0.05),
    )


def test_selected_frame_permits_brush_edge_contact_but_not_rigid_contact() -> None:
    frame = _obstacle(
        "target.window.frame",
        (0.05, 0.04, 1.9),
        (0.15, 0.08, 2.1),
        compliant_tool_contact_permitted=True,
    )
    parameters = _parameters(
        mast_radius_m=0.0,
        hose_allowance_m=0.0,
        safety_margin_m=0.0,
        rigid_tool_back_extent_m=0.01,
        rigid_tool_front_extent_m=0.01,
        rigid_tool_lateral_half_extent_m=0.01,
        rigid_tool_axial_half_extent_m=0.01,
    )
    permitted = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: _mast(),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(frame,),
        parameters=parameters,
    )
    prohibited = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: _mast(),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(
            frame.model_copy(update={"compliant_tool_contact_permitted": False}),
        ),
        parameters=parameters,
    )

    assert permitted.authorize((0.1, 0.0, 2.0), at_s=1.0).safe
    refusal = prohibited.authorize((0.1, 0.0, 2.0), at_s=1.0)
    assert refusal.blocking_components == (
        MountedBlockingComponent.COMPLIANT_TOOL_SWEEP,
    )


def test_selected_contact_region_permits_rigid_tool_contact_only_for_that_region() -> (
    None
):
    frame = _obstacle(
        "target.window.frame.top",
        (0.05, 0.055, 1.95),
        (0.15, 0.065, 2.05),
        permitted_contact_region_ids=("target.window.frame",),
    )
    parameters = _parameters(
        mast_radius_m=0.0,
        hose_allowance_m=0.0,
        safety_margin_m=0.0,
        rigid_tool_back_extent_m=0.05,
        rigid_tool_front_extent_m=0.05,
        rigid_tool_lateral_half_extent_m=0.05,
        rigid_tool_axial_half_extent_m=0.05,
        tool_back_extent_m=0.05,
        tool_front_extent_m=0.05,
        tool_lateral_half_extent_m=0.05,
        tool_axial_half_extent_m=0.05,
    )
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: _mast(),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(frame,),
        parameters=parameters,
    )

    assert gate.authorize(
        (0.1, 0.0, 2.0), at_s=1.0, contact_region_id="target.window.frame"
    ).safe
    wrong_region = gate.authorize(
        (0.1, 0.0, 2.0), at_s=1.0, contact_region_id="target.window.pane"
    )
    missing_region = gate.authorize((0.1, 0.0, 2.0), at_s=1.0)

    assert wrong_region.blocking_components == (
        MountedBlockingComponent.RIGID_TOOL_SWEEP,
        MountedBlockingComponent.COMPLIANT_TOOL_SWEEP,
    )
    assert missing_region.blocking_components == (
        MountedBlockingComponent.RIGID_TOOL_SWEEP,
        MountedBlockingComponent.COMPLIANT_TOOL_SWEEP,
    )


def test_wall_beside_estimated_window_blocks_uncertainty_inflated_sweep() -> None:
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(error_m=0.02),
        mast_geometry_provider=lambda: _mast(),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(
            _obstacle("facade.beside.window", (0.40, 0.12, 1.5), (0.7, 1.0, 2.5)),
        ),
        parameters=_parameters(target_error_bound_m=0.10),
    )

    result = gate.authorize((0.5, 0.0, 2.0), at_s=1.0)

    assert not result.safe
    assert result.reason is MountedClearanceReason.OBSTACLE_CLEARANCE
    assert result.blocking_geometry_id == "facade.beside.window"
    assert result.blocking_components == (
        MountedBlockingComponent.RIGID_TOOL_SWEEP,
        MountedBlockingComponent.COMPLIANT_TOOL_SWEEP,
        MountedBlockingComponent.PREDICTED_MAST,
    )
    assert result.uncertainty_inflation_m == 0.13


def test_metre_scale_window_registration_uncertainty_refuses_facade_motion() -> None:
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(error_m=0.0),
        mast_geometry_provider=lambda: _mast(),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(
            _obstacle("facade.next.to.window", (0.8, 0.8, 1.0), (1.2, 1.2, 3.0)),
        ),
        parameters=_parameters(target_error_bound_m=1.0),
    )

    result = gate.authorize((0.1, 0.0, 2.0), at_s=1.0)

    assert result.reason is MountedClearanceReason.OBSTACLE_CLEARANCE
    assert result.blocking_geometry_id == "facade.next.to.window"


def test_tree_blocks_mast_corridor_even_when_tool_path_is_clear() -> None:
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose((0.0, 0.0, 2.0)),
        mast_geometry_provider=lambda: _mast(),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(
            _obstacle("tree.front.canopy", (-0.6, -0.1, 0.8), (-0.3, 0.1, 1.4)),
        ),
        parameters=_parameters(),
    )

    result = gate.authorize((0.5, 0.0, 2.0), at_s=1.0)

    assert not result.safe
    assert result.blocking_geometry_id == "tree.front.canopy"
    assert result.blocking_components == (
        MountedBlockingComponent.MEASURED_MAST,
        MountedBlockingComponent.PREDICTED_MAST,
    )


def test_measured_wind_bent_centerline_blocks_tree_off_nominal_axis() -> None:
    bent = _mast(
        centerline=(
            (-1.0, 0.0, 0.5),
            (-0.6, 0.35, 1.0),
            (0.0, 0.0, 2.0),
        )
    )
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: bent,
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(_obstacle("tree.branch", (-0.7, 0.28, 0.8), (-0.5, 0.42, 1.2)),),
        parameters=_parameters(),
    )

    result = gate.authorize((0.1, 0.0, 2.0), at_s=1.0)

    assert result.reason is MountedClearanceReason.OBSTACLE_CLEARANCE
    assert result.blocking_geometry_id == "tree.branch"
    assert result.blocking_components == (MountedBlockingComponent.MEASURED_MAST,)


def test_invalid_elastic_geometry_and_unbounded_motion_step_fail_closed() -> None:
    invalid = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: _mast(valid=False),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(),
        parameters=_parameters(),
    )
    assert invalid.authorize((0.1, 0.0, 2.0), at_s=1.0).reason is (
        MountedClearanceReason.MAST_GEOMETRY_INVALID
    )

    bounded = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: _mast(),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(),
        parameters=_parameters(maximum_head_step_m=0.2),
    )
    assert bounded.authorize((1.0, 0.0, 2.0), at_s=1.0).reason is (
        MountedClearanceReason.MOTION_STEP_TOO_LARGE
    )


def test_stale_pose_and_metre_scale_tracking_error_fail_closed() -> None:
    stale = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(observed_at_s=0.0),
        mast_geometry_provider=lambda: _mast(observed_at_s=0.0),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(),
        parameters=_parameters(),
    )
    assert stale.authorize((0.5, 0.0, 2.0), at_s=1.0).reason is (
        MountedClearanceReason.TOOL_POSE_STALE
    )

    current = [_pose()]
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: current[0],
        mast_geometry_provider=lambda: _mast(current[0].position_m or (0.0, 0.0, 0.0)),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(),
        parameters=_parameters(),
    )
    assert gate.confirm_arrival((0.0, 0.0, 2.0), at_s=1.0).safe
    current[0] = _pose((1.0, 0.0, 2.0))
    assert gate.authorize((1.1, 0.0, 2.0), at_s=1.0).reason is (
        MountedClearanceReason.TRACKING_ERROR
    )


def test_bounded_feedback_correction_is_authorized_but_large_error_is_not() -> None:
    current = [_pose((0.10, 0.0, 2.0), error_m=0.0)]
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: current[0],
        mast_geometry_provider=lambda: _mast(current[0].position_m or (0.0, 0.0, 0.0)),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(),
        parameters=_parameters(maximum_correction_error_m=0.20),
    )

    correction = gate.authorize_correction(
        (0.15, 0.0, 2.0),
        (0.0, 0.0, 2.0),
        at_s=1.0,
    )
    assert correction.safe
    assert correction.tracking_error_m == 0.10

    current[0] = _pose((1.0, 0.0, 2.0), error_m=0.0)
    refused = gate.authorize_correction(
        (1.05, 0.0, 2.0),
        (0.0, 0.0, 2.0),
        at_s=1.0,
    )
    assert refused.reason is MountedClearanceReason.TRACKING_ERROR
    assert refused.tracking_error_m == 1.0


def test_shifted_measured_pivot_reports_consistency_component_and_error() -> None:
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: _mast(
            centerline=((-0.8, 0.0, 0.5), (0.0, 0.0, 2.0))
        ),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(),
        parameters=_parameters(),
    )

    result = gate.authorize((0.1, 0.0, 2.0), at_s=1.0)

    assert result.reason is MountedClearanceReason.MAST_GEOMETRY_INCONSISTENT
    assert result.geometry_consistency_component == "pivot_registration"
    assert result.geometry_consistency_error_m == pytest.approx(0.2)


def test_measured_pivot_reference_allows_settlement_but_bounds_later_drift() -> None:
    geometry = [_mast(centerline=((-0.99, 0.0, 0.5), (0.0, 0.0, 2.0)))]
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: geometry[0],
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(),
        parameters=_parameters(maximum_base_drift_m=0.02),
    )

    assert gate.authorize((0.1, 0.0, 2.0), at_s=1.0).safe
    geometry[0] = _mast(centerline=((-0.965, 0.0, 0.5), (0.0, 0.0, 2.0)))
    assert gate.authorize((0.1, 0.0, 2.0), at_s=1.0).safe
    geometry[0] = _mast(centerline=((-0.94, 0.0, 0.5), (0.0, 0.0, 2.0)))

    refused = gate.authorize_measured_contact(at_s=1.0)
    assert refused.reason is MountedClearanceReason.MAST_GEOMETRY_INCONSISTENT
    assert refused.geometry_consistency_component == "pivot_drift"
    assert refused.geometry_consistency_error_m == pytest.approx(0.05)


def test_vertical_support_settlement_is_not_counted_as_planar_base_drift() -> None:
    geometry = [_mast()]
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: geometry[0],
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(),
        parameters=_parameters(maximum_base_drift_m=0.02),
    )

    assert gate.authorize((0.1, 0.0, 2.0), at_s=1.0).safe
    geometry[0] = _mast(centerline=((-1.0, 0.0, 0.46), (0.0, 0.0, 2.0)))

    assert gate.authorize((0.1, 0.0, 2.0), at_s=1.0).safe


def test_measured_chassis_pose_owns_planar_drift_when_available() -> None:
    base_position = [(0.0, 0.0, 0.15)]
    gate = PredictiveMountedClearanceGate(
        pose_provider=lambda: _pose(),
        mast_geometry_provider=lambda: _mast(),
        mast_pivot_m=(-1.0, 0.0, 0.5),
        obstacles=(),
        base_pose_provider=lambda: (
            base_position[0],
            (1.0, 0.0, 0.0, 0.0),
        ),
        parameters=_parameters(maximum_base_drift_m=0.02),
    )

    assert gate.authorize((0.1, 0.0, 2.0), at_s=1.0).safe
    base_position[0] = (0.03, 0.0, 0.15)
    refused = gate.authorize_measured_contact(at_s=1.0)

    assert refused.reason is MountedClearanceReason.MAST_GEOMETRY_INCONSISTENT
    assert refused.geometry_consistency_component == "base_planar_drift"
    assert refused.geometry_consistency_error_m == pytest.approx(0.03)


def test_mast_taper_survives_any_centerline_resolution() -> None:
    """A tapered mast must stay tapered however finely it is sampled.

    The profile was applied only when the segment count happened to equal the
    number of declared stages; every other resolution silently fell back to the
    root radius along the whole boom. That inflates the thin outer sections by
    12 mm each, and the outer sections are exactly the ones that thread past a
    sill to reach a window above it -- reaching a second-floor pane the boom
    clears the sill by 37.9 mm against a root-radius inflation of 39.5 mm, so the
    gate refused by 1.6 mm on a mast section that is not actually that thick.
    """
    parameters = MountedClearanceParameters(
        mast_radius_m=0.025,
        mast_segment_radii_m=(0.025, 0.022, 0.019, 0.016, 0.013),
    )

    exact = _mast_radii_for_paths(parameters, 5)
    assert exact == parameters.mast_segment_radii_m

    for path_count in (1, 2, 3, 4, 6, 7, 12, 25):
        radii = _mast_radii_for_paths(parameters, path_count)
        assert len(radii) == path_count
        # Still the real profile: root-to-tip, never widening, and never the
        # blanket root radius on every segment of a multi-segment boom.
        assert radii[0] == pytest.approx(0.025)
        assert all(
            later <= earlier + 1e-12
            for earlier, later in zip(radii, radii[1:], strict=False)
        )
        if path_count >= len(parameters.mast_segment_radii_m):
            assert radii[-1] == pytest.approx(0.013)
        if path_count > 1:
            assert radii != (parameters.mast_radius_m,) * path_count
