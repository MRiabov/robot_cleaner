"""Visual dirt removal follows confirmed brush motion, not command intent."""

from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStroke,
    CleaningStrokePhase,
    CleaningStrokeSurface,
    CleaningTreatmentMode,
    PanePoint,
)
from robot_cleaner.simulation.evaluation.soiling_progress import (
    ConfirmedSoilingRemovalTracker,
    SoilingVisualCell,
)


def _stroke(
    index: int,
    *,
    panel_id: str = "window.pane",
    surface: CleaningStrokeSurface = CleaningStrokeSurface.GLASS,
    treatment: CleaningTreatmentMode = CleaningTreatmentMode.NORMAL,
    treatment_pass_index: int | None = None,
) -> CleaningStroke:
    return CleaningStroke(
        stroke_index=index,
        phase=CleaningStrokePhase.UPPER_BOX,
        contact_region_id=panel_id,
        start=PanePoint(x_m=0.1, y_m=0.1),
        end=PanePoint(x_m=0.9, y_m=0.9),
        nominal_scale_m=0.25,
        surface=surface,
        coverage_credit=surface is CleaningStrokeSurface.GLASS,
        treatment_mode=treatment,
        treatment_pass_index=treatment_pass_index,
    )


def _cell(
    *,
    required_passes: int = 1,
    treatment: CleaningTreatmentMode = CleaningTreatmentMode.NORMAL,
) -> SoilingVisualCell:
    return SoilingVisualCell(
        asset_name="dirt.cell",
        panel_id="window.pane",
        lower_x_m=0.40,
        upper_x_m=0.50,
        lower_y_m=0.40,
        upper_y_m=0.50,
        required_passes=required_passes,
        required_treatment=treatment,
    )


def test_confirmed_swept_footprint_removes_only_intersected_cell() -> None:
    changes: list[tuple[str, bool]] = []
    tracker = ConfirmedSoilingRemovalTracker(
        cells=(_cell(),),
        brush_width_m=0.35,
        brush_height_m=0.12,
        set_asset_visible=lambda name, visible: changes.append((name, visible)),
    )

    tracker.record_confirmed_waypoint(
        _stroke(1), PanePoint(x_m=0.0, y_m=0.45), PanePoint(x_m=1.0, y_m=0.45)
    )

    assert changes == [("dirt.cell", False)]
    assert tracker.removed_asset_names == ("dirt.cell",)
    assert tracker.remaining_asset_names == ()


def test_dirty_cell_requires_distinct_planned_passes() -> None:
    changes: list[tuple[str, bool]] = []
    tracker = ConfirmedSoilingRemovalTracker(
        cells=(_cell(required_passes=2),),
        brush_width_m=0.35,
        brush_height_m=0.12,
        set_asset_visible=lambda name, visible: changes.append((name, visible)),
    )
    start = PanePoint(x_m=0.0, y_m=0.45)
    end = PanePoint(x_m=1.0, y_m=0.45)

    tracker.record_confirmed_waypoint(_stroke(1), start, end)
    tracker.record_confirmed_waypoint(_stroke(1), start, end)
    assert changes == []
    assert tracker.remaining_asset_names == ("dirt.cell",)

    tracker.record_confirmed_waypoint(_stroke(2), start, end)
    assert changes == [("dirt.cell", False)]


def test_frame_wrong_panel_and_missed_footprints_do_not_remove_dirt() -> None:
    changes: list[tuple[str, bool]] = []
    tracker = ConfirmedSoilingRemovalTracker(
        cells=(_cell(),),
        brush_width_m=0.35,
        brush_height_m=0.12,
        set_asset_visible=lambda name, visible: changes.append((name, visible)),
    )

    tracker.record_confirmed_waypoint(
        _stroke(1, surface=CleaningStrokeSurface.FRAME_TOP),
        PanePoint(x_m=0.0, y_m=0.45),
        PanePoint(x_m=1.0, y_m=0.45),
    )
    tracker.record_confirmed_waypoint(
        _stroke(2, panel_id="other.pane"),
        PanePoint(x_m=0.0, y_m=0.45),
        PanePoint(x_m=1.0, y_m=0.45),
    )
    tracker.record_confirmed_waypoint(
        _stroke(3),
        PanePoint(x_m=0.0, y_m=0.9),
        PanePoint(x_m=1.0, y_m=0.9),
    )

    assert changes == []
    assert tracker.remaining_asset_names == ("dirt.cell",)


def test_adhered_spot_ignores_normal_motion_and_debits_once_per_scrub_cycle() -> None:
    changes: list[tuple[str, bool]] = []
    tracker = ConfirmedSoilingRemovalTracker(
        cells=(
            _cell(
                required_passes=2,
                treatment=CleaningTreatmentMode.SCRUB,
            ),
        ),
        brush_width_m=0.35,
        brush_height_m=0.12,
        set_asset_visible=lambda name, visible: changes.append((name, visible)),
    )
    start = PanePoint(x_m=0.0, y_m=0.45)
    end = PanePoint(x_m=1.0, y_m=0.45)

    tracker.record_confirmed_waypoint(_stroke(1), start, end)
    for stroke_index in range(2, 6):
        tracker.record_confirmed_waypoint(
            _stroke(
                stroke_index,
                treatment=CleaningTreatmentMode.SCRUB,
                treatment_pass_index=0,
            ),
            start,
            end,
        )
    assert changes == []

    tracker.record_confirmed_waypoint(
        _stroke(
            6,
            treatment=CleaningTreatmentMode.SCRUB,
            treatment_pass_index=1,
        ),
        start,
        end,
    )
    assert changes == [("dirt.cell", False)]
