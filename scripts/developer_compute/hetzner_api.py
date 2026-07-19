"""Hetzner Cloud boundary for bounded ephemeral x86 workers."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class HttpResponse(Protocol):
    headers: Mapping[str, str]
    status: int

    def read(self) -> bytes: ...

    def __enter__(self) -> HttpResponse: ...

    def __exit__(self, *exc_info: object) -> None: ...


OpenUrl = Callable[..., HttpResponse]


@dataclass(frozen=True)
class HetznerServer:
    """Provider state needed by the controller and orphan reaper."""

    server_id: int
    name: str
    status: str
    public_ipv4: str | None
    created_at: str
    labels: Mapping[str, str]


class HetznerApiError(RuntimeError):
    """Provider failure with a stable non-secret reason code."""

    def __init__(self, code: str, *, status: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


class HetznerClient:
    """Minimal hcloud API client for worker creation and deletion."""

    def __init__(
        self,
        *,
        token_path: Path,
        api_url: str = "https://api.hetzner.cloud/v1",
        opener: OpenUrl = urlopen,
    ) -> None:
        self.token_path = token_path
        self.api_url = api_url.rstrip("/")
        self._opener = opener

    def create_worker(
        self,
        *,
        name: str,
        image: str,
        location: str,
        server_type: str,
        user_data: str,
        ssh_key_ids: tuple[int, ...],
        firewall_ids: tuple[int, ...],
        placement_group_id: int | None,
        labels: Mapping[str, str],
    ) -> HetznerServer:
        """Create one IPv4-enabled worker from the accepted snapshot."""
        payload: dict[str, object] = {
            "name": name,
            "image": image,
            "location": location,
            "server_type": server_type,
            "user_data": user_data,
            "ssh_keys": list(ssh_key_ids),
            "firewalls": [{"firewall": firewall_id} for firewall_id in firewall_ids],
            "public_net": {"enable_ipv4": True, "enable_ipv6": True},
            "labels": dict(labels),
            "start_after_create": True,
        }
        if placement_group_id is not None:
            payload["placement_groups"] = [placement_group_id]
        response = cast(dict[str, object], self._request("POST", "/servers", payload))
        return _server_from_payload(cast(dict[str, Any], response["server"]))

    def list_workers(self, label_selector: str) -> tuple[HetznerServer, ...]:
        """List provider resources owned by this controller."""
        response = cast(
            dict[str, object],
            self._request("GET", f"/servers?label_selector={label_selector}", None),
        )
        return tuple(
            _server_from_payload(item)
            for item in cast(list[dict[str, Any]], response["servers"])
        )

    def delete_worker(self, server_id: int) -> None:
        """Delete one exact provider server."""
        self._request("DELETE", f"/servers/{server_id}", None)

    def _request(self, method: str, path: str, payload: object | None) -> object:
        token = self.token_path.read_text(encoding="utf-8").strip()
        if not token:
            raise HetznerApiError("HETZNER_AUTH_REJECTED")
        headers = {
            "Authorization": f"Bearer {token}",
            "User-Agent": "robot-cleaner-developer-compute/1",
        }
        data = None
        if payload is not None:
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(
            f"{self.api_url}{path}", data=data, headers=headers, method=method
        )
        try:
            with self._opener(request, timeout=30) as response:
                body = response.read()
                return json.loads(body) if body else {}
        except HTTPError as error:
            code = (
                "HETZNER_AUTH_REJECTED"
                if error.code in {401, 403}
                else "HETZNER_API_FAILED"
            )
            raise HetznerApiError(code, status=error.code) from None
        except URLError as error:
            raise HetznerApiError("HETZNER_API_UNREACHABLE") from error


def _server_from_payload(payload: dict[str, Any]) -> HetznerServer:
    public_net = cast(dict[str, object], payload.get("public_net", {}))
    ipv4 = cast(dict[str, object] | None, public_net.get("ipv4"))
    return HetznerServer(
        server_id=int(payload["id"]),
        name=str(payload["name"]),
        status=str(payload["status"]),
        public_ipv4=str(ipv4["ip"]) if ipv4 and ipv4.get("ip") else None,
        created_at=str(payload["created"]),
        labels=cast(Mapping[str, str], payload.get("labels", {})),
    )
