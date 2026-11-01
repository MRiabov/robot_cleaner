"""Executable fixed-seed check for the single-pane case."""

from robot_cleaner.policy.features.cleaning.single_pane import (
    SinglePaneScenarioRun,
    run_single_pane_scenario,
)
from robot_cleaner.runtime.models import EventName
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeSimulatorBackend
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock


def run(seed: int) -> SinglePaneScenarioRun:
    """Build the case's backend and clock the way its entry point does."""
    clock = FakeSimulationClock()
    return run_single_pane_scenario(
        seed,
        simulator_backend=FakeSimulatorBackend(
            clock=clock, seed=seed, actuator_command_duration_s=0.01
        ),
        clock=clock,
    )


def test_single_pane_scenario_is_replayable_and_records_completion_evidence() -> None:
    """A fixed input produces the same ordered event stream and coverage result."""
    first = run(17)
    second = run(17)

    assert first.result == second.result
    assert first.result.pane_coverage_ratio == 1.0
    assert first.result.edge_or_rinse_completed is True
    assert first.events == second.events
    assert first.events[-1].event_name is EventName.CLEANING_RESULT
