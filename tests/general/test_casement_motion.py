"""O4 casement leaves and visual envelopes derive from neutral transforms."""

import pytest

from robot_cleaner.domain.procedural_environment import BoxGeometry
from robot_cleaner.policy.complex_glazing import derive_casement_motion_geometry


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
    assert geometry.open_leaf.center_x_m == pytest.approx(3.6 + 0.4 * 2**-0.5)
    assert geometry.open_leaf.center_y_m == pytest.approx(7.0 - 0.4 * 2**-0.5)
    assert geometry.open_leaf.yaw_deg == -45.0
    for bounds in (geometry.closed_leaf.world_bounds, geometry.open_leaf.world_bounds):
        assert geometry.motion_envelope.world_bounds.minimum.x_m <= bounds.minimum.x_m
        assert geometry.motion_envelope.world_bounds.maximum.x_m >= bounds.maximum.x_m
        assert geometry.motion_envelope.world_bounds.minimum.y_m <= bounds.minimum.y_m
        assert geometry.motion_envelope.world_bounds.maximum.y_m >= bounds.maximum.y_m


def test_o4_casement_rejects_an_unsupported_hinge_or_non_upright_leaf() -> None:
    with pytest.raises(ValueError, match="O4_CASEMENT_HINGE_OUTSIDE_LEAF"):
        derive_casement_motion_geometry(
            _closed_leaf(), hinge_local_x_m=0.41, opening_yaw_deg=20.0
        )
    with pytest.raises(ValueError, match="O4_CASEMENT_REQUIRES_UPRIGHT_LEAF"):
        derive_casement_motion_geometry(
            _closed_leaf().model_copy(update={"pitch_deg": 1.0}),
            hinge_local_x_m=-0.4,
            opening_yaw_deg=20.0,
        )
