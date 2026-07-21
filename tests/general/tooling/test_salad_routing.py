from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from scripts.development.compute.salad_contracts import SaladRouteState, SaladSlot
from scripts.development.compute.salad_routing import SaladRouteStore
from scripts.development.compute.salad_session import SaladSettings


class _RouteClient:
    def __init__(self) -> None:
        self.payload: bytes | None = None
        self.etag: str | None = None
        self.conflict = False
        self.writes: list[dict[str, object]] = []

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, object]:
        assert (Bucket, Key) == ("bucket", "route.json")
        if self.payload is None:
            raise _client_error("NoSuchKey", "GetObject")
        return {"Body": BytesIO(self.payload), "ETag": f'"{self.etag}"'}

    def put_object(self, **kwargs: object) -> dict[str, object]:
        self.writes.append(kwargs)
        if self.conflict:
            raise _client_error("PreconditionFailed", "PutObject")
        expected = kwargs.get("IfMatch")
        if expected is not None and expected != self.etag:
            raise _client_error("PreconditionFailed", "PutObject")
        if kwargs.get("IfNoneMatch") == "*" and self.payload is not None:
            raise _client_error("PreconditionFailed", "PutObject")
        self.payload = bytes(kwargs["Body"])  # type: ignore[arg-type]
        self.etag = f"etag-{len(self.writes)}"
        return {"ETag": self.etag}


def _client_error(code: str, operation: str) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": code}}, operation)


def test_missing_route_bootstraps_slot_a_and_first_flip_is_conditional() -> None:
    client = _RouteClient()
    store = SaladRouteStore(client, "bucket", key="route.json")
    now = datetime(2026, 7, 21, 8, tzinfo=UTC)

    initial = store.load(now)
    activated = store.activate(initial, SaladSlot.B, now)

    assert initial.state.active_slot is SaladSlot.A
    assert initial.state.generation == 0
    assert initial.etag is None
    assert activated.state.active_slot is SaladSlot.B
    assert activated.state.previous_slot is SaladSlot.A
    assert activated.state.generation == 1
    assert client.writes[0]["IfNoneMatch"] == "*"


def test_route_flip_uses_etag_and_fails_closed_on_concurrent_writer() -> None:
    client = _RouteClient()
    store = SaladRouteStore(client, "bucket", key="route.json")
    first = store.activate(store.load(), SaladSlot.B)
    client.conflict = True

    with pytest.raises(RuntimeError, match="SALAD_ROUTE_CONFLICT"):
        store.activate(first, SaladSlot.A)

    assert client.writes[-1]["IfMatch"] == first.etag


def test_route_rejects_current_slot_as_rollback_history() -> None:
    with pytest.raises(ValueError, match="SALAD_ROUTE_PREVIOUS_SLOT_INVALID"):
        SaladRouteState(
            active_slot=SaladSlot.A,
            previous_slot=SaladSlot.A,
            updated_at=datetime.now(tz=UTC),
        )


def test_settings_select_fixed_slots_and_independent_ledgers(tmp_path: Path) -> None:
    settings = SaladSettings(
        organization="robot-cleaner",
        project="ci",
        worker_image="example.invalid/worker@sha256:" + "a" * 64,
        state_path=tmp_path / "salad-session.json",
    )

    slot_a = settings.for_slot(SaladSlot.A, replicas=2)
    slot_b = settings.for_slot(SaladSlot.B, replicas=2)

    assert (slot_a.group_name, slot_a.queue_name) == (
        "robot-compute-cpu-v3",
        "robot-compute-cpu",
    )
    assert (slot_b.group_name, slot_b.queue_name) == (
        "robot-compute-cpu-v3-b",
        "robot-compute-cpu-b",
    )
    assert slot_a.state_path == tmp_path / "salad-session.json"
    assert slot_b.state_path == tmp_path / "salad-session-b.json"
    assert slot_a.replicas == slot_b.replicas == 2
