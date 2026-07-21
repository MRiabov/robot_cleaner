from __future__ import annotations

import base64
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from scripts.development.compute import salad_broker
from scripts.development.compute.github_app import GitHubAppTokenProvider
from scripts.development.compute.salad_broker import (
    CapabilityStore,
    validate_job_claims,
    verify_job_identity,
)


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


def test_github_app_jwt_is_short_lived_and_rsa_signed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    private_key = tmp_path / "app.pem"
    public_key = tmp_path / "app-public.pem"
    subprocess.run(
        (
            "openssl",
            "genpkey",
            "-algorithm",
            "RSA",
            "-pkeyopt",
            "rsa_keygen_bits:2048",
            "-out",
            private_key,
        ),
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ("openssl", "pkey", "-in", private_key, "-pubout", "-out", public_key),
        check=True,
        capture_output=True,
    )
    authorization = ""

    def open_request(request: object, timeout: int) -> Response:
        nonlocal authorization
        assert timeout == 30
        authorization = str(request.headers["Authorization"])
        return Response(
            {
                "token": "installation-token",
                "expires_at": (datetime.now(tz=UTC) + timedelta(hours=1)).isoformat(),
            }
        )

    provider = GitHubAppTokenProvider(
        app_id=123,
        installation_id=456,
        private_key_path=private_key,
        opener=open_request,
    )
    assert provider() == "installation-token"
    token = authorization.removeprefix("Bearer ")
    encoded_header, encoded_claims, encoded_signature = token.split(".")
    claims = json.loads(salad_broker._unb64(encoded_claims))
    signature = tmp_path / "signature"
    signature.write_bytes(salad_broker._unb64(encoded_signature))

    assert json.loads(salad_broker._unb64(encoded_header))["alg"] == "RS256"
    assert claims["iss"] == 123
    assert 0 < claims["exp"] - claims["iat"] <= 600
    subprocess.run(
        (
            "openssl",
            "dgst",
            "-sha256",
            "-verify",
            public_key,
            "-signature",
            signature,
        ),
        input=f"{encoded_header}.{encoded_claims}".encode(),
        check=True,
        capture_output=True,
    )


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


def test_dirty_capability_is_bound_to_exact_github_job_identity() -> None:
    now = int(datetime.now(tz=UTC).timestamp())
    claims: dict[str, object] = {
        "iss": "https://token.actions.githubusercontent.com",
        "aud": "salad-r2-broker",
        "repository": "owner/repository",
        "run_id": "42",
        "workflow_ref": "owner/repository/.github/workflows/salad-manual.yml@refs/heads/main",
        "nbf": now - 10,
        "exp": now + 300,
    }
    validate_job_claims(claims, "owner/repository", 42)

    for key, invalid in (
        ("repository", "other/repository"),
        ("run_id", "41"),
        ("workflow_ref", "owner/repository/.github/workflows/ci.yml@refs/heads/main"),
    ):
        rejected = {**claims, key: invalid}
        with pytest.raises(PermissionError, match="JOB_IDENTITY_REJECTED"):
            validate_job_claims(rejected, "owner/repository", 42)


def test_capability_rejects_the_wrong_run_before_consumption(tmp_path: Path) -> None:
    store = CapabilityStore(tmp_path / "broker.sqlite3")
    token = store.mint(
        run_id=42,
        method="download",
        object_key="developer-compute/v1/salad-overlay/sha256/aa/digest",
        media_type="application/gzip",
    )
    with pytest.raises(ValueError, match="CAPABILITY_REJECTED"):
        store.consume(token, 41)
    assert store.consume(token, 42).method == "download"


def test_concurrent_capability_exchange_has_exactly_one_winner(tmp_path: Path) -> None:
    store = CapabilityStore(tmp_path / "broker.sqlite3")
    token = store.mint(
        run_id=42,
        method="download",
        object_key="developer-compute/v1/salad-overlay/sha256/aa/digest",
        media_type="application/gzip",
    )

    def consume() -> bool:
        try:
            store.consume(token, 42)
        except ValueError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: consume(), range(2)))
    assert sorted(results) == [False, True]


def test_signed_github_oidc_identity_is_verified_cryptographically(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    private_key = tmp_path / "private.pem"
    subprocess.run(
        (
            "openssl",
            "genpkey",
            "-algorithm",
            "RSA",
            "-pkeyopt",
            "rsa_keygen_bits:2048",
            "-out",
            private_key,
        ),
        check=True,
        capture_output=True,
    )
    modulus = (
        subprocess.run(
            ("openssl", "rsa", "-in", private_key, "-noout", "-modulus"),
            check=True,
            capture_output=True,
            text=True,
        )
        .stdout.strip()
        .removeprefix("Modulus=")
    )
    now = int(datetime.now(tz=UTC).timestamp())
    header = {"alg": "RS256", "kid": "test-key"}
    claims = {
        "iss": "https://token.actions.githubusercontent.com",
        "aud": "salad-r2-broker",
        "repository": "owner/repository",
        "run_id": "42",
        "workflow_ref": "owner/repository/.github/workflows/salad-manual.yml@refs/heads/main",
        "nbf": now - 10,
        "exp": now + 300,
    }

    def encode(value: dict[str, object]) -> str:
        return (
            base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode())
            .decode()
            .rstrip("=")
        )

    message = f"{encode(header)}.{encode(claims)}"
    signature = subprocess.run(
        ("openssl", "dgst", "-sha256", "-sign", private_key),
        input=message.encode(),
        check=True,
        capture_output=True,
    ).stdout
    token = f"{message}.{base64.urlsafe_b64encode(signature).decode().rstrip('=')}"
    key = {
        "kid": "test-key",
        "alg": "RS256",
        "n": base64.urlsafe_b64encode(bytes.fromhex(modulus)).decode().rstrip("="),
        "e": "AQAB",
    }
    monkeypatch.setattr(
        salad_broker, "urlopen", lambda *args, **kwargs: Response({"keys": [key]})
    )

    verify_job_identity(token, "owner/repository", 42)
    altered = bytearray(signature)
    altered[0] ^= 1
    tampered = f"{message}.{base64.urlsafe_b64encode(altered).decode().rstrip('=')}"
    with pytest.raises(PermissionError, match="JOB_IDENTITY_REJECTED"):
        verify_job_identity(tampered, "owner/repository", 42)


@pytest.mark.parametrize(
    ("field", "value"),
    (("aud", "wrong"), ("nbf", 9_999_999_999), ("exp", 1)),
)
def test_github_job_identity_rejects_wrong_audience_or_time(
    field: str, value: object
) -> None:
    now = int(datetime.now(tz=UTC).timestamp())
    claims: dict[str, object] = {
        "iss": "https://token.actions.githubusercontent.com",
        "aud": "salad-r2-broker",
        "repository": "owner/repository",
        "run_id": "42",
        "workflow_ref": "owner/repository/.github/workflows/salad-manual.yml@refs/heads/main",
        "nbf": now - 10,
        "exp": now + 300,
        field: value,
    }
    with pytest.raises(PermissionError, match="JOB_IDENTITY_REJECTED"):
        validate_job_claims(claims, "owner/repository", 42)
