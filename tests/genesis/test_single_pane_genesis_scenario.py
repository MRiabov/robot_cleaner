"""Headless Genesis acceptance for the M4-gated M5 single-pane scenario."""

import pytest

from robot_cleaner.domain.events import EventName
from robot_cleaner.simulation.scenarios.single_pane import (
    run_single_pane_genesis_scenario,
)

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.genesis_robot_mode("rigid"),
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.mark.genesis_case("robot")
def test_genesis_single_pane_completes_with_m4_authorization_and_coverage() -> None:
    """The static pane asset, runtime authority, M4 gate, and path policy integrate."""
    run = run_single_pane_genesis_scenario(seed=17)

    assert run.manifest.scenario_id == "single-pane-genesis-v1"
    assert run.manifest.safety_parameter_revision == "p0-feasibility-v1"
    assert run.result.coverage_ratio == 1.0
    assert run.result.completed_passes == 5
    assert run.result.edge_or_rinse_completed is True
    assert run.events[0].event_name is EventName.RUN_STARTED
    assert run.events[-1].event_name is EventName.CLEANING_RESULT
