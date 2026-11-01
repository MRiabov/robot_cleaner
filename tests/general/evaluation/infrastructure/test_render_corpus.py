"""M8 actual capture accounting and claim-boundary tests."""

import pytest
from pydantic import ValidationError

from robot_cleaner.evaluation.infrastructure.corpus.render_corpus import (
    CorpusCaptureFailure,
    CorpusCaptureReport,
    FinalSceneCorpusCapture,
    FinalSceneCorpusCaptureReport,
)

_DIGEST = "0" * 64


def test_capture_report_retains_every_failed_requested_unit() -> None:
    report = CorpusCaptureReport(
        neutral_report_digest=_DIGEST,
        requested_unit_ids=("unit-0", "unit-1"),
        captures=(),
        failures=(
            CorpusCaptureFailure(unit_id="unit-0", reason="SOURCE_INVALID"),
            CorpusCaptureFailure(unit_id="unit-1", reason="RENDER_FAILED"),
        ),
    )

    assert not report.complete
    assert len(report.failures) == 2


@pytest.mark.parametrize(
    "failures",
    (
        (CorpusCaptureFailure(unit_id="unit-0", reason="FAILED"),),
        (
            CorpusCaptureFailure(unit_id="unit-0", reason="FAILED"),
            CorpusCaptureFailure(unit_id="unit-0", reason="FAILED_AGAIN"),
        ),
    ),
)
def test_capture_report_rejects_missing_or_duplicate_accounting(
    failures: tuple[CorpusCaptureFailure, ...],
) -> None:
    with pytest.raises(ValidationError, match="CAPTURE_UNIT_"):
        CorpusCaptureReport(
            neutral_report_digest=_DIGEST,
            requested_unit_ids=("unit-0", "unit-1"),
            captures=(),
            failures=failures,
        )


def test_final_scene_report_accounts_for_complete_multiview_units() -> None:
    capture = FinalSceneCorpusCapture(
        unit_id="unit-0",
        scene_manifest_digest="1" * 64,
        renderer_revision="m8-final-o1-o9-review-v3",
        render_manifest_relative_path="units/0000/m8-final-review-manifest.json",
        render_manifest_digest="2" * 64,
        camera_ids=("lot-entry", "rear-elevation"),
        frame_count=2,
    )

    report = FinalSceneCorpusCaptureReport(
        neutral_report_digest=_DIGEST,
        requested_unit_ids=("unit-0",),
        captures=(capture,),
        failures=(),
    )

    assert report.complete
    assert len(report.digest) == 64


def test_final_scene_report_rejects_filtered_failure() -> None:
    with pytest.raises(ValidationError, match="FINAL_CAPTURE_UNIT_ACCOUNTING_MISMATCH"):
        FinalSceneCorpusCaptureReport(
            neutral_report_digest=_DIGEST,
            requested_unit_ids=("unit-0", "unit-1"),
            captures=(),
            failures=(CorpusCaptureFailure(unit_id="unit-0", reason="FAILED"),),
        )
