"""Standoff selection: park once where possible, and know when moving is futile."""

import pytest

from robot_cleaner.policy.cleaning.base_standoff import (
    StandoffAssessment,
    choose_standoff,
    saturated,
)


def assessment(
    standoff_m: float,
    coverage_ceiling: float,
    *,
    authorized: int = 10,
    columns: int = 12,
) -> StandoffAssessment:
    return StandoffAssessment(
        standoff_m=standoff_m,
        authorized_column_count=authorized,
        column_count=columns,
        coverage_ceiling=coverage_ceiling,
    )


def measured_upper_left() -> tuple[StandoffAssessment, ...]:
    """Gate-measured ceilings for `house.window.front.upper.left`, seed 701."""
    return (
        assessment(0.0, 0.8230, authorized=9),
        assessment(-0.10, 0.8496),
        assessment(-0.20, 0.8850),
        assessment(-0.30, 0.9115),
    )


def test_prefers_the_shallowest_standoff_that_clears_the_bar() -> None:
    plan = choose_standoff(measured_upper_left(), minimum_coverage_ratio=0.80)

    # Not -0.30, which reaches furthest: driving closer to a facade spends
    # clearance margin on a window the nominal position already covers.
    assert plan.chosen_standoff_m == pytest.approx(0.0)
    assert plan.coverage_ceiling == pytest.approx(0.8230)
    assert plan.setup_count == 1
    assert plan.additional_standoffs_m == ()


def test_moves_closer_when_nominal_cannot_clear_the_bar() -> None:
    plan = choose_standoff(measured_upper_left(), minimum_coverage_ratio=0.88)

    assert plan.chosen_standoff_m == pytest.approx(-0.20)
    assert plan.setup_count == 1


def test_reports_that_repositioning_cannot_help_a_uniform_failure() -> None:
    """Standoff shifts every column's floor together, so a sill limit is uniform.

    This is the pre-sill-fix upper window: no standoff authorized any column. A
    union of N positions equals the best single one, so proposing a second setup
    would be wasted motion rather than coverage.
    """
    uniform = tuple(
        assessment(standoff, 0.0, authorized=0) for standoff in (0.0, -0.10, -0.20)
    )

    plan = choose_standoff(uniform, minimum_coverage_ratio=0.80)

    assert plan.setup_count == 1
    assert plan.additional_standoffs_m == ()
    assert "cannot help" in plan.rationale


def test_offers_a_second_setup_only_when_failures_differ() -> None:
    differing = (
        assessment(0.0, 0.70, authorized=7),
        assessment(-0.20, 0.71, authorized=9),
    )

    plan = choose_standoff(differing, minimum_coverage_ratio=0.80)

    assert plan.setup_count == 2
    assert plan.additional_standoffs_m == (pytest.approx(0.0),)


def test_saturation_stops_the_search_before_the_tool_enters_the_facade() -> None:
    # Measured: the ceiling is identical at -0.30 and -0.40, and past -0.40 the
    # blocker changes from the sill to the tool envelope entering the facade.
    assert saturated(-0.30)
    assert saturated(-0.40)
    assert not saturated(-0.20)


def test_selection_requires_at_least_one_candidate() -> None:
    with pytest.raises(ValueError, match="at least one assessment"):
        choose_standoff((), minimum_coverage_ratio=0.80)
