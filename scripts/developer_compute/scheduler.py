"""Deterministic capacity, billing, and lifecycle decisions."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Iterable

from scripts.developer_compute.contracts import WorkerRecord, WorkerState


@dataclass(frozen=True)
class CapacityDecision:
    """One reconciliation result before provider mutations occur."""

    desired_burst: int
    create_count: int
    delete_provider_ids: tuple[int, ...]
    estimated_monthly_cost_eur: float
    provisioning_blocked: bool
    reason: str


def estimate_worker_cost_eur(
    worker: WorkerRecord,
    now: datetime,
    hourly_rate_eur: float,
) -> float:
    """Estimate provider billing using whole-hour lifetime rounding."""
    age_seconds = max(0.0, (now - worker.billing_epoch).total_seconds())
    billed_hours = max(1, math.ceil(age_seconds / 3600.0))
    return round(billed_hours * hourly_rate_eur, 6)


def next_billing_boundary(worker: WorkerRecord, now: datetime) -> datetime:
    """Return the next whole-hour boundary measured from VM creation."""
    age_seconds = max(0.0, (now - worker.billing_epoch).total_seconds())
    completed_hours = math.floor(age_seconds / 3600.0)
    return worker.billing_epoch + timedelta(hours=completed_hours + 1)


def should_delete_idle_worker(
    worker: WorkerRecord,
    now: datetime,
    *,
    queued_demand: int,
    grace: timedelta = timedelta(minutes=5),
    maximum_session: timedelta = timedelta(hours=8),
) -> bool:
    """Delete idle capacity before another billable hour or after a hard TTL."""
    if worker.state not in {WorkerState.IDLE, WorkerState.FAILED}:
        return False
    if worker.state is WorkerState.FAILED:
        return True
    if now - worker.created_at >= maximum_session:
        return True
    return queued_demand == 0 and now >= next_billing_boundary(worker, now) - grace


def capacity_decision(
    *,
    queued_jobs: int,
    fixed_worker_available: bool,
    workers: Iterable[WorkerRecord],
    now: datetime | None = None,
    max_burst_workers: int = 4,
    hourly_rate_eur: float = 0.017712,
    spent_this_month_eur: float = 0.0,
    monthly_stop_eur: float = 25.0,
) -> CapacityDecision:
    """Choose bounded burst capacity without hiding spend or failed workers."""
    timestamp = now or datetime.now(tz=UTC)
    selected = tuple(workers)
    active = tuple(
        worker
        for worker in selected
        if worker.state not in {WorkerState.DELETING, WorkerState.FAILED}
    )
    fixed_capacity = 1 if fixed_worker_available else 0
    desired = min(max_burst_workers, max(0, queued_jobs - fixed_capacity))
    estimated = spent_this_month_eur + sum(
        estimate_worker_cost_eur(worker, timestamp, hourly_rate_eur)
        for worker in selected
        if worker.state is not WorkerState.DELETING
    )
    blocked = estimated >= monthly_stop_eur
    create_count = 0 if blocked else max(0, desired - len(active))
    excess = max(0, len(active) - desired)
    idle_candidates = sorted(
        (
            worker
            for worker in active
            if worker.state is WorkerState.IDLE
            and should_delete_idle_worker(
                worker,
                timestamp,
                queued_demand=max(0, queued_jobs - fixed_capacity),
            )
        ),
        key=lambda worker: worker.created_at,
    )
    failed_ids = tuple(
        worker.provider_id
        for worker in selected
        if should_delete_idle_worker(
            worker,
            timestamp,
            queued_demand=max(0, queued_jobs - fixed_capacity),
        )
        and worker.state is WorkerState.FAILED
    )
    delete_ids = failed_ids + tuple(
        worker.provider_id for worker in idle_candidates[:excess]
    )
    if blocked and create_count == 0 and desired > len(active):
        reason = "MONTHLY_SPEND_STOP"
    elif create_count:
        reason = "QUEUED_DEMAND"
    elif delete_ids:
        reason = "IDLE_BILLING_BOUNDARY"
    else:
        reason = "CAPACITY_STABLE"
    return CapacityDecision(
        desired_burst=desired,
        create_count=create_count,
        delete_provider_ids=delete_ids,
        estimated_monthly_cost_eur=round(estimated, 6),
        provisioning_blocked=blocked,
        reason=reason,
    )
