"""Fast contract tests for Genesis-owned robot actuation diagnostics."""

from robot_cleaner.simulation.genesis.robot.actuation.mechanisms import (
    MobilityHoldViolation,
)


def test_mobility_hold_violation_preserves_measured_joint_detail() -> None:
    error = MobilityHoldViolation(
        "mast_elevation", measured=0.201, target=0.26, tolerance=0.05
    )

    assert error.joint_name == "mast_elevation"
    assert "measured=0.201000000" in str(error)
    assert "error=-0.059000000" in str(error)
