"""O4 casement leaves and visual envelopes derive from neutral transforms."""

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.scene.features.glazing.motion_geometry import (
    derive_casement_motion_geometry,
    derive_top_hung_motion_geometry,
    derive_vertical_sash_motion_geometry,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry


def _closed_leaf() -> BoxGeometry:
    return BoxGeometry(
        center_x_m=4.0,
        center_y_m=7.0,
        center_z_m=2.0,
        size_x_m=0.8,
        size_y_m=0.04,
        size_z_m=1.2,
    )


def test_o4_open_casement_and_envelope_share_the_same_hinge_transform() -> None:
    geometry = derive_casement_motion_geometry(
        _closed_leaf(), hinge_local_x_m=-0.4, opening_yaw_deg=-45.0
    )

    # The west hinge remains at x=3.6, y=7.0 while the pane centre moves out.
    assert geometry.open_opening_panel.center_x_m == pytest.approx(3.6 + 0.4 * 2**-0.5)
    assert geometry.open_opening_panel.center_y_m == pytest.approx(7.0 - 0.4 * 2**-0.5)
    assert geometry.open_opening_panel.yaw_deg == -45.0
    assert len(geometry.restrictor_stays) == 2
    assert all(stay.size_x_m > 0.1 for stay in geometry.restrictor_stays)
    for bounds in (
        geometry.closed_opening_panel.world_frame_bounds,
        geometry.open_opening_panel.world_frame_bounds,
    ):
        assert (
            geometry.motion_envelope.world_frame_bounds.minimum.x_m
            <= bounds.minimum.x_m
        )
        assert (
            geometry.motion_envelope.world_frame_bounds.maximum.x_m
            >= bounds.maximum.x_m
        )
        assert (
            geometry.motion_envelope.world_frame_bounds.minimum.y_m
            <= bounds.minimum.y_m
        )
        assert (
            geometry.motion_envelope.world_frame_bounds.maximum.y_m
            >= bounds.maximum.y_m
        )


def test_o4_casement_rejects_an_unsupported_hinge_or_non_upright_leaf() -> None:
    with pytest.raises(ValueError, match="O4_CASEMENT_HINGE_OUTSIDE_OPENING_PANEL"):
        derive_casement_motion_geometry(
            _closed_leaf(), hinge_local_x_m=0.41, opening_yaw_deg=20.0
        )
    with pytest.raises(ValueError, match="O4_CASEMENT_REQUIRES_UPRIGHT_OPENING_PANEL"):
        derive_casement_motion_geometry(
            _closed_leaf().model_copy(update={"pitch_deg": 1.0}),
            hinge_local_x_m=-0.4,
            opening_yaw_deg=20.0,
        )
    with pytest.raises(ValueError, match="O4_CASEMENT_OPENING_LIMIT_EXCEEDED"):
        derive_casement_motion_geometry(
            _closed_leaf(), hinge_local_x_m=-0.4, opening_yaw_deg=90.01
        )


def test_o4_top_hung_section_keeps_top_hinge_and_opens_with_two_stays() -> None:
    geometry = derive_top_hung_motion_geometry(
        _closed_leaf(), opening_angle_deg=35.0, maximum_opening_angle_deg=45.0
    )

    closed_hinge = geometry.closed_opening_panel.shared_geometry.transform.apply(
        Vec3(x_m=0.0, y_m=0.0, z_m=0.6)
    )
    open_hinge = geometry.open_opening_panel.shared_geometry.transform.apply(
        Vec3(x_m=0.0, y_m=0.0, z_m=0.6)
    )
    assert open_hinge == closed_hinge
    assert (
        geometry.open_opening_panel.center_y_m
        < geometry.closed_opening_panel.center_y_m
    )
    assert geometry.open_opening_panel.roll_deg == -35.0
    assert len(geometry.restrictor_stays) == 2
    with pytest.raises(ValueError, match="O4_TOP_HUNG_OPENING_LIMIT_EXCEEDED"):
        derive_top_hung_motion_geometry(
            _closed_leaf(),
            opening_angle_deg=45.01,
            maximum_opening_angle_deg=45.0,
        )


def test_o4_vertical_sash_substitutes_an_upward_leaf_in_a_separate_track() -> None:
    geometry = derive_vertical_sash_motion_geometry(
        _closed_leaf(), travel_m=0.35, maximum_travel_m=0.5
    )

    assert geometry.open_opening_panel.center_z_m == pytest.approx(2.35)
    assert geometry.open_opening_panel.center_y_m == pytest.approx(6.955)
    assert (
        geometry.open_opening_panel.roll_deg
        == geometry.open_opening_panel.yaw_deg
        == 0.0
    )
    assert len(geometry.balance_channels) == 2
    assert all(
        channel.size_z_m > _closed_leaf().size_z_m
        for channel in geometry.balance_channels
    )
    with pytest.raises(ValueError, match="O4_VERTICAL_SASH_TRAVEL_LIMIT_EXCEEDED"):
        derive_vertical_sash_motion_geometry(
            _closed_leaf(), travel_m=0.51, maximum_travel_m=0.5
        )
