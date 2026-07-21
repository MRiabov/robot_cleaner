"""Synchronize the small Salad accounting ledger with coordinator-only R2."""

from __future__ import annotations

import argparse
from pathlib import Path
from uuid import uuid4

from botocore.exceptions import ClientError

from robot_cleaner.simulation.assets.store import R2Credentials, make_r2_client
from scripts.assets.asset_store import credential_files
from scripts.development.compute.object_store import r2_bucket
from scripts.development.compute.salad_contracts import SaladSessionState, SaladSlot
from scripts.development.compute.salad_session import load_salad_settings

STATE_KEY = "developer-compute/v1/state/salad-session.json"


def _state_key(slot: SaladSlot) -> str:
    return (
        STATE_KEY
        if slot is SaladSlot.A
        else "developer-compute/v1/state/salad-session-b.json"
    )


def pull(root: Path) -> bool:
    """Restore both slot ledgers before provider observation."""
    settings = load_salad_settings(root)
    client = _client(root)
    restored = False
    for slot in SaladSlot:
        restored = (
            _pull_slot(
                client,
                r2_bucket(root),
                _state_key(slot),
                settings.for_slot(slot).state_path,
            )
            or restored
        )
    return restored


def _pull_slot(client: object, bucket: str, key: str, destination: Path) -> bool:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(f".{destination.name}.{uuid4().hex}.part")
    try:
        try:
            client.download_file(bucket, key, str(temporary))  # type: ignore[attr-defined]
        except ClientError as error:
            code = str(error.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
        state = SaladSessionState.model_validate_json(
            temporary.read_text(encoding="utf-8")
        )
        temporary.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
        temporary.chmod(0o600)
        temporary.replace(destination)
        return True
    finally:
        temporary.unlink(missing_ok=True)


def push(root: Path) -> None:
    """Persist every locally observed slot ledger."""
    settings = load_salad_settings(root)
    client = _client(root)
    for slot in SaladSlot:
        path = settings.for_slot(slot).state_path
        if not path.is_file():
            continue
        state = SaladSessionState.model_validate_json(path.read_text(encoding="utf-8"))
        payload = state.model_dump_json(indent=2).encode() + b"\n"
        client.put_object(
            Bucket=r2_bucket(root),
            Key=_state_key(slot),
            Body=payload,
            ContentType="application/json",
        )


def _client(root: Path) -> object:
    credentials = R2Credentials(_env_file=credential_files(root))
    return make_r2_client(credentials)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("pull", "push"))
    arguments = parser.parse_args()
    root = Path.cwd().resolve()
    if arguments.command == "pull":
        print(f"Salad state restored: {pull(root)}")
    else:
        push(root)
        print("Salad state persisted")


if __name__ == "__main__":
    main()
