"""Narrow runner-registration and one-use R2 capability broker for OVH."""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from typing import Sequence
from urllib.request import urlopen

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from robot_cleaner.simulation.assets.store import R2Credentials, make_r2_client
from scripts.development.compute.github_api import GitHubClient
from scripts.development.compute.github_app import GitHubAppTokenProvider


class BrokerSettings(BaseSettings):
    """Broker authority is repository-scoped and stored only on OVH."""

    model_config = SettingsConfigDict(
        env_prefix="SALAD_BROKER_", extra="ignore", frozen=True
    )

    repository: str = "MRiabov/robot_cleaner"
    github_app_id: int = Field(gt=0)
    github_installation_id: int = Field(gt=0)
    github_private_key_path: Path = Path("/run/credentials/salad-pool/github-app.pem")
    bootstrap_credential_path: Path = Path(
        "/run/credentials/salad-pool/bootstrap-token"
    )
    state_path: Path = Path("/var/lib/robot-ci/salad-pool.sqlite3")
    r2_bucket: str
    bind: str = "127.0.0.1"
    port: int = Field(default=8081, ge=1024, le=65535)


@dataclass(frozen=True)
class Capability:
    method: str
    object_key: str
    media_type: str


class CapabilityStore:
    """Persist only token digests and reject replay after first exchange."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def mint(
        self, *, run_id: int, method: str, object_key: str, media_type: str
    ) -> str:
        _validate_object(method, object_key)
        token = secrets.token_urlsafe(32)
        self._schema()
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO capability VALUES (?,?,?,?,?,?,0)",
                (
                    _digest(token),
                    run_id,
                    method,
                    object_key,
                    media_type,
                    int(time.time()) + 3600,
                ),
            )
        return token

    def consume(self, token: str, run_id: int | None = None) -> Capability:
        self._schema()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT method,object_key,media_type,expires_at,used,run_id FROM capability "
                "WHERE digest=?",
                (_digest(token),),
            ).fetchone()
            if (
                row is None
                or int(row[3]) < int(time.time())
                or bool(row[4])
                or (run_id is not None and int(row[5]) != run_id)
            ):
                raise ValueError("SALAD_BROKER_CAPABILITY_REJECTED")
            changed = connection.execute(
                "UPDATE capability SET used=1 WHERE digest=? AND used=0",
                (_digest(token),),
            ).rowcount
            if changed != 1:
                raise ValueError("SALAD_BROKER_CAPABILITY_REPLAYED")
        return Capability(str(row[0]), str(row[1]), str(row[2]))

    def _schema(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS capability (digest TEXT PRIMARY KEY, "
                "run_id INTEGER NOT NULL, method TEXT NOT NULL, object_key TEXT NOT "
                "NULL, media_type TEXT NOT NULL, expires_at INTEGER NOT NULL, "
                "used INTEGER NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        return connection


class RateGate:
    """Bound unauthenticated pressure before invoking GitHub or R2."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.calls: dict[str, list[float]] = {}

    def allow(self, address: str) -> bool:
        now = time.monotonic()
        with self.lock:
            recent = [
                stamp for stamp in self.calls.get(address, []) if now - stamp < 60
            ]
            if len(recent) >= 20:
                return False
            recent.append(now)
            self.calls[address] = recent
        return True


def verify_job_identity(token: str, repository: str, run_id: int) -> None:
    """Verify GitHub's signed OIDC identity before consuming a capability."""
    try:
        encoded_header, encoded_claims, encoded_signature = token.split(".")
        header = json.loads(_unb64(encoded_header))
        claims = json.loads(_unb64(encoded_claims))
        keys = json.loads(
            urlopen(
                "https://token.actions.githubusercontent.com/.well-known/jwks",
                timeout=15,
            ).read()
        )["keys"]
        key = next(item for item in keys if item["kid"] == header["kid"])
        if header.get("alg") != "RS256":
            raise ValueError
        with tempfile.TemporaryDirectory(prefix="salad-oidc-") as directory:
            root = Path(directory)
            public = root / "public.pem"
            signature = root / "signature"
            public.write_bytes(_public_key(key))
            signature.write_bytes(_unb64(encoded_signature))
            subprocess.run(
                (
                    "openssl",
                    "dgst",
                    "-sha256",
                    "-verify",
                    public,
                    "-signature",
                    signature,
                ),
                input=f"{encoded_header}.{encoded_claims}".encode(),
                check=True,
                capture_output=True,
                timeout=10,
            )
        validate_job_claims(claims, repository, run_id)
    except (KeyError, StopIteration, TypeError, ValueError, subprocess.SubprocessError):
        raise PermissionError("SALAD_BROKER_JOB_IDENTITY_REJECTED") from None


def validate_job_claims(
    claims: dict[str, object], repository: str, run_id: int
) -> None:
    valid = (
        claims.get("iss") == "https://token.actions.githubusercontent.com"
        and claims.get("aud") == "salad-r2-broker"
        and claims.get("repository") == repository
        and int(claims.get("run_id", -1)) == run_id
        and claims.get("workflow_ref")
        == f"{repository}/.github/workflows/salad-manual.yml@refs/heads/main"
        and int(claims.get("nbf", 0)) <= int(time.time()) < int(claims["exp"])
    )
    if not valid:
        raise PermissionError("SALAD_BROKER_JOB_IDENTITY_REJECTED")


