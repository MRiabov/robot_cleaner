from __future__ import annotations

from datetime import UTC, datetime, timedelta

from scripts.developer_compute.contracts import WorkerRecord, WorkerState
from scripts.developer_compute.scheduler import (
    capacity_decision,
    estimate_worker_cost_eur,
)

NOW = datetime(2026, 7, 19, 12, tzinfo=UTC)


def worker(
    provider_id: int,
    state: WorkerState,
    *,
    age: timedelta = timedelta(minutes=55),
) -> WorkerRecord:
    created_at = NOW - age
    return WorkerRecord(
        provider_id=provider_id,
        name=f"robot-ci-{provider_id}",
        profile="cx33",
        state=state,
        created_at=created_at,
        billing_epoch=created_at,
        last_heartbeat=NOW,
    )


def test_capacity_never_exceeds_fixed_plus_four_burst_workers() -> None:
    decision = capacity_decision(
        queued_jobs=50,
        fixed_worker_available=True,
        workers=(),
        now=NOW,
    )

    assert decision.desired_burst == 4
    assert decision.create_count == 4


def test_capacity_reuses_hour_and_deletes_idle_excess_before_next_hour() -> None:
    workers = (
        worker(1, WorkerState.IDLE),
        worker(2, WorkerState.IDLE),
        worker(3, WorkerState.BUSY),
    )

    decision = capacity_decision(
        queued_jobs=1,
        fixed_worker_available=True,
        workers=workers,
        now=NOW,
    )

    assert decision.desired_burst == 0
    assert decision.create_count == 0
    assert decision.delete_provider_ids == (1, 2)


def test_failed_worker_is_reaped_and_monthly_stop_blocks_creation() -> None:
    decision = capacity_decision(
        queued_jobs=5,
        fixed_worker_available=True,
        workers=(worker(9, WorkerState.FAILED),),
        now=NOW,
        spent_this_month_eur=25.0,
    )

    assert decision.create_count == 0
    assert decision.provisioning_blocked is True
    assert decision.reason == "MONTHLY_SPEND_STOP"
    assert decision.delete_provider_ids == (9,)


def test_idle_excess_is_deleted_at_boundary_while_required_capacity_remains() -> None:
    workers = tuple(worker(index, WorkerState.IDLE) for index in range(1, 5))

    decision = capacity_decision(
        queued_jobs=3,
        fixed_worker_available=True,
        workers=workers,
        now=NOW,
    )

    assert decision.desired_burst == 2
    assert decision.delete_provider_ids == (1, 2)


def test_provider_cost_rounds_partial_lifetimes_up_to_whole_hours() -> None:
    active = worker(1, WorkerState.BUSY, age=timedelta(hours=1, seconds=1))

    assert estimate_worker_cost_eur(active, NOW, 0.02) == 0.04
