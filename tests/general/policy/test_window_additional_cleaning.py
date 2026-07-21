"""Bounded deterministic planning for model-proposed localized scrubbing."""

import pytest

from robot_cleaner.contracts.jobs.cleaning import (
    AdditionalCleaningRequest,
    CleaningStrokePhase,
    CleaningTreatmentMode,
    PaneLocalCleaningBox,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner


def _window() -> WindowGeometry:
    return WindowGeometry(
        window_id="window",
        frame_id="window.frame",
        width_m=1.0,
        height_m=1.0,
        panels=(
            WindowPanelGeometry(
                panel_id="window.pane",
                lower_x_m=0.0,
                upper_x_m=1.0,
                upper_y_m=1.0,
            ),
        ),
        top_frame_contact_y_m=1.1,
    )


def _request(**updates: object) -> AdditionalCleaningRequest:
    values: dict[str, object] = {
        "request_id": "proposal-1",
        "pane_id": "window.pane",
        "region": PaneLocalCleaningBox(
            lower_x_m=0.40,
            upper_x_m=0.55,
            lower_y_m=0.45,
            upper_y_m=0.60,
        ),
        "repeat_count": 2,
        "extra_scrub_required": True,
        "confidence": 0.9,
        "observed_at_s": 2.0,
        "valid_until_s": 4.0,
        "evidence_revision": "model-evidence-v1",
    }
    values.update(updates)
    return AdditionalCleaningRequest.model_validate(values)


def _planner() -> TopFirstWindowPlanner:
    return TopFirstWindowPlanner(brush_width_m=0.35, brush_height_m=0.12)


def test_two_repeat_request_generates_two_bounded_scrub_cycles() -> None:
    strokes = _planner().plan_localized_scrub(
        _window(), _request(), at_s=3.0, first_stroke_index=30
    )

    assert len(strokes) == 8
    assert tuple(stroke.stroke_index for stroke in strokes) == tuple(range(30, 38))
    assert {stroke.phase for stroke in strokes} == {CleaningStrokePhase.LOCALIZED_SCRUB}
    assert {stroke.treatment_mode for stroke in strokes} == {
        CleaningTreatmentMode.SCRUB
    }
    assert tuple(stroke.treatment_pass_index for stroke in strokes) == (
        0,
        0,
        0,
        0,
        1,
        1,
        1,
        1,
    )
    assert all(not stroke.coverage_credit for stroke in strokes)


@pytest.mark.parametrize(
    ("proposal", "at_s", "reason"),
    (
        (_request(confidence=0.79), 3.0, "CONFIDENCE_LOW"),
        (_request(), 4.1, "EVIDENCE_STALE"),
        (
            _request(
                region=PaneLocalCleaningBox(
                    lower_x_m=0.0,
                    upper_x_m=0.6,
                    lower_y_m=0.0,
                    upper_y_m=0.6,
                )
            ),
            3.0,
            "BOX_TOO_LARGE",
        ),
        (_request(extra_scrub_required=False), 3.0, "SCRUB_INTENT_REQUIRED"),
    ),
)
def test_invalid_additional_cleaning_request_fails_before_motion(
    proposal: AdditionalCleaningRequest, at_s: float, reason: str
) -> None:
    with pytest.raises(ValueError, match=reason):
        _planner().plan_localized_scrub(
            _window(), proposal, at_s=at_s, first_stroke_index=30
        )