def serve(settings: BrokerSettings) -> None:
    """Serve behind the host TLS proxy; never expose this HTTP port directly."""
    bootstrap = settings.bootstrap_credential_path.read_text(encoding="utf-8").strip()
    if not bootstrap:
        raise RuntimeError("SALAD_BROKER_BOOTSTRAP_MISSING")
    provider = GitHubAppTokenProvider(
        app_id=settings.github_app_id,
        installation_id=settings.github_installation_id,
        private_key_path=settings.github_private_key_path,
    )
    github = GitHubClient(repository=settings.repository, token_provider=provider)
    capabilities = CapabilityStore(settings.state_path)
    r2 = make_r2_client(R2Credentials())
    gate = RateGate()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            if not gate.allow(self.client_address[0]):
                self._reply(HTTPStatus.TOO_MANY_REQUESTS, {"error": "rate-limited"})
                return
            try:
                payload = json.loads(self.rfile.read(min(_length(self), 16_384)))
                supplied = self.headers.get("Authorization", "").removeprefix("Bearer ")
                if self.path == "/v1/registration":
                    if not hmac.compare_digest(supplied, bootstrap):
                        raise PermissionError
                    if (
                        payload
                        != {
                            "repository": settings.repository,
                            "slot": payload.get("slot"),
                            "role": payload.get("role"),
                        }
                        or payload.get("slot") not in {"a", "b"}
                        or payload.get("role") not in {"core", "burst"}
                    ):
                        raise ValueError
                    result = {"token": github.registration_token()}
                elif self.path == "/v1/capability":
                    run_id = int(payload["run_id"])
                    verify_job_identity(supplied, settings.repository, run_id)
                    capability = capabilities.consume(
                        str(payload["capability"]), run_id
                    )
                    operation = (
                        "get_object"
                        if capability.method == "download"
                        else "put_object"
                    )
                    parameters: dict[str, object] = {
                        "Bucket": settings.r2_bucket,
                        "Key": capability.object_key,
                    }
                    if capability.method == "upload":
                        parameters["ContentType"] = capability.media_type
                        parameters["IfNoneMatch"] = "*"
                    result = {
                        "method": capability.method,
                        "url": r2.generate_presigned_url(
                            operation, Params=parameters, ExpiresIn=900
                        ),
                    }
                else:
                    self._reply(HTTPStatus.NOT_FOUND, {"error": "not-found"})
                    return
            except PermissionError:
                self._reply(HTTPStatus.UNAUTHORIZED, {"error": "rejected"})
                return
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                self._reply(HTTPStatus.BAD_REQUEST, {"error": "invalid"})
                return
            self._reply(HTTPStatus.OK, result)
            print(
                json.dumps({"event": "salad_broker_exchange", "path": self.path}),
                flush=True,
            )

        def _reply(self, status: HTTPStatus, payload: dict[str, object]) -> None:
            body = json.dumps(payload, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format: str, *args: object) -> None:
            return

    ThreadingHTTPServer((settings.bind, settings.port), Handler).serve_forever()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve")
    mint = commands.add_parser("mint")
    mint.add_argument("--run-id", type=int, required=True)
    mint.add_argument("--method", choices=("download", "upload"), required=True)
    mint.add_argument("--object-key", required=True)
    mint.add_argument("--media-type", default="application/octet-stream")
    arguments = parser.parse_args(argv)
    settings = BrokerSettings()
    if arguments.command == "serve":
        serve(settings)
    else:
        print(
            CapabilityStore(settings.state_path).mint(
                run_id=arguments.run_id,
                method=arguments.method,
                object_key=arguments.object_key,
                media_type=arguments.media_type,
            )
        )
    return 0


def _validate_object(method: str, key: str) -> None:
    path = PurePosixPath(key)
    if (
        method not in {"download", "upload"}
        or path.is_absolute()
        or ".." in path.parts
        or not key.startswith("developer-compute/v1/")
    ):
        raise ValueError("SALAD_BROKER_OBJECT_REJECTED")


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _public_key(key: dict[str, str]) -> bytes:
    def der(tag: int, value: bytes) -> bytes:
        length = len(value)
        encoded = (
            bytes([length])
            if length < 128
            else bytes([128 + (length.bit_length() + 7) // 8])
            + length.to_bytes((length.bit_length() + 7) // 8, "big")
        )
        return bytes([tag]) + encoded + value

    def integer(value: bytes) -> bytes:
        return der(2, (b"\0" if value[0] & 128 else b"") + value)

    rsa = der(48, integer(_unb64(key["n"])) + integer(_unb64(key["e"])))
    algorithm = bytes.fromhex("300d06092a864886f70d0101010500")
    encoded = base64.b64encode(der(48, algorithm + der(3, b"\0" + rsa))).decode()
    lines = "\n".join(
        encoded[index : index + 64] for index in range(0, len(encoded), 64)
    )
    return f"-----BEGIN PUBLIC KEY-----\n{lines}\n-----END PUBLIC KEY-----\n".encode()


def _length(handler: BaseHTTPRequestHandler) -> int:
    value = handler.headers.get("Content-Length", "")
    if not value.isdigit() or int(value) > 16_384:
        raise ValueError("SALAD_BROKER_BODY_INVALID")
    return int(value)


if __name__ == "__main__":
    raise SystemExit(main())
