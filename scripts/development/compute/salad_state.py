"""Synchronize the small Salad accounting ledger with coordinator-only R2."""

from __future__ import annotations

import argparse
from pathlib import Path
from uuid import uuid4

from botocore.exceptions import ClientError

from robot_cleaner.simulation.assets.store import R2Credentials, make_r2_client
from scripts.assets.asset_store import credential_files
from scripts.development.compute.object_store import r2_bucket
from scripts.development.compute.salad_contracts import SaladSessionState
from scripts.development.compute.salad_session import load_salad_settings

STATE_KEY = "developer-compute/v1/state/salad-session.json"


def pull(root: Path) -> bool:
    """Restore the latest credential-free ledger before provider observation."""
    settings = load_salad_settings(root)
    client = _client(root)
    destination = settings.state_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(f".{destination.name}.{uuid4().hex}.part")
    try:
        try:
            client.download_file(r2_bucket(root), STATE_KEY, str(temporary))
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
    """Persist one validated ledger after the authoritative reconciliation."""
    settings = load_salad_settings(root)
    state = SaladSessionState.model_validate_json(
        settings.state_path.read_text(encoding="utf-8")
    )
    payload = state.model_dump_json(indent=2).encode() + b"\n"
    _client(root).put_object(
        Bucket=r2_bucket(root),
        Key=STATE_KEY,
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
