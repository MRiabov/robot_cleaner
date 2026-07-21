"""Measured wheel-driven M7 acceptance in Genesis."""

import pytest

from robot_cleaner.orchestration.scenarios.site_navigation import (
    run_site_navigation_genesis_scenario,
)
from robot_cleaner.simulation.environment.contracts import SensorId

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.genesis_qualification(
        reason="the measured multi-pose navigation episode exceeds 30 seconds"
    ),
    pytest.mark.xdist_group(name="genesis"),
]


def test_two_window_job_uses_measured_genesis_chassis_motion() -> None:
    run = run_site_navigation_genesis_scenario(seed=23)

    assert run.manifest.physics_seed == 41
    assert run.visited_windows == ("window.west", "window.east", "job-completion")
    assert run.summary.completed_panes == 2
    assert run.final_position.x_m == pytest.approx(1.0, abs=0.08)
    assert run.final_position.y_m == pytest.approx(1.0, abs=0.08)
    assert run.motion_evidence is not None
    assert run.motion_evidence.drive_controller_revision == "m3-r2-wheel-v2"
    assert set(run.motion_evidence.contacted_wheels) == {
        SensorId.WHEEL_FRONT_LEFT_CONTACT,
        SensorId.WHEEL_REAR_LEFT_CONTACT,
        SensorId.WHEEL_FRONT_RIGHT_CONTACT,
        SensorId.WHEEL_REAR_RIGHT_CONTACT,
    }
    assert run.motion_evidence.chassis_contact_observed is False
    assert run.motion_evidence.maximum_arrival_error_m <= 0.08
