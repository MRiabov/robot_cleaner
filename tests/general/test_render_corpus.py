"""M8 actual-Genesis capture accounting and claim-boundary tests."""

import numpy as np
import pytest
from pydantic import ValidationError

from robot_cleaner.domain.render_corpus import (
    GenesisCaptureFailure,
    GenesisCaptureReport,
)
from robot_cleaner.simulation.genesis.environment.corpus_capture import (
    _normalize_semantic_ids,
)

_DIGEST = "0" * 64


def test_transient_genesis_ids_normalize_to_stable_semantic_classes() -> None:
    first, first_index = _normalize_semantic_ids(
        np.asarray([[0, 1, 2]], dtype=np.int64),
        {10: "PANE", 20: "ROAD"},
        {0: -1, 1: 10, 2: 20},
    )
    second, second_index = _normalize_semantic_ids(
        np.asarray([[0, 9, 4]], dtype=np.int64),
        {10: "PANE", 20: "ROAD"},
        {0: -1, 9: 10, 4: 20},
    )

    np.testing.assert_array_equal(first, second)
    assert first_index == second_index == {0: "PANE", 1: "ROAD"}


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
