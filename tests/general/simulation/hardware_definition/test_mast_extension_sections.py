"""PHY-010: one semantic extension becomes four sequential section moves."""

import pytest

from robot_cleaner.simulation.hardware_definition.kinematics import (
    mast_extension_section_targets,
    sequence_mast_extension_sections,
)

SECTIONS = 4
STROKE_M = 1.25


def targets(total_m: float) -> tuple[float, ...]:
    return mast_extension_section_targets(
        total_m, section_count=SECTIONS, section_stroke_m=STROKE_M
    )


def test_the_tip_section_spends_the_first_stroke_alone() -> None:
    """The topmost, lightest section moves before the one below it."""
    assert targets(0.0) == (0.0, 0.0, 0.0, 0.0)
    assert targets(1.25) == (0.0, 0.0, 0.0, 1.25)
    assert targets(2.5) == (0.0, 0.0, 1.25, 1.25)


def test_a_partly_spent_section_moves_with_the_one_below_it() -> None:
    """Only the section at the handover is between its stops."""
    assert targets(2.8) == pytest.approx((0.0, 0.30, 1.25, 1.25))
    assert targets(4.9) == pytest.approx((1.15, 1.25, 1.25, 1.25))


def test_full_extension_spends_every_section() -> None:
    assert targets(5.0) == (1.25, 1.25, 1.25, 1.25)


@pytest.mark.parametrize("total_m", (0.0, 0.4, 1.25, 2.8, 4.99, 5.0))
def test_the_sections_always_add_up_to_the_semantic_extension(total_m: float) -> None:
    """The measured extension is the sum, so the split can never gain or lose."""
    assert sum(targets(total_m)) == pytest.approx(total_m)


@pytest.mark.parametrize("total_m", (-0.01, 5.01))
def test_an_extension_outside_the_telescope_is_refused(total_m: float) -> None:
    with pytest.raises(ValueError):
        targets(total_m)


def test_a_blocked_tip_holds_every_lower_section() -> None:
    """A tip stopped short must not spend the strokes below it."""
    commanded = targets(4.0)
    measured = (0.0, 0.0, 0.0, 1.08)
    held = (0.0, 0.0, 0.0, 0.0)

    sequenced = sequence_mast_extension_sections(commanded, measured, held)

    assert sequenced == (0.0, 0.0, 0.0, STROKE_M)


def test_each_section_waits_for_the_one_above_it() -> None:
    """One short section holds every section below it, not just its neighbour."""
    commanded = targets(4.0)
    measured = (0.0, 0.0, 1.24, STROKE_M)
    held = (0.0, 0.5, STROKE_M, STROKE_M)

    sequenced = sequence_mast_extension_sections(commanded, measured, held)

    assert sequenced == (0.0, 0.5, STROKE_M, STROKE_M)


def test_an_arrived_sequence_follows_the_commanded_split() -> None:
    commanded = targets(4.0)

    sequenced = sequence_mast_extension_sections(
        commanded, commanded, (0.0, 0.0, 0.0, 0.0)
    )

    assert sequenced == commanded


def test_a_retraction_is_never_held() -> None:
    """A setpoint below the measured travel counts as arrived, so it comes back."""
    commanded = targets(0.5)
    measured = (STROKE_M, STROKE_M, STROKE_M, STROKE_M)

    sequenced = sequence_mast_extension_sections(commanded, measured, measured)

    assert sequenced == commanded


def test_the_gate_needs_one_measured_tuple_per_section() -> None:
    with pytest.raises(ValueError):
        sequence_mast_extension_sections((0.0, 0.0), (0.0,), (0.0, 0.0))
