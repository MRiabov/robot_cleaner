"""Observable requirements for M5's exact simulator-geometry seam."""

import pytest

from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStrokeSurface,
    MastTargetPose,
    PaneGeometry,
    PanePoint,
    PaneTarget,
    SurfaceContactDepths,
    WindowGeometry,
    WindowPanelGeometry,
    WindowTarget,
)
from robot_cleaner.policy.reference.oracle import (
    CartesianPaneMapping,
    DeterministicCartesianPaneProvider,
    DeterministicCartesianWindowProvider,
    DeterministicOraclePaneProvider,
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
    """The policy consumes pane-local geometry rather than Genesis identifiers."""
    provider = DeterministicOraclePaneProvider(target())

    assert provider.target_for("pane.front.upstairs.left") == target()
    assert provider.mast_target_for(target(), PanePoint(x_m=0.6, y_m=0.5)) == (
        target().cleaning_start_pose
    )


def test_oracle_rejects_unknown_panes_and_out_of_bounds_path_points() -> None:
    """The ground-truth provider never invents geometry for an unknown target."""
    provider = DeterministicOraclePaneProvider(target())

    with pytest.raises(KeyError, match="unknown oracle pane"):
        provider.target_for("pane.unknown")
    with pytest.raises(ValueError, match="outside target geometry"):
        provider.mast_target_for(target(), PanePoint(x_m=1.3, y_m=0.5))


def test_cartesian_provider_maps_pane_corners_into_distinct_measured_axes() -> None:
    mapping = CartesianPaneMapping(
        pane_front_x_m=0.05,
        pane_center_y_m=0.0,
        pane_center_z_m=2.75,
        mast_pivot_m=(-0.27, 0.0, 0.47),
        minimum_axis_length_m=1.56,
        minimum_head_axis_length_m=1.50,
        brush_normal_offset_m=0.165,
        contact_depth_m=0.01,
    )
    pane_target = target()
    provider = DeterministicCartesianPaneProvider(pane_target, mapping)

    lower_left = provider.mast_target_for(pane_target, PanePoint(x_m=0.0, y_m=0.0))
    upper_right = provider.mast_target_for(
        pane_target,
        PanePoint(
            x_m=pane_target.geometry.width_m,
            y_m=pane_target.geometry.height_m,
        ),
    )

    assert lower_left.yaw_rad > 0.0
    assert upper_right.yaw_rad < 0.0
    assert upper_right.extension_m > lower_left.extension_m
    assert upper_right.elevation_rad < lower_left.elevation_rad
    head = mapping.cleaning_head_target_for_pose(lower_left)
    rigid_axis_length_m = 1.50 + lower_left.extension_m
    measured_axis_length_m = (
        sum(
            (actual - pivot) ** 2
            for actual, pivot in zip(head, mapping.mast_pivot_m, strict=True)
        )
        ** 0.5
    )
    assert measured_axis_length_m == pytest.approx(rigid_axis_length_m)

    measured_head = (head[0] - 0.04, head[1] + 0.02, head[2] - 0.03)
    corrected = mapping.compensated_pose_for_head_error(lower_left, head, measured_head)
    corrected_head = mapping.cleaning_head_target_for_pose(corrected)
    assert corrected_head == pytest.approx(
        (head[0] + 0.04, head[1] - 0.02, head[2] + 0.03)
    )
    contact_corrected = mapping.compensated_pose_for_contact_error(
        lower_left, head, measured_head
    )
    contact_corrected_head = mapping.cleaning_head_target_for_pose(contact_corrected)
    assert contact_corrected_head == pytest.approx(
        (head[0], head[1] - 0.02, head[2] + 0.03)
    )
    assert mapping.cleaning_head_target_for_pose(
        mapping.mast_pose_for_head_target(head)
    ) == pytest.approx(head)

    backed_off = mapping.mast_target_for(
        pane_target.geometry,
        PanePoint(x_m=0.6, y_m=0.5),
        contact_depth_m=-0.05,
    )
    contacted = mapping.mast_target_for(
        pane_target.geometry,
        PanePoint(x_m=0.6, y_m=0.5),
    )
    assert (
        mapping.cleaning_head_target_for_pose(backed_off)[0]
        < (mapping.cleaning_head_target_for_pose(contacted)[0])
    )


def test_cartesian_provider_rejects_points_outside_physical_workspace() -> None:
    mapping = CartesianPaneMapping(
        pane_front_x_m=0.05,
        pane_center_y_m=0.0,
        pane_center_z_m=0.5,
        mast_pivot_m=(-0.27, 0.0, 0.47),
        minimum_axis_length_m=1.56,
        minimum_head_axis_length_m=1.50,
        brush_normal_offset_m=0.165,
        contact_depth_m=0.01,
    )

    with pytest.raises(ValueError, match="outside the mast workspace"):
        mapping.mast_target_for(target().geometry, PanePoint(x_m=0.6, y_m=0.5))


def test_frame_strokes_command_their_own_contact_depth() -> None:
    """A top-frame stroke rides the rail, not the glass plane.

    The rail's cleanable face sits nearer the robot than the glass, so the bare
    glass depth leaves the brush grazing it. The provider must select the depth
    from the stroke's surface instead of applying one depth everywhere.
    """
    depths = SurfaceContactDepths(glass_m=0.0232, frame_m=0.0464)
    mapping = CartesianPaneMapping(
        pane_front_x_m=0.82,
        pane_center_y_m=0.25,
        pane_center_z_m=2.50,
        mast_pivot_m=(-0.27, 0.0, 0.47),
        minimum_axis_length_m=1.56,
        minimum_head_axis_length_m=1.50,
        brush_normal_offset_m=0.165,
        contact_depth_m=depths.glass_m,
    )
    window = WindowTarget(
        geometry=WindowGeometry(
            window_id="house.window.front.left",
            frame_id="house.window.front.left.frame",
            width_m=1.268,
            height_m=1.43,
            panels=(
                WindowPanelGeometry(
                    panel_id="house.window.front.left.pane",
                    lower_x_m=0.0,
                    upper_x_m=1.268,
                    upper_y_m=1.43,
                ),
            ),
        ),
        cleaning_start_pose=MastTargetPose(
            yaw_rad=0.0, elevation_rad=0.8, extension_m=2.0
        ),
        retracted_pose=MastTargetPose(yaw_rad=0.0, elevation_rad=0.2, extension_m=0.0),
    )
    provider = DeterministicCartesianWindowProvider(
        window, mapping, surface_depths=depths
    )
    point = PanePoint(x_m=0.634, y_m=1.40)

    glass_head = provider.contact_head_target_for(
        window, point, CleaningStrokeSurface.GLASS
    )
    frame_head = provider.contact_head_target_for(
        window, point, CleaningStrokeSurface.FRAME_TOP
    )

    # The frame pose must advance further along the approach axis than glass.
    assert frame_head[0] > glass_head[0]
    assert frame_head[0] - glass_head[0] == pytest.approx(
        depths.frame_m - depths.glass_m, abs=1.0e-3
    )
    # Defaulting the surface must keep the historical glass behaviour.
    assert provider.contact_head_target_for(window, point) == pytest.approx(glass_head)


def test_contact_reset_keeps_the_brush_loaded_against_the_glass() -> None:
    """A contact reset unloads compression without breaking contact.

    The default reset distance is far larger than the shallow contact depth the
    M5 review scene commands. Retreating by the full distance leaves the pane,
    so measured compression collapses to zero and the bounded release loop can
    never regain the regulation band.
    """
    contact_depth_m = 0.0232
    mapping = CartesianPaneMapping(
        pane_front_x_m=0.82,
        pane_center_y_m=0.25,
        pane_center_z_m=2.50,
        mast_pivot_m=(-0.27, 0.0, 0.47),
        minimum_axis_length_m=1.56,
        minimum_head_axis_length_m=1.50,
        brush_normal_offset_m=0.165,
        contact_depth_m=contact_depth_m,
    )
    window = WindowTarget(
        geometry=WindowGeometry(
            window_id="house.window.front.left",
            frame_id="house.window.front.left.frame",
            width_m=1.268,
            height_m=1.43,
            panels=(
                WindowPanelGeometry(
                    panel_id="house.window.front.left.pane",
                    lower_x_m=0.0,
                    upper_x_m=1.268,
                    upper_y_m=1.43,
                ),
            ),
        ),
        cleaning_start_pose=MastTargetPose(
            yaw_rad=0.0, elevation_rad=0.8, extension_m=2.0
        ),
        retracted_pose=MastTargetPose(yaw_rad=0.0, elevation_rad=0.2, extension_m=0.0),
    )
    provider = DeterministicCartesianWindowProvider(window, mapping)
    point = PanePoint(x_m=0.634, y_m=1.12)

    contact_head = provider.contact_head_target_for(window, point)
    reset_head = provider.contact_reset_head_target_for(window, point)
    backoff_head = provider.backoff_head_target_for(window, point)

    reset_retreat_m = abs(reset_head[0] - contact_head[0])
    assert reset_retreat_m < contact_depth_m, (
        "contact reset must retreat less than the contact depth, "
        "otherwise the brush leaves the glass and compression reads zero"
    )
    # The reset is a partial release, strictly shallower than a full backoff.
    assert reset_retreat_m < abs(backoff_head[0] - contact_head[0])
    assert reset_retreat_m > 0.0
