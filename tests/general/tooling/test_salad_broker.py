from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from scripts.development.compute.github_app import GitHubAppTokenProvider
from scripts.development.compute.salad_broker import CapabilityStore


class Response:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def __enter__(self) -> Response:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode()


def test_github_app_signs_short_jwt_and_caches_installation_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    key = tmp_path / "app.pem"
    key.write_text("private", encoding="utf-8")
    calls = 0

    def open_request(request: object, timeout: int) -> Response:
        nonlocal calls
        calls += 1
        assert timeout == 30
        return Response(
            {
                "token": "installation-token",
                "expires_at": (datetime.now(tz=UTC) + timedelta(hours=1)).isoformat(),
            }
        )

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0, b"signature"),
    )
    provider = GitHubAppTokenProvider(
        app_id=1,
        installation_id=2,
        private_key_path=key,
        opener=open_request,
    )

    assert provider() == "installation-token"
    assert provider() == "installation-token"
    assert calls == 1


def test_r2_capability_is_repository_prefix_bound_and_single_use(
    tmp_path: Path,
) -> None:
    store = CapabilityStore(tmp_path / "broker.sqlite3")
    token = store.mint(
        run_id=42,
        method="download",
        object_key="developer-compute/v1/salad-overlay/sha256/aa/digest",
        media_type="application/gzip",
    )

    capability = store.consume(token)

    assert capability.method == "download"
    assert capability.object_key.endswith("digest")
    with pytest.raises(ValueError, match="CAPABILITY_REJECTED"):
        store.consume(token)


@pytest.mark.parametrize(
    "key",
    [
        "../secret",
        "/developer-compute/v1/secret",
        "other-prefix/object",
        "developer-compute/v1/../secret",
    ],
)
def test_r2_capability_rejects_out_of_scope_objects(tmp_path: Path, key: str) -> None:
    with pytest.raises(ValueError, match="OBJECT_REJECTED"):
        CapabilityStore(tmp_path / "broker.sqlite3").mint(
            run_id=1,
            method="upload",
            object_key=key,
            media_type="application/octet-stream",
        )
