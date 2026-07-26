"""Water reaction thrust reaches the Genesis rigid solver, not just the contract."""

from collections.abc import Iterator

import pytest

from robot_cleaner.contracts.control.commands import WaterSetCommand
from robot_cleaner.simulation.genesis import GenesisEnvironment
from robot_cleaner.simulation.genesis.robot.actuation.mechanisms import (
    CLEANING_HEAD_LINK_NAME,
)

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.genesis_case("robot"),
    pytest.mark.genesis_robot_mode("rigid"),
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.fixture
def environment(
    genesis_environment: GenesisEnvironment,
) -> Iterator[GenesisEnvironment]:
    genesis_environment.reset(41)
    yield genesis_environment


def _water(
    sequence_id: int, issued_at_s: float, **overrides: object
) -> WaterSetCommand:
    fields: dict[str, object] = {
        "sequence_id": sequence_id,
        "issued_at_s": issued_at_s,
        "enabled": True,
    }
    fields.update(overrides)
    return WaterSetCommand(**fields)  # type: ignore[arg-type]


def test_enabling_water_installs_a_nonzero_thrust(
    environment: GenesisEnvironment,
) -> None:
    """The adapter converts the command's flow terms into an applied reaction."""
    command = _water(1, environment.clock.now_s, flow_rate_l_min=6.0)

    environment.execute_water(command)

    assert environment._mechanisms.water_thrust_n == pytest.approx(
        command.reaction_thrust_n
    )
    assert command.reaction_thrust_n > 0.0


def test_disabling_water_clears_the_applied_thrust(
    environment: GenesisEnvironment,
) -> None:
    """Thrust never outlives the flow that produced it."""
    environment.execute_water(_water(1, environment.clock.now_s, flow_rate_l_min=6.0))

    environment.execute_water(
        _water(2, environment.clock.now_s, enabled=False, flow_rate_l_min=6.0)
    )

    assert environment._mechanisms.water_thrust_n == 0.0


def test_halt_motion_clears_the_applied_thrust(
    environment: GenesisEnvironment,
) -> None:
    """A halt stops the nozzle reaction along with commanded motion."""
    environment.execute_water(_water(1, environment.clock.now_s, flow_rate_l_min=6.0))

    environment.halt_motion()

    assert environment._mechanisms.water_thrust_n == 0.0


def test_thrust_is_reapplied_to_the_head_link_every_step(
    environment: GenesisEnvironment,
) -> None:
    """Genesis clears external forces per step, so the reaction must be re-sent.

    This is the claim the contract alone cannot support: a formula is not
    evidence that the solver receives the force. Head displacement cannot serve
    as that evidence here — a sub-newton reaction against the stiff mast moves
    the head by less than float32 position quantization — so this asserts on the
    solver call itself: correct magnitude, correct link, along local `-X`.
    """
    solver = environment._robot.solver
    head_index = {link.name: link for link in environment._robot.links}[
        CLEANING_HEAD_LINK_NAME
    ].idx
    command = _water(
        1, environment.clock.now_s, flow_rate_l_min=6.0, nozzle_area_mm2=12.566
    )
    calls: list[tuple[object, list[int], dict[str, object]]] = []
    original = solver.apply_links_external_force

    def _spy(force: object, links_idx: list[int], **kwargs: object) -> object:
        calls.append((force, list(links_idx), kwargs))
        return original(force, links_idx, **kwargs)

    environment.execute_water(command)
    solver.apply_links_external_force = _spy
    try:
        environment.step(5)
    finally:
        solver.apply_links_external_force = original

    assert len(calls) == 5
    force, links_idx, kwargs = calls[0]
    assert links_idx == [head_index]
    assert kwargs["local"] is True
    assert force == [[pytest.approx(-command.reaction_thrust_n), -0.0, -0.0]]
    assert command.reaction_thrust_n == pytest.approx(0.80, abs=0.005)


def test_no_force_is_applied_while_water_is_off(
    environment: GenesisEnvironment,
) -> None:
    """An idle nozzle must not load the drift budget at all."""
    solver = environment._robot.solver
    calls: list[object] = []
    original = solver.apply_links_external_force

    def _spy(force: object, links_idx: list[int], **kwargs: object) -> object:
        calls.append(force)
        return original(force, links_idx, **kwargs)

    solver.apply_links_external_force = _spy
    try:
        environment.step(5)
    finally:
        solver.apply_links_external_force = original

    assert calls == []
