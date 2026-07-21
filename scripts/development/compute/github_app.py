"""Repository GitHub App authentication."""

from __future__ import annotations

import base64
import json
import subprocess
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from scripts.development.compute.github_api import GitHubApiError


class GitHubAppTokenProvider:
    def __init__(
        self,
        *,
        app_id: int,
        installation_id: int,
        private_key_path: Path,
        api_url: str = "https://api.github.com",
        opener: object = urlopen,
    ) -> None:
        if min(app_id, installation_id) < 1:
            raise ValueError("GITHUB_APP_COORDINATES_INVALID")
        self.app_id, self.installation_id = app_id, installation_id
        self.private_key_path, self.api_url = private_key_path, api_url.rstrip("/")
        self.opener = opener
        self.cached: tuple[str, float] = ("", 0)

    def __call__(self) -> str:
        if self.cached[0] and time.time() < self.cached[1] - 300:
            return self.cached[0]
        request = Request(
            f"{self.api_url}/app/installations/{self.installation_id}/access_tokens",
            data=b"{}",
            method="POST",
            headers={
                "Authorization": f"Bearer {self._jwt()}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "robot-cleaner-salad-pool",
            },
        )
        try:
            with self.opener(request, timeout=30) as response:  # type: ignore[operator]
                payload = json.loads(response.read())
        except HTTPError as error:
            raise GitHubApiError(
                "GITHUB_APP_AUTH_REJECTED", status=error.code
            ) from None
        except (URLError, TimeoutError, ValueError) as error:
            raise GitHubApiError("GITHUB_APP_AUTH_UNREACHABLE") from error
        token, expiry = payload.get("token"), payload.get("expires_at")
        if not isinstance(token, str) or not isinstance(expiry, str):
            raise GitHubApiError("GITHUB_APP_TOKEN_INVALID")
        from datetime import datetime

        self.cached = (
            token,
            datetime.fromisoformat(expiry.replace("Z", "+00:00")).timestamp(),
        )
        return token

    def _jwt(self) -> str:
        now = int(time.time())
        header = _encode({"alg": "RS256", "typ": "JWT"})
        claims = _encode({"iat": now - 30, "exp": now + 540, "iss": self.app_id})
        message = f"{header}.{claims}"
        try:
            signature = subprocess.run(
                ("openssl", "dgst", "-sha256", "-sign", str(self.private_key_path)),
                input=message.encode(),
                check=True,
                capture_output=True,
                timeout=10,
            ).stdout
        except (OSError, subprocess.SubprocessError) as error:
            raise GitHubApiError("GITHUB_APP_KEY_REJECTED") from error
        return f"{message}.{_b64(signature)}"


def _encode(payload: dict[str, object]) -> str:
    return _b64(json.dumps(payload, separators=(",", ":")).encode())


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")
