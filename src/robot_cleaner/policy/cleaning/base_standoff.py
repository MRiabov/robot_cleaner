"""Choose where the chassis parks to clean one window, and whether to move.

The standoff was a hand-set CLI flag with no policy behind it. It has to be
chosen rather than guessed, because how low the boom can cross a window's sill
depends on where it starts: measured against the real clearance gate, the
upper-left window's reachable ceiling runs 0.7434 at +0.20 m through 0.8230 at
nominal to 0.9115 at -0.30 m. Parking in the wrong place is the difference
between clearing an 0.80 bar and missing it.

Repositioning is a real capability -- the machine drives -- but it is not free.
Each move costs a retract/stow/drive/deploy/settle cycle and restarts the base
drift accounting that guards a historical 27.394 mm failure, so the budget is two
setups per window and three at the outside (see the robot-policy architecture).
This module therefore prefers one setup and only reports a second as worthwhile
when a single position cannot carry the window.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

# Standoffs are signed shifts toward the facade, so more negative is closer.
# Measured per-window ceilings against the real gate, seed 701:
#
# | standoff | upper-left | upper-right |
# |---|---|---|
# | +0.20 | 0.7434 | 0.8230 |
# | +0.10 | 0.7876 | 0.8673 |
# |  0.00 | 0.8230 | 0.8938 |
# | -0.10 | 0.8496 | 0.9027 |
# | -0.20 | 0.8850 | 0.9027 |
# | -0.30 | 0.9115 | 0.9115 |
# | -0.40 | 0.9115 | 0.9115 |
#
# Monotonic in one direction and saturating at -0.30: past that the tool envelope
# starts entering the facade instead of buying reach, so there is nothing to gain
# and a real risk to take.
CANDIDATE_STANDOFFS_M: tuple[float, ...] = (0.0, -0.10, -0.20, -0.30)
_SATURATION_STANDOFF_M = -0.30
# Margin over the coverage bar worth crossing the yard for. Below this a second
# setup buys a rounding difference, not cleaner glass.
_WORTHWHILE_COVERAGE_GAIN = 0.02


class StandoffAssessment(BaseModel):
    """One candidate parking position and what it is measured to reach."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    standoff_m: float
    authorized_column_count: Annotated[int, Field(ge=0)]
    column_count: Annotated[int, Field(gt=0)]
    worst_column_floor_m: float | None = Field(default=None, ge=0.0)
    coverage_ceiling: float = Field(ge=0.0, le=1.0)

    @property
    def fully_authorized(self) -> bool:
        return self.authorized_column_count == self.column_count


class StandoffPlan(BaseModel):
    """Where to park, and whether a second setup earns its cost."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    chosen_standoff_m: float
    coverage_ceiling: float = Field(ge=0.0, le=1.0)
    assessments: tuple[StandoffAssessment, ...]
    # Populated only when one setup cannot carry the window. Empty is the good
    # case and the one this policy tries to reach.
    additional_standoffs_m: tuple[float, ...] = ()
    rationale: str = ""

    @property
    def setup_count(self) -> int:
        return 1 + len(self.additional_standoffs_m)


def choose_standoff(
    assessments: tuple[StandoffAssessment, ...],
    *,
    minimum_coverage_ratio: float,
) -> StandoffPlan:
    """Pick the shallowest standoff that clears the bar, then stop looking.

    Shallowest rather than best: the deepest standoff reaches furthest, but
    driving closer to a facade spends clearance margin on a window that a
    shallower position already covers. Only when nothing clears the bar does this
    fall back to the best available and report that a second setup is needed.
    """
    if not assessments:
        raise ValueError("standoff selection needs at least one assessment")
    ordered = sorted(assessments, key=lambda item: abs(item.standoff_m))
    clearing = tuple(
        item for item in ordered if item.coverage_ceiling >= minimum_coverage_ratio
    )
    if clearing:
        chosen = clearing[0]
        return StandoffPlan(
            chosen_standoff_m=chosen.standoff_m,
            coverage_ceiling=chosen.coverage_ceiling,
            assessments=assessments,
            rationale=(
                f"one setup at {chosen.standoff_m:+.2f} m reaches "
                f"{chosen.coverage_ceiling:.4f} against a "
                f"{minimum_coverage_ratio:.2f} bar"
            ),
        )
    best = max(assessments, key=lambda item: item.coverage_ceiling)
    runners = tuple(
        item
        for item in sorted(
            assessments, key=lambda item: item.coverage_ceiling, reverse=True
        )[1:]
        if item.coverage_ceiling >= best.coverage_ceiling - _WORTHWHILE_COVERAGE_GAIN
    )
    # A second setup only helps if it fails on *different* columns. When every
    # position fails the same way -- which is what a sill-clearance limit does,
    # because standoff moves all columns' floors together -- the union of N
    # positions equals the best single one and moving is wasted motion.
    same_failure = all(
        item.authorized_column_count == best.authorized_column_count for item in runners
    )
    additional = () if same_failure else tuple(item.standoff_m for item in runners[:1])
    return StandoffPlan(
        chosen_standoff_m=best.standoff_m,
        coverage_ceiling=best.coverage_ceiling,
        assessments=assessments,
        additional_standoffs_m=additional,
        rationale=(
            f"no single setup clears {minimum_coverage_ratio:.2f}; best is "
            f"{best.standoff_m:+.2f} m at {best.coverage_ceiling:.4f}"
            + (
                " and every candidate fails the same columns, so repositioning "
                "cannot help"
                if same_failure
                else f" with a second setup at {additional[0]:+.2f} m"
            )
        ),
    )


def saturated(standoff_m: float) -> bool:
    """Whether parking closer than this stops buying reach.

    Measured: the ceiling is identical at -0.30 and -0.40 m, and past -0.40 the
    blocking component changes from the sill to the tool envelope entering the
    facade. Driving closer after saturation spends safety margin for nothing.
    """
    return standoff_m <= _SATURATION_STANDOFF_M
