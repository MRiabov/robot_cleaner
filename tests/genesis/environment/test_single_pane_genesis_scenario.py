"""Headless Genesis acceptance for the M4-gated M5 single-pane scenario."""

import pytest

from robot_cleaner.contracts.control.events import EventName
from robot_cleaner.orchestration.scenarios.single_pane import (
    run_single_pane_genesis_scenario,
)
from robot_cleaner.simulation.robot.brush import BrushCapabilityMode, BrushParameters

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.genesis_qualification(
        reason="M5 compliant contact requires the five-substep PBD scene"
    ),
    pytest.mark.xdist_group(name="genesis"),
]


def test_genesis_single_pane_completes_with_measured_soft_brush_contact() -> None:
    """M5 uses bounded mast servos and the accepted compliant brush capability."""
    run = run_single_pane_genesis_scenario(seed=17)

    assert run.manifest.scenario_id == "single-pane-genesis-v1"
    assert run.manifest.safety_parameter_revision == "p0-feasibility-v1"
    assert run.result.coverage_ratio == 1.0
    assert run.result.completed_passes == 5
    assert run.result.edge_or_rinse_completed is True
    assert run.events[0].event_name is EventName.RUN_STARTED
    assert run.events[-1].event_name is EventName.CLEANING_RESULT
    assert run.motion_evidence is not None
    assert run.motion_evidence.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
    assert run.motion_evidence.brush_revision == BrushParameters().revision
    assert (
        run.motion_evidence.articulation_controller_revision == "m3-r3-articulation-v2"
    )
    assert (
        BrushParameters().minimum_compression_m
        <= run.motion_evidence.maximum_compression_m
        <= BrushParameters().maximum_compression_m
    )
    assert (
        run.motion_evidence.recovery_error_m
        <= BrushParameters().maximum_recovery_error_m
    )
    assert run.motion_evidence.final_extension_m == pytest.approx(0.0, abs=0.01)
    assert run.motion_evidence.final_elevation_rad == pytest.approx(
        BrushParameters().rest_elevation_rad, abs=0.01
    )
