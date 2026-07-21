"""Persistent hosted-coordinator accounting state tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from botocore.exceptions import ClientError
from pytest import MonkeyPatch

from scripts.development.compute.salad_contracts import SaladSessionState, SaladSlot
from scripts.development.compute.salad_session import SaladSettings
from scripts.development.compute.salad_state import pull, push


class _R2:
    def __init__(self) -> None:
        self.payloads: dict[str, bytes] = {}

    def download_file(self, bucket: str, key: str, destination: str) -> None:
        assert bucket == "bucket"
        if key not in self.payloads:
            raise ClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "missing"}},
                "GetObject",
            )
        Path(destination).write_bytes(self.payloads[key])

    def put_object(self, **values: object) -> None:
        assert values["Bucket"] == "bucket"
        key = str(values["Key"])
        assert key in {
            "developer-compute/v1/state/salad-session.json",
            "developer-compute/v1/state/salad-session-b.json",
        }
        self.payloads[key] = bytes(values["Body"])  # type: ignore[arg-type]


def _settings(path: Path) -> SaladSettings:
    return SaladSettings(
        organization="robot-cleaner",
        project="default",
        worker_image="ghcr.io/robot/worker@sha256:" + "a" * 64,
        state_path=path,
    )


def test_accounting_state_round_trips_through_r2(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    path = tmp_path / "state.json"
    settings = _settings(path)
    remote = _R2()
    monkeypatch.setattr(
        "scripts.development.compute.salad_state._client", lambda root: remote
    )
    monkeypatch.setattr(
        "scripts.development.compute.salad_state.r2_bucket", lambda root: "bucket"
    )
    monkeypatch.setattr(
        "scripts.development.compute.salad_state.load_salad_settings",
        lambda root: settings,
    )
    state = SaladSessionState(
        billing_month="2026-07",
        last_activity_at=datetime(2026, 7, 19, tzinfo=UTC),
        running_instance_seconds=123.0,
    )
    path.write_text(state.model_dump_json(), encoding="utf-8")
    slot_b_path = settings.for_slot(SaladSlot.B).state_path
    slot_b_state = state.model_copy(update={"running_instance_seconds": 45.0})
    slot_b_path.write_text(slot_b_state.model_dump_json(), encoding="utf-8")

    push(tmp_path)
    path.unlink()
    slot_b_path.unlink()

    assert pull(tmp_path) is True
    restored = SaladSessionState.model_validate_json(path.read_text(encoding="utf-8"))
    assert restored.running_instance_seconds == 123.0
    restored_b = SaladSessionState.model_validate_json(
        slot_b_path.read_text(encoding="utf-8")
    )
    assert restored_b.running_instance_seconds == 45.0
    assert path.stat().st_mode & 0o777 == 0o600


def test_missing_remote_accounting_state_is_an_empty_start(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    settings = _settings(tmp_path / "state.json")
    monkeypatch.setattr(
        "scripts.development.compute.salad_state._client", lambda root: _R2()
    )
    monkeypatch.setattr(
        "scripts.development.compute.salad_state.r2_bucket", lambda root: "bucket"
    )
    monkeypatch.setattr(
        "scripts.development.compute.salad_state.load_salad_settings",
        lambda root: settings,
    )

    assert pull(tmp_path) is False
    assert not settings.state_path.exists()
