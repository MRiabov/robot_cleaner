"""POP-1 controlled-manifest catalog tests."""

import pytest
from pydantic import ValidationError

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    PopulationCatalog,
    PopulationEntry,
    PopulationReservation,
    PopulationSplit,
)


def _entry(entry_id: str, fingerprint: str) -> PopulationEntry:
    return PopulationEntry(
        entry_id=entry_id,
        source_revision="m8-fixture-v1",
        artifact_digest=("a" if entry_id == "one" else "b") * 64,
        structural_fingerprint_revision="m9-pop-v1",
        structural_fingerprint=fingerprint,
    )


def _reservation(
    split: PopulationSplit, *entries: PopulationEntry
) -> PopulationReservation:
    return PopulationReservation(
        reservation_id=f"fixture-{split.value}", split=split, entries=entries
    )


def test_catalog_preserves_sealed_split_reservations() -> None:
    catalog = PopulationCatalog(
        catalog_revision="m9-pop-fixture-v1",
        reservations=(
            _reservation(PopulationSplit.DEVELOPMENT, _entry("one", "one")),
            _reservation(PopulationSplit.VALIDATION, _entry("two", "two")),
        ),
    )
    assert all(reservation.outcomes_sealed for reservation in catalog.reservations)


@pytest.mark.parametrize(
    ("entries", "reason"),
    (
        (("one", "one", "two"), "POPULATION_EXACT_DUPLICATE"),
        (("one", "two", "same"), "POPULATION_NEAR_DUPLICATE"),
    ),
)
def test_reservation_rejects_duplicate_selection(
    entries: tuple[str, str, str], reason: str
) -> None:
    first, second, marker = entries
    records = (
        _entry(first, "same" if reason.endswith("NEAR_DUPLICATE") else "one"),
        _entry(second, marker),
    )
    with pytest.raises(ValidationError, match=reason):
        _reservation(PopulationSplit.DEVELOPMENT, *records)


def test_catalog_rejects_entry_overlap_across_splits() -> None:
    first = _reservation(PopulationSplit.DEVELOPMENT, _entry("one", "one"))
    second = _reservation(PopulationSplit.VALIDATION, _entry("one", "different"))
    with pytest.raises(ValidationError, match="POPULATION_SPLIT_OVERLAP"):
        PopulationCatalog(
            catalog_revision="m9-pop-fixture-v1", reservations=(first, second)
        )
