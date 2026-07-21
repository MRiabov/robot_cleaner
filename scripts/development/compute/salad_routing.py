"""Atomic R2 route for two fixed Salad queue and container-group slots."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, cast

from botocore.exceptions import ClientError

from robot_cleaner.simulation.assets.store import R2Credentials, make_r2_client
from scripts.assets.asset_store import credential_files
from scripts.development.compute.object_store import r2_bucket
from scripts.development.compute.salad_contracts import (
    SALAD_JOB_SCHEMA_VERSION,
    SaladRouteState,
    SaladSlot,
)

ROUTE_KEY = "developer-compute/v1/state/salad-route.json"
_MISSING_CODES = {"404", "NoSuchKey", "NotFound"}
_CONFLICT_CODES = {"409", "412", "ConditionalRequestConflict", "PreconditionFailed"}


class RouteObjectBody(Protocol):
    def read(self) -> bytes: ...

    def close(self) -> None: ...


class RouteObjectClient(Protocol):
    def get_object(self, *, Bucket: str, Key: str) -> dict[str, object]: ...

    def put_object(self, **kwargs: object) -> dict[str, object]: ...


@dataclass(frozen=True)
class VersionedSaladRoute:
    """Validated route plus the remote version used for compare-and-swap."""

    state: SaladRouteState
    etag: str | None


class SaladRouteStore:
    """Read and atomically flip one credential-free routing pointer."""

    def __init__(
        self,
        client: RouteObjectClient,
        bucket: str,
        *,
        key: str = ROUTE_KEY,
    ) -> None:
        self.client = client
        self.bucket = bucket
        self.key = key

    def load(self, now: datetime | None = None) -> VersionedSaladRoute:
        """Return slot A before the first explicit route publication."""
        timestamp = now or datetime.now(tz=UTC)
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=self.key)
        except ClientError as error:
            if _error_code(error) in _MISSING_CODES:
                return VersionedSaladRoute(SaladRouteState(updated_at=timestamp), None)
            raise
        body = cast(RouteObjectBody, response.get("Body"))
        if body is None:
            raise RuntimeError("SALAD_ROUTE_RESPONSE_INVALID")
        try:
            payload = body.read()
        finally:
            body.close()
        state = SaladRouteState.model_validate_json(payload)
        etag = str(response.get("ETag", "")).strip('"') or None
        if etag is None:
            raise RuntimeError("SALAD_ROUTE_ETAG_MISSING")
        return VersionedSaladRoute(state, etag)

    def activate(
        self,
        current: VersionedSaladRoute,
        target: SaladSlot,
        now: datetime | None = None,
    ) -> VersionedSaladRoute:
        """Compare-and-swap the active slot and preserve one-step rollback."""
        if target is current.state.active_slot:
            return current
        timestamp = now or datetime.now(tz=UTC)
        updated = SaladRouteState(
            generation=current.state.generation + 1,
            active_slot=target,
            previous_slot=current.state.active_slot,
            envelope_schema=SALAD_JOB_SCHEMA_VERSION,
            updated_at=timestamp,
        )
        parameters: dict[str, object] = {
            "Bucket": self.bucket,
            "Key": self.key,
            "Body": updated.model_dump_json(indent=2).encode() + b"\n",
            "ContentType": "application/json",
        }
        if current.etag is None:
            parameters["IfNoneMatch"] = "*"
        else:
            parameters["IfMatch"] = current.etag
        try:
            self.client.put_object(**parameters)
        except ClientError as error:
            if _error_code(error) in _CONFLICT_CODES:
                raise RuntimeError("SALAD_ROUTE_CONFLICT") from error
            raise
        observed = self.load(timestamp)
        if observed.state != updated:
            raise RuntimeError("SALAD_ROUTE_WRITE_NOT_OBSERVED")
        return observed


def route_store(root: Path, client: object | None = None) -> SaladRouteStore:
    """Build the shared route store from existing coordinator R2 credentials."""
    object_client = client
    if object_client is None:
        credentials = R2Credentials(_env_file=credential_files(root))
        object_client = make_r2_client(credentials)
    return SaladRouteStore(
        cast(RouteObjectClient, object_client),
        r2_bucket(root),
    )


def _error_code(error: ClientError) -> str:
    return str(error.response.get("Error", {}).get("Code", ""))
