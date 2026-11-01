"""PHY-010: one semantic extension becomes four sequential section moves."""

import pytest

from robot_cleaner.simulation.hardware_definition.kinematics import (
    mast_extension_section_targets,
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
