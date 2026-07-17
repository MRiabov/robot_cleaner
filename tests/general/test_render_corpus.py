"""M8 actual-Genesis capture accounting and claim-boundary tests."""

import pytest
from pydantic import ValidationError

from robot_cleaner.domain.render_corpus import (
    GenesisCaptureFailure,
    GenesisCaptureReport,
)

_DIGEST = "0" * 64


def test_capture_report_retains_every_failed_requested_unit() -> None:
    report = GenesisCaptureReport(
        neutral_report_digest=_DIGEST,
        requested_unit_ids=("unit-0", "unit-1"),
        captures=(),
        failures=(
            GenesisCaptureFailure(unit_id="unit-0", reason="SOURCE_INVALID"),
            GenesisCaptureFailure(unit_id="unit-1", reason="RENDER_FAILED"),
        ),
    )

    assert not report.complete
    assert len(report.failures) == 2


@pytest.mark.parametrize(
    "failures",
    (
        (GenesisCaptureFailure(unit_id="unit-0", reason="FAILED"),),
        (
            GenesisCaptureFailure(unit_id="unit-0", reason="FAILED"),
            GenesisCaptureFailure(unit_id="unit-0", reason="FAILED_AGAIN"),
        ),
    ),
)
def test_capture_report_rejects_missing_or_duplicate_accounting(
    failures: tuple[GenesisCaptureFailure, ...],
) -> None:
    with pytest.raises(ValidationError, match="CAPTURE_UNIT_"):
        GenesisCaptureReport(
            neutral_report_digest=_DIGEST,
            requested_unit_ids=("unit-0", "unit-1"),
            captures=(),
            failures=failures,
        )
