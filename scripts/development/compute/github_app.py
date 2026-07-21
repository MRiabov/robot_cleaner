"""Repository-installed GitHub App authentication without a persistent PAT."""

from __future__ import annotations

import base64
import json
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Protocol, cast
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from scripts.development.compute.github_api import GitHubApiError


class HttpResponse(Protocol):
    def read(self) -> bytes: ...

    def __enter__(self) -> HttpResponse: ...

    def __exit__(self, *exc_info: object) -> None: ...


OpenUrl = Callable[..., HttpResponse]


class GitHubAppTokenProvider:
    """Cache a repository installation token; the private key stays on OVH."""

    def __init__(
        self,
        *,
        app_id: int,
        installation_id: int,
        private_key_path: Path,
        api_url: str = "https://api.github.com",
        opener: OpenUrl = urlopen,
    ) -> None:
        if app_id < 1 or installation_id < 1:
            raise ValueError("GITHUB_APP_COORDINATES_INVALID")
        self.app_id = app_id
        self.installation_id = installation_id
        self.private_key_path = private_key_path
        self.api_url = api_url.rstrip("/")
        self.opener = opener
        self._token = ""
        self._expires_at = 0.0

    def __call__(self) -> str:
        if self._token and time.time() < self._expires_at - 300:
            return self._token
        jwt = self._jwt()
        request = Request(
            f"{self.api_url}/app/installations/{self.installation_id}/access_tokens",
            data=b"{}",
            method="POST",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {jwt}",
                "Content-Type": "application/json",
                "User-Agent": "robot-cleaner-salad-pool",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with self.opener(request, timeout=30) as response:
                payload = cast(dict[str, object], json.loads(response.read()))
        except HTTPError as error:
            raise GitHubApiError(
                "GITHUB_APP_AUTH_REJECTED", status=error.code
            ) from None
        except (URLError, TimeoutError, ValueError) as error:
            raise GitHubApiError("GITHUB_APP_AUTH_UNREACHABLE") from error
        token = payload.get("token")
        expires = payload.get("expires_at")
        if not isinstance(token, str) or not token or not isinstance(expires, str):
            raise GitHubApiError("GITHUB_APP_TOKEN_INVALID")
        self._token = token
        self._expires_at = _epoch(expires)
        return token

    def _jwt(self) -> str:
        now = int(time.time())
        header = _encoded({"alg": "RS256", "typ": "JWT"})
        claims = _encoded({"iat": now - 30, "exp": now + 540, "iss": self.app_id})
        signing_input = f"{header}.{claims}".encode()
        try:
            signature = subprocess.run(
                (
                    "openssl",
                    "dgst",
                    "-sha256",
                    "-sign",
                    str(self.private_key_path),
                ),
                input=signing_input,
                check=True,
                capture_output=True,
                timeout=10,
            ).stdout
        except (OSError, subprocess.SubprocessError) as error:
            raise GitHubApiError("GITHUB_APP_KEY_REJECTED") from error
        return f"{header}.{claims}.{_base64url(signature)}"


def _encoded(payload: dict[str, object]) -> str:
    return _base64url(json.dumps(payload, separators=(",", ":")).encode())


def _base64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def _epoch(value: str) -> float:
    from datetime import datetime

    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
