"""Visual soiling response to confirmed simulator-neutral brush motion."""

from collections.abc import Callable
from dataclasses import dataclass, field
from math import isfinite

from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStroke,
    CleaningStrokeSurface,
    CleaningTreatmentMode,
    PanePoint,
)


@dataclass(frozen=True)
class SoilingVisualCell:
    """One removable dirt patch in the window's lower-left local frame."""

    asset_name: str
    panel_id: str
    lower_x_m: float
    upper_x_m: float
    lower_y_m: float
    upper_y_m: float
    required_passes: int = 1
    required_treatment: CleaningTreatmentMode = CleaningTreatmentMode.NORMAL

    def __post_init__(self) -> None:
        values = (
            self.lower_x_m,
            self.upper_x_m,
            self.lower_y_m,
            self.upper_y_m,
        )
        if (
            not self.asset_name
            or not self.panel_id
            or any(not isfinite(value) for value in values)
            or self.upper_x_m <= self.lower_x_m
            or self.upper_y_m <= self.lower_y_m
            or self.required_passes < 1
        ):
            raise ValueError("SOILING_VISUAL_CELL_INVALID")


@dataclass
class ConfirmedSoilingRemovalTracker:
    """Hide only dirt cells intersected by a confirmed swept brush footprint."""

    cells: tuple[SoilingVisualCell, ...]
    brush_width_m: float
    brush_height_m: float
    set_asset_visible: Callable[[str, bool], None]
    _removed_asset_names: list[str] = field(default_factory=list)
    _remaining_asset_names: set[str] = field(init=False)
    _remaining_passes: dict[str, int] = field(init=False)
    _credited_strokes: set[tuple[str, int]] = field(default_factory=set)

    def __post_init__(self) -> None:
        if self.brush_width_m <= 0.0 or self.brush_height_m <= 0.0:
            raise ValueError("SOILING_VISUAL_BRUSH_SIZE_INVALID")
        names = [cell.asset_name for cell in self.cells]
        if len(names) != len(set(names)):
            raise ValueError("SOILING_VISUAL_CELL_DUPLICATE")
        self._remaining_asset_names = set(names)
        self._remaining_passes = {
            cell.asset_name: cell.required_passes for cell in self.cells
        }

    @property
    def removed_asset_names(self) -> tuple[str, ...]:
        return tuple(self._removed_asset_names)

    @property
    def remaining_asset_names(self) -> tuple[str, ...]:
        return tuple(
            cell.asset_name
            for cell in self.cells
            if cell.asset_name in self._remaining_asset_names
        )

    def record_confirmed_waypoint(
        self, stroke: CleaningStroke, start: PanePoint, end: PanePoint
    ) -> None:
        """Apply one water-on measured segment; commands alone remove nothing."""
        if stroke.surface is not CleaningStrokeSurface.GLASS:
            return
        for cell in self.cells:
            credit_index = (
                stroke.stroke_index
                if cell.required_treatment is CleaningTreatmentMode.NORMAL
                else stroke.treatment_pass_index
            )
            if (
                cell.panel_id != stroke.contact_region_id
                or cell.asset_name not in self._remaining_asset_names
                or stroke.treatment_mode is not cell.required_treatment
                or (
                    cell.required_treatment is CleaningTreatmentMode.NORMAL
                    and not stroke.coverage_credit
                )
                or credit_index is None
                or (cell.asset_name, credit_index) in self._credited_strokes
                or not _segment_intersects_expanded_cell(
                    start,
                    end,
                    cell,
                    horizontal_margin_m=self.brush_width_m / 2.0,
                    vertical_margin_m=self.brush_height_m / 2.0,
                )
            ):
                continue
            self._credited_strokes.add((cell.asset_name, credit_index))
            remaining = self._remaining_passes[cell.asset_name] - 1
            self._remaining_passes[cell.asset_name] = remaining
            if remaining == 0:
                self.set_asset_visible(cell.asset_name, False)
                self._remaining_asset_names.remove(cell.asset_name)
                self._removed_asset_names.append(cell.asset_name)


def _segment_intersects_expanded_cell(
    start: PanePoint,
    end: PanePoint,
    cell: SoilingVisualCell,
    *,
    horizontal_margin_m: float,
    vertical_margin_m: float,
) -> bool:
    """Clip the brush-centre segment against a cell expanded by its footprint."""
    entry, exit_ = 0.0, 1.0
    for origin, destination, lower, upper in (
        (
            start.x_m,
            end.x_m,
            cell.lower_x_m - horizontal_margin_m,
            cell.upper_x_m + horizontal_margin_m,
        ),
        (
            start.y_m,
            end.y_m,
            cell.lower_y_m - vertical_margin_m,
            cell.upper_y_m + vertical_margin_m,
        ),
    ):
        delta = destination - origin
        if abs(delta) <= 1.0e-12:
            if origin < lower or origin > upper:
                return False
            continue
        first = (lower - origin) / delta
        second = (upper - origin) / delta
        if first > second:
            first, second = second, first
        entry = max(entry, first)
        exit_ = min(exit_, second)
        if entry > exit_:
            return False
    return True
